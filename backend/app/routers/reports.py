from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db
from app.dependencies import get_current_user
from app.services import report_service

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("", response_model=list[schemas.WeeklyReportRead])
def list_reports(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
) -> list[models.WeeklyReport]:
    """
    List all weekly reports for the authenticated user, sorted by date descending.
    """
    query = (
        select(models.WeeklyReport)
        .where(models.WeeklyReport.user_id == current_user.id)
        .order_by(models.WeeklyReport.start_date.desc())
    )
    return list(db.scalars(query))


@router.post("/generate", response_model=schemas.WeeklyReportRead, status_code=status.HTTP_201_CREATED)
async def generate_report(
    payload: schemas.WeeklyReportGenerateRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
) -> models.WeeklyReport:
    """
    Generate and save a weekly report for a specific period.
    Defaults to the last completed Monday-to-Sunday week if no date range is provided.
    """
    start_date = payload.start_date
    end_date = payload.end_date

    # Default to last completed Monday-Sunday week
    if not start_date or not end_date:
        today = date.today()
        # weekday() is 0 for Monday, 6 for Sunday
        # Last Sunday was today.weekday() + 1 days ago
        last_sunday = today - timedelta(days=today.weekday() + 1)
        last_monday = last_sunday - timedelta(days=6)
        
        start_date = start_date or last_monday
        end_date = end_date or last_sunday

    if start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Start date cannot be after end date",
        )

    # Check if a report for this period already exists
    existing_report = db.scalar(
        select(models.WeeklyReport).where(
            models.WeeklyReport.user_id == current_user.id,
            models.WeeklyReport.start_date == start_date,
            models.WeeklyReport.end_date == end_date,
        )
    )
    if existing_report:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A weekly report already exists for this period",
        )

    return await report_service.generate_weekly_report(
        db, current_user.id, start_date, end_date
    )
