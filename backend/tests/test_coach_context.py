"""Koç bağlam zenginleştirmeleri: mood puanı ve ardışık kaçırma serisi."""
from app.agents.coach_agent import CoachAgent
from app.agents.tools import get_current_miss_streak


def _build(**overrides):
    kwargs = dict(
        identity_text="Ben sporcuyum",
        habit_title="Koşu",
        category="energy",
        streak=0,
        top_pattern=None,
        strategies=[],
        reason_text="çok yorgundum",
    )
    kwargs.update(overrides)
    return CoachAgent().build_messages(**kwargs)[1]["content"]


def test_prompt_includes_mood_when_given():
    content = _build(mood_score=3)
    assert "Ruh hâli: 3/10" in content


def test_prompt_omits_mood_when_absent():
    content = _build()
    assert "Ruh hâli" not in content


def test_prompt_includes_miss_streak_only_when_positive():
    assert "Üst üste kaçırma: 4 gün" in _build(miss_streak=4)
    assert "Üst üste kaçırma" not in _build(miss_streak=0)


def _create_habit(client, headers):
    resp = client.post(
        "/api/habits",
        headers=headers,
        json={"title": "Koşu", "frequency": "daily", "identity_text": "Ben sporcuyum"},
    )
    assert resp.status_code == 201
    return resp.json()["id"]


def test_miss_streak_counts_consecutive_missed(client, auth_headers):
    from sqlalchemy import select

    from app.database import SessionLocal
    from app.models import Habit

    headers = auth_headers()
    habit_id = _create_habit(client, headers)

    # 1 done, ardından 3 ardışık missed → seri 3 (done'da kırılır).
    days = [
        ("2026-07-20", "done"),
        ("2026-07-21", "missed"),
        ("2026-07-22", "missed"),
        ("2026-07-23", "missed"),
    ]
    for day, st in days:
        r = client.post(
            "/api/check-ins",
            headers=headers,
            json={"habit_id": habit_id, "check_date": day, "status": st},
        )
        assert r.status_code == 201, r.text

    with SessionLocal() as db:
        user_id = db.scalar(select(Habit.user_id).where(Habit.id == habit_id))
        assert get_current_miss_streak(db, user_id, habit_id) == 3
        # done-serisi tasarım gereği baştaki miss'leri atlar ("kaçırmadan
        # önceki seri") → buradaki 1 günlük done koşusunu raporlar.
        from app.agents.tools import get_current_streak

        assert get_current_streak(db, user_id, habit_id) == 1


def test_reflect_with_linked_checkin_mood(client, auth_headers):
    """Mood'lu missed check-in'e bağlı reflect uçtan uca çalışır."""
    headers = auth_headers()
    habit_id = _create_habit(client, headers)

    check_in = client.post(
        "/api/check-ins",
        headers=headers,
        json={
            "habit_id": habit_id,
            "check_date": "2026-07-24",
            "status": "missed",
            "mood_score": 2,
        },
    ).json()

    resp = client.post(
        "/api/coach/reflect",
        headers=headers,
        json={
            "habit_id": habit_id,
            "reason_text": "çok yorgundum, hiç enerjim yoktu",
            "check_in_id": check_in["id"],
        },
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["message"].strip()
