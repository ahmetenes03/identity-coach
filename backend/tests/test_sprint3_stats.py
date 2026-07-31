from datetime import date, datetime, timedelta
from app import models
from app.database import SessionLocal


def test_stats_overview_weekly_completion_rate(client, auth_headers):
    headers = auth_headers()

    # Create a habit
    habit_resp = client.post(
        "/api/habits",
        headers=headers,
        json={
            "title": "Meditasyon",
            "goal_text": "Her gun meditasyon yap",
            "frequency": "daily",
            "preferred_time": "morning",
            "identity_text": "Ben huzurlu biriyim",
        },
    )
    assert habit_resp.status_code == 201
    habit_id = habit_resp.json()["id"]

    # Backdate the habit creation to 1 day ago so that exactly 2 days (yesterday and today) are expected
    db = SessionLocal()
    db_habit = db.query(models.Habit).filter(models.Habit.id == habit_id).first()
    db_habit.created_at = datetime.utcnow() - timedelta(days=1)
    db.commit()
    db.close()

    # Record some check-ins (1 done, 1 missed)
    today = date.today()
    yesterday = today - timedelta(days=1)

    client.post(
        "/api/check-ins",
        headers=headers,
        json={"habit_id": habit_id, "check_date": yesterday.isoformat(), "status": "done"},
    )
    client.post(
        "/api/check-ins",
        headers=headers,
        json={"habit_id": habit_id, "check_date": today.isoformat(), "status": "missed"},
    )

    overview = client.get("/api/stats/overview", headers=headers).json()
    assert "weekly_completion_rate" in overview
    # 1 done out of 2 expected (today + yesterday) -> 0.5 completion rate
    assert overview["weekly_completion_rate"] == 0.5


def test_weekly_stats_is_always_seven_days(client, auth_headers):
    headers = auth_headers()

    # Get weekly stats with default days (7)
    weekly_7 = client.get("/api/stats/weekly", headers=headers).json()
    assert len(weekly_7) == 7

    # The public contract is weekly: unsupported query params cannot turn it
    # into a 30-day endpoint.
    weekly_30 = client.get("/api/stats/weekly", headers=headers, params={"days": 30}).json()
    assert len(weekly_30) == 7


def test_most_missed_days(client, auth_headers):
    headers = auth_headers()

    habit_resp = client.post(
        "/api/habits",
        headers=headers,
        json={
            "title": "Su ic",
            "goal_text": "Gunde 2 litre su ic",
            "frequency": "daily",
            "preferred_time": "evening",
            "identity_text": "Ben saglikli biriyim",
        },
    )
    assert habit_resp.status_code == 201
    habit_id = habit_resp.json()["id"]

    db = SessionLocal()
    db_habit = db.query(models.Habit).filter(models.Habit.id == habit_id).first()
    db_habit.created_at = datetime(2026, 7, 1)
    db.commit()
    db.close()

    # Find the day of week of a specific date
    # Let's say 2026-07-06 is a Monday. We will post two missed check-ins on Mondays.
    # 2026-07-06 is Monday, 2026-07-13 is Monday.
    client.post(
        "/api/check-ins",
        headers=headers,
        json={"habit_id": habit_id, "check_date": "2026-07-06", "status": "missed"},
    )
    client.post(
        "/api/check-ins",
        headers=headers,
        json={"habit_id": habit_id, "check_date": "2026-07-13", "status": "missed"},
    )

    # Let's post one missed on Tuesday (2026-07-07)
    client.post(
        "/api/check-ins",
        headers=headers,
        json={"habit_id": habit_id, "check_date": "2026-07-07", "status": "missed"},
    )

    missed_days = client.get("/api/stats/missed-days", headers=headers).json()
    
    # pazartesi (Monday) should be first with count 2, sali (Tuesday) second with count 1
    assert len(missed_days) >= 2
    assert missed_days[0]["day"] == "Pazartesi"
    assert missed_days[0]["count"] == 2
    assert missed_days[1]["day"] == "Salı"
    assert missed_days[1]["count"] == 1