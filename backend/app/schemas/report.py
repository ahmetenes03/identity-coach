from datetime import date, datetime
from pydantic import BaseModel


class WeeklyReportRead(BaseModel):
    id: str
    user_id: str
    start_date: date
    end_date: date
    completion_rate: float
    total_habits: int
    done_count: int
    missed_count: int
    ai_evaluation: str | None
    created_at: datetime

    class Config:
        from_attributes = True


class WeeklyReportGenerateRequest(BaseModel):
    start_date: date | None = None
    end_date: date | None = None
