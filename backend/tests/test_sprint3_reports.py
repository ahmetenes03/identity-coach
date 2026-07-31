from datetime import date, datetime, timedelta
from app import models
from app.database import SessionLocal


def test_weekly_reports_flow(client, auth_headers):
    headers = auth_headers()

    # 1. List reports should be empty
    list_resp = client.get("/api/reports", headers=headers)
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 0

    # 2. Create a habit and some check-ins
    habit_resp = client.post(
        "/api/habits",
        headers=headers,
        json={
            "title": "Erken Kalk",
            "goal_text": "Her gun 07:00'da kalk",
            "frequency": "daily",
            "preferred_time": "morning",
            "identity_text": "Ben disiplinli biriyim",
        },
    )
    assert habit_resp.status_code == 201
    habit_id = habit_resp.json()["id"]

    # Backdate the habit creation date to 2026-07-01 (before the report period starts)
    db = SessionLocal()
    db_habit = db.query(models.Habit).filter(models.Habit.id == habit_id).first()
    db_habit.created_at = datetime(2026, 7, 1)
    db.commit()
    db.close()

    # We will use date range 2026-07-06 (Monday) to 2026-07-12 (Sunday)
    # Check-ins: 3 done, 2 missed, 2 not checked in (which count as expected but not done)
    client.post(
        "/api/check-ins",
        headers=headers,
        json={"habit_id": habit_id, "check_date": "2026-07-06", "status": "done"},
    )
    client.post(
        "/api/check-ins",
        headers=headers,
        json={"habit_id": habit_id, "check_date": "2026-07-07", "status": "done"},
    )
    client.post(
        "/api/check-ins",
        headers=headers,
        json={"habit_id": habit_id, "check_date": "2026-07-08", "status": "done"},
    )
    client.post(
        "/api/check-ins",
        headers=headers,
        json={"habit_id": habit_id, "check_date": "2026-07-09", "status": "missed"},
    )
    client.post(
        "/api/check-ins",
        headers=headers,
        json={"habit_id": habit_id, "check_date": "2026-07-10", "status": "missed"},
    )

    # 3. Generate report for 2026-07-06 to 2026-07-12
    gen_resp = client.post(
        "/api/reports/generate",
        headers=headers,
        json={"start_date": "2026-07-06", "end_date": "2026-07-12"},
    )
    assert gen_resp.status_code == 201
    report = gen_resp.json()
    assert report["start_date"] == "2026-07-06"
    assert report["end_date"] == "2026-07-12"
    assert report["total_habits"] == 1
    assert report["done_count"] == 3
    # 2 explicit "missed" + 2 past days without a check-in.
    assert report["missed_count"] == 4
    # Completion rate: 3 done / 7 expected = 0.43
    assert report["completion_rate"] == 0.43
    assert report["ai_evaluation"] is not None

    # 4. Fetch list again, should contain 1 report
    list_resp = client.get("/api/reports", headers=headers)
    assert list_resp.status_code == 200
    reports = list_resp.json()
    assert len(reports) == 1
    assert reports[0]["id"] == report["id"]

    # 5. An unchanged report is returned from cache instead of calling the LLM again.
    dup_resp = client.post(
        "/api/reports/generate",
        headers=headers,
        json={"start_date": "2026-07-06", "end_date": "2026-07-12"},
    )
    assert dup_resp.status_code == 201
    assert dup_resp.json()["id"] == report["id"]