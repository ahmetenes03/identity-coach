"""Demo hesabı ve 3 haftalık gerçekçi veri üretir (jüri/demo günü için).

Kullanım (backend/ dizininden):
    python -m scripts.seed_demo
DATABASE_URL neyi gösteriyorsa oraya yazar (.env ya da ortam değişkeni).
Var olan demo hesabına dokunmaz; önce silmek istersen --reset ver.
"""
import argparse
import asyncio
import random
import sys
from datetime import date, timedelta

sys.path.insert(0, ".")  # backend/ kökünden çalıştırma kolaylığı

from app.database import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    CheckIn,
    CoachInteraction,
    Habit,
    StrategyFeedback,
    User,
)
from app.security import hash_password  # noqa: E402
from app.services import coach_service, report_service, strategy_service  # noqa: E402

DEMO_EMAIL = "demo@identitycoach.dev"
DEMO_PASSWORD = "DemoPass123"

HABITS = [
    ("Sabah koşusu", "Her sabah 20 dakika koş", "morning", "Ben her sabah koşan enerjik biriyim"),
    ("Kitap okuma", "Her akşam 15 sayfa oku", "evening", "Ben düzenli kitap okuyan biriyim"),
    ("Meditasyon", "Günde 10 dakika nefes çalışması", "anytime", "Ben zihnine iyi bakan sakin biriyim"),
]

MISS_REASONS = [
    "Çok yorgundum, enerjim kalmamıştı",
    "İşten geç çıktım, hiç vakit bulamadım",
    "Tamamen unuttum, aklımdan çıktı",
]


async def main(reset: bool) -> None:
    random.seed(42)  # tekrarlanabilir demo verisi
    with SessionLocal() as db:
        await strategy_service.ensure_seeded(db)

        existing = db.query(User).filter(User.email == DEMO_EMAIL).first()
        if existing:
            if not reset:
                print(f"Demo hesabı zaten var: {DEMO_EMAIL} (silmek için --reset)")
                return
            db.delete(existing)  # cascade: habits/check-ins/reflections/reports
            db.commit()
            print("Eski demo hesabı silindi.")

        user = User(
            name="Demo Kullanıcı",
            email=DEMO_EMAIL,
            password_hash=hash_password(DEMO_PASSWORD),
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        habits = []
        for title, goal, pref, identity in HABITS:
            habit = Habit(
                user_id=user.id,
                title=title,
                goal_text=goal,
                frequency="daily",
                preferred_time=pref,
                identity_text=identity,
            )
            db.add(habit)
            habits.append(habit)
        db.commit()
        for habit in habits:
            db.refresh(habit)

        # 21 günlük geçmiş: ~%75 başarı, gerçekçi mood dalgalanması.
        # Bugün kasıtlı BOŞ bırakılır ki dashboard'daki hatırlatma şeridi görünsün.
        today = date.today()
        missed_slots: list[tuple[Habit, date]] = []
        for day_offset in range(21, 0, -1):
            day = today - timedelta(days=day_offset)
            for habit in habits:
                done = random.random() < 0.75
                db.add(
                    CheckIn(
                        user_id=user.id,
                        habit_id=habit.id,
                        check_date=day,
                        status="done" if done else "missed",
                        mood_score=random.randint(6, 9) if done else random.randint(3, 6),
                        note="Güzel gitti" if done else None,
                    )
                )
                if not done:
                    missed_slots.append((habit, day))
        db.commit()

        # Son kaçırmalardan 3'ü için gerçek koç akışı (reflection + interaction).
        for i, (habit, _day) in enumerate(missed_slots[-3:]):
            await coach_service.process_reflection(
                db, user=user, habit=habit, reason_text=MISS_REASONS[i % len(MISS_REASONS)]
            )

        # İlk iki etkileşime 👍 geri bildirimi ver (kişiselleştirme demosu);
        # sonuncusu oylanmamış kalır → check-in ekranındaki soru görünür.
        interactions = (
            db.query(CoachInteraction)
            .filter(CoachInteraction.user_id == user.id)
            .order_by(CoachInteraction.created_at)
            .all()
        )
        for interaction in interactions[:-1]:
            for strategy_id in (interaction.strategy_ids or [])[:1]:
                db.add(
                    StrategyFeedback(
                        user_id=user.id,
                        interaction_id=interaction.id,
                        strategy_id=strategy_id,
                        helpful=True,
                    )
                )
        db.commit()

        # Geçen haftanın AI raporu hazır olsun.
        last_sunday = today - timedelta(days=today.weekday() + 1)
        last_monday = last_sunday - timedelta(days=6)
        await report_service.generate_weekly_report(db, user.id, last_monday, last_sunday)

        print("Demo hesabi hazir!")
        print(f"  e-posta : {DEMO_EMAIL}")
        print(f"  şifre   : {DEMO_PASSWORD}")
        print(f"  veri    : 3 alışkanlık, 21 gün check-in, {len(interactions)} koç etkileşimi, haftalık AI raporu")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true", help="Var olan demo hesabını silip yeniden oluştur")
    args = parser.parse_args()
    asyncio.run(main(args.reset))
