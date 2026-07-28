"""Sprint 4 deneyleri: strateji geri bildirim döngüsü + koç rate-limit."""
from app.config import get_settings


def _create_habit(client, headers, title="Koşu"):
    resp = client.post(
        "/api/habits",
        headers=headers,
        json={"title": title, "frequency": "daily", "identity_text": "Ben sporcuyum"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def _reflect(client, headers, habit_id, reason="çok yorgundum enerjim yoktu"):
    resp = client.post(
        "/api/coach/reflect",
        headers=headers,
        json={"habit_id": habit_id, "reason_text": reason},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_feedback_roundtrip_and_latest(client, auth_headers):
    headers = auth_headers()
    habit_id = _create_habit(client, headers)

    body = _reflect(client, headers, habit_id)
    assert body["interaction_id"]
    strategy_id = body["strategies"][0]["id"]

    # Oylanmamış son etkileşim görünür olmalı.
    latest = client.get(
        "/api/coach/interactions/latest",
        headers=headers,
        params={"habit_id": habit_id},
    )
    assert latest.status_code == 200
    assert latest.json()["interaction_id"] == body["interaction_id"]
    assert len(latest.json()["strategies"]) >= 1

    # 👍 gönder → artık bekleyen geri bildirim yok.
    fb = client.post(
        "/api/coach/feedback",
        headers=headers,
        json={
            "interaction_id": body["interaction_id"],
            "strategy_id": strategy_id,
            "helpful": True,
        },
    )
    assert fb.status_code == 204

    latest2 = client.get(
        "/api/coach/interactions/latest",
        headers=headers,
        params={"habit_id": habit_id},
    )
    assert latest2.status_code == 200
    assert latest2.json() is None

    # Aynı oy tekrar gönderilirse günceller (409 değil).
    fb2 = client.post(
        "/api/coach/feedback",
        headers=headers,
        json={
            "interaction_id": body["interaction_id"],
            "strategy_id": strategy_id,
            "helpful": False,
        },
    )
    assert fb2.status_code == 204


def test_feedback_ownership_and_membership(client, auth_headers):
    owner = auth_headers()
    attacker = auth_headers()
    habit_id = _create_habit(client, owner)
    body = _reflect(client, owner, habit_id)

    # Başkasının etkileşimine oy verilemez.
    resp = client.post(
        "/api/coach/feedback",
        headers=attacker,
        json={
            "interaction_id": body["interaction_id"],
            "strategy_id": body["strategies"][0]["id"],
            "helpful": True,
        },
    )
    assert resp.status_code == 404

    # Etkileşimde önerilmemiş bir stratejiye oy verilemez.
    all_strategies = client.get("/api/coach/strategies", headers=owner).json()
    suggested_ids = {s["id"] for s in body["strategies"]}
    outsider = next(s["id"] for s in all_strategies if s["id"] not in suggested_ids)
    resp2 = client.post(
        "/api/coach/feedback",
        headers=owner,
        json={
            "interaction_id": body["interaction_id"],
            "strategy_id": outsider,
            "helpful": True,
        },
    )
    assert resp2.status_code == 400


def test_feedback_boost_changes_ranking(client, auth_headers):
    """Net 👎 alan strateji, aynı kullanıcının sonraki aramalarında geriler."""
    from app.database import SessionLocal
    from app.models import StrategyFeedback
    from app.rag.vector_store import VectorStore

    headers = auth_headers()
    habit_id = _create_habit(client, headers)
    body = _reflect(client, headers, habit_id, "çok yorgundum enerjim yoktu bitkinim")
    top_two = body["strategies"][:2]
    assert len(top_two) == 2
    first_id, second_id = top_two[0]["id"], top_two[1]["id"]

    # İlk sıradaki stratejiye 3 ayrı etkileşimde 👎 ver (net -3 → -0.18 boost).
    for _ in range(3):
        b = _reflect(client, headers, habit_id, "çok yorgundum enerjim yoktu bitkinim")
        client.post(
            "/api/coach/feedback",
            headers=headers,
            json={
                "interaction_id": b["interaction_id"],
                "strategy_id": first_id,
                "helpful": False,
            },
        )

    # Aynı sebeple yeni arama: eski birinci artık ilk sırada olmamalı.
    final = _reflect(client, headers, habit_id, "çok yorgundum enerjim yoktu bitkinim")
    assert final["strategies"][0]["id"] != first_id

    # Boost mekanizmasını doğrudan da doğrula (birim düzeyi).
    with SessionLocal() as db:
        user_id = db.scalar(
            __import__("sqlalchemy").select(StrategyFeedback.user_id).limit(1)
        )
        boosts = VectorStore._user_feedback_boosts(db, user_id)
        assert boosts.get(first_id, 0) < 0


def test_coach_daily_rate_limit(client, auth_headers):
    settings = get_settings()
    original = settings.coach_daily_limit
    settings.coach_daily_limit = 2
    try:
        headers = auth_headers()
        habit_id = _create_habit(client, headers)
        _reflect(client, headers, habit_id)
        _reflect(client, headers, habit_id)
        resp = client.post(
            "/api/coach/reflect",
            headers=headers,
            json={"habit_id": habit_id, "reason_text": "üçüncü deneme"},
        )
        assert resp.status_code == 429
    finally:
        settings.coach_daily_limit = original
