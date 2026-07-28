from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.base import uuid_str


class StrategyFeedback(Base):
    """Kullanıcının, bir koçluk etkileşiminde önerilen stratejiye verdiği
    👍/👎 sinyali. Retriever bu sinyalle o kullanıcı için işe yarayan
    stratejileri öne çıkarır (kişiselleştirme döngüsü).
    """

    __tablename__ = "strategy_feedback"
    __table_args__ = (
        UniqueConstraint(
            "interaction_id", "strategy_id", name="uq_feedback_interaction_strategy"
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    interaction_id: Mapped[str] = mapped_column(
        ForeignKey("coach_interactions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    strategy_id: Mapped[str] = mapped_column(
        ForeignKey("strategies.id", ondelete="CASCADE"), index=True, nullable=False
    )
    helpful: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
