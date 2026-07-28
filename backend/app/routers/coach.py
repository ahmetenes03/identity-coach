from datetime import date, datetime, time

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models, schemas
from app.config import get_settings
from app.database import get_db
from app.dependencies import get_current_user
from app.llm.prompt_format import CATEGORY_LABELS_TR
from app.services import coach_service, habit_service, strategy_service

router = APIRouter(prefix="/coach", tags=["coach"])


def _todays_interaction_count(db: Session, user_id: str) -> int:
    day_start = datetime.combine(date.today(), time.min)
    return (
        db.scalar(
            select(func.count(models.CoachInteraction.id)).where(
                models.CoachInteraction.user_id == user_id,
                models.CoachInteraction.created_at >= day_start,
            )
        )
        or 0
    )


@router.post("/reflect", response_model=schemas.CoachResponse)
async def reflect_on_failure(
    payload: schemas.CoachRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
) -> dict:
    # Ownership check first: never coach on a habit the user does not own.
    habit = habit_service.get_owned_habit(db, current_user.id, payload.habit_id)
    if not habit:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Habit not found")

    # If a check-in is being linked, it must belong to this user and habit —
    # otherwise a foreign check_in_id could be attached to the reflection.
    if payload.check_in_id:
        check_in = habit_service.get_owned_check_in(
            db, current_user.id, payload.check_in_id, habit_id=habit.id
        )
        if not check_in:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Check-in not found"
            )

    # LLM maliyet freni: kullanıcı başına günlük çağrı sınırı.
    settings = get_settings()
    if _todays_interaction_count(db, current_user.id) >= settings.coach_daily_limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Bugünlük koçluk hakkın doldu; yarın tekrar deneyebilirsin.",
        )

    return await coach_service.process_reflection(
        db,
        user=current_user,
        habit=habit,
        reason_text=payload.reason_text,
        check_in_id=payload.check_in_id,
    )


@router.get("/strategies", response_model=list[schemas.StrategyOut])
def list_strategies(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
) -> list[models.Strategy]:
    return strategy_service.get_all_strategies(db)


@router.post("/feedback", status_code=status.HTTP_204_NO_CONTENT)
def submit_strategy_feedback(
    payload: schemas.StrategyFeedbackCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
) -> None:
    """Önerilen bir stratejiye 👍/👎 kaydeder; retriever bu sinyalle o
    kullanıcı için sıralamayı kişiselleştirir. Aynı etkileşim+strateji için
    tekrar gönderim önceki oyu günceller.
    """
    interaction = db.scalar(
        select(models.CoachInteraction).where(
            models.CoachInteraction.id == payload.interaction_id,
            models.CoachInteraction.user_id == current_user.id,
        )
    )
    if not interaction:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Interaction not found"
        )
    if payload.strategy_id not in (interaction.strategy_ids or []):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Strategy was not part of this interaction",
        )

    existing = db.scalar(
        select(models.StrategyFeedback).where(
            models.StrategyFeedback.interaction_id == payload.interaction_id,
            models.StrategyFeedback.strategy_id == payload.strategy_id,
        )
    )
    if existing:
        existing.helpful = payload.helpful
    else:
        db.add(
            models.StrategyFeedback(
                user_id=current_user.id,
                interaction_id=payload.interaction_id,
                strategy_id=payload.strategy_id,
                helpful=payload.helpful,
            )
        )
    db.commit()


@router.get(
    "/interactions/latest", response_model=schemas.LatestInteractionRead | None
)
def latest_interaction_awaiting_feedback(
    habit_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Bu alışkanlık için, üzerinde hiç geri bildirim verilmemiş en son
    koçluk etkileşimini döndürür (check-in ekranındaki "dünkü öneri işe
    yaradı mı?" sorusu için). Yoksa null.
    """
    interaction = db.scalar(
        select(models.CoachInteraction)
        .where(
            models.CoachInteraction.user_id == current_user.id,
            models.CoachInteraction.habit_id == habit_id,
            ~select(models.StrategyFeedback.id)
            .where(models.StrategyFeedback.interaction_id == models.CoachInteraction.id)
            .exists(),
        )
        .order_by(models.CoachInteraction.created_at.desc())
        .limit(1)
    )
    if not interaction:
        return None

    strategy_ids = interaction.strategy_ids or []
    strategies = (
        list(db.scalars(select(models.Strategy).where(models.Strategy.id.in_(strategy_ids))))
        if strategy_ids
        else []
    )
    return {
        "interaction_id": interaction.id,
        "habit_id": interaction.habit_id,
        "category_label": CATEGORY_LABELS_TR.get(
            interaction.category or "", interaction.category
        ),
        "strategies": strategies,
        "created_at": interaction.created_at.isoformat(),
    }
