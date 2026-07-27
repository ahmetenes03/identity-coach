"""Statistics computed on demand from check-ins and failure reflections.

All queries are user-scoped. Kept read-only and derived (no denormalised
counters to drift); the strategy pool is small and per-user history is bounded.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app import models
from app.models import CheckIn, FailureReflection, Habit


def calculate_expected_and_done(
    db: Session,
    user_id: str,
    habit_id: str | None = None,
    today: date | None = None,
) -> tuple[int, int]:
    """
    Calculate (total_expected, total_done) for the given user's habit(s).

    Includes today/current week if a check-in exists (or if it's done for weekly),
    otherwise calculates up to yesterday/past week.
    """
    today = today or date.today()
    yesterday = today - timedelta(days=1)

    # Get habits
    query = select(models.Habit).where(models.Habit.user_id == user_id)
    if habit_id:
        query = query.where(models.Habit.id == habit_id)
    habits = list(db.scalars(query))

    total_expected = 0
    total_done = 0

    for habit in habits:
        # Get all check-ins for this habit to find start_date and done count
        check_ins = list(
            db.scalars(
                select(models.CheckIn).where(models.CheckIn.habit_id == habit.id)
            )
        )

        # Determine start date
        habit_created_date = habit.created_at.date()
        check_in_dates = [c.check_date for c in check_ins]
        start_date = min([habit_created_date] + check_in_dates)

        if habit.frequency == "daily":
            # Check if there is a check-in for today
            has_today_checkin = any(c.check_date == today for c in check_ins)
            end_date = today if has_today_checkin else yesterday

            # If start_date is in the future relative to end_date, we skip this habit
            if start_date > end_date:
                continue

            # Expected days: from start_date to end_date
            expected = (end_date - start_date).days + 1
            # Done check-ins in the range [start_date, end_date]
            done = sum(
                1 for c in check_ins
                if c.status == "done" and start_date <= c.check_date <= end_date
            )
            total_expected += expected
            total_done += done

        elif habit.frequency == "weekly":
            # Expected weeks: past weekly periods
            days_diff = (today - start_date).days
            expected = days_diff // 7

            done = 0
            for i in range(expected):
                period_start = start_date + timedelta(days=i * 7)
                period_end = period_start + timedelta(days=6)

                # Check if there is at least one 'done' check-in in this period
                if any(
                    c.status == "done" and period_start <= c.check_date <= period_end
                    for c in check_ins
                ):
                    done += 1

            # Check ongoing week (current week)
            current_week_start = start_date + timedelta(days=expected * 7)
            current_week_end = current_week_start + timedelta(days=6)
            
            # If the user has already done the habit in the current ongoing week,
            # count it as expected and completed!
            if any(
                c.status == "done" and current_week_start <= c.check_date <= current_week_end
                for c in check_ins
            ):
                expected += 1
                done += 1

            total_expected += expected
            total_done += done

    return total_expected, total_done


def calculate_success_rate_for_range(
    db: Session,
    user_id: str,
    start_date: date,
    end_date: date,
) -> float:
    """
    Calculate the success rate (done check-ins / expected check-ins) for a specific user and date range.
    """
    if start_date > end_date:
        return 0.0

    # Get habits
    habits = list(db.scalars(select(models.Habit).where(models.Habit.user_id == user_id)))

    total_expected = 0
    total_done = 0

    for habit in habits:
        # Get check-ins in the range
        check_ins = list(db.scalars(
            select(models.CheckIn).where(
                models.CheckIn.habit_id == habit.id,
                models.CheckIn.check_date >= start_date,
                models.CheckIn.check_date <= end_date
            )
        ))

        habit_created_date = habit.created_at.date()

        if habit.frequency == "daily":
            eff_start = max(habit_created_date, start_date)
            if eff_start > end_date:
                continue

            today = date.today()
            if end_date >= today:
                has_today_checkin = any(c.check_date == today for c in check_ins)
                eff_end = today if has_today_checkin else (today - timedelta(days=1))
                eff_end = min(eff_end, end_date)
            else:
                eff_end = end_date

            if eff_start <= eff_end:
                expected = (eff_end - eff_start).days + 1
                done = sum(1 for c in check_ins if c.status == "done" and eff_start <= c.check_date <= eff_end)
                total_expected += expected
                total_done += done

        elif habit.frequency == "weekly":
            cycle_idx = 0
            while True:
                cycle_start = habit_created_date + timedelta(days=cycle_idx * 7)
                cycle_end = cycle_start + timedelta(days=6)

                if cycle_start > end_date:
                    break

                overlap_start = max(cycle_start, start_date)
                overlap_end = min(cycle_end, end_date)

                if overlap_start <= overlap_end:
                    today = date.today()
                    is_expected = False
                    if cycle_end < today:
                        is_expected = True
                    elif cycle_start <= today <= cycle_end:
                        all_cycle_check_ins = list(db.scalars(
                            select(models.CheckIn).where(
                                models.CheckIn.habit_id == habit.id,
                                models.CheckIn.check_date >= cycle_start,
                                models.CheckIn.check_date <= cycle_end
                            )
                        ))
                        if any(c.status == "done" for c in all_cycle_check_ins):
                            is_expected = True

                    if is_expected:
                        total_expected += 1
                        if any(c.status == "done" and cycle_start <= c.check_date <= cycle_end for c in check_ins):
                            total_done += 1

                cycle_idx += 1

    return round(total_done / total_expected, 2) if total_expected > 0 else 0.0


def get_most_missed_days(db: Session, user_id: str) -> list[dict[str, Any]]:
    """
    Calculate the day of the week when check-ins are most frequently missed.
    Returns sorted list of days and counts, e.g., [{"day": "Pazartesi", "count": 2}]
    """
    DAYS = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]

    check_ins = list(db.scalars(
        select(models.CheckIn).where(
            models.CheckIn.user_id == user_id,
            models.CheckIn.status == "missed"
        )
    ))

    counts = [0] * 7
    for c in check_ins:
        counts[c.check_date.weekday()] += 1

    result = [
        {"day": DAYS[i], "count": counts[i]}
        for i in range(7)
        if counts[i] > 0
    ]
    result.sort(key=lambda x: (-x["count"], DAYS.index(x["day"])))
    return result


def get_user_stats(db: Session, user_id: str, today: date | None = None) -> dict[str, Any]:
    today = today or date.today()
    total_expected, total_done = calculate_expected_and_done(db, user_id, today=today)

    habit_count = db.scalar(
        select(func.count(models.Habit.id)).where(models.Habit.user_id == user_id)
    ) or 0
    active_habit_count = db.scalar(
        select(func.count(models.Habit.id)).where(
            models.Habit.user_id == user_id, models.Habit.is_active.is_(True)
        )
    ) or 0

    start_of_week = today - timedelta(days=6)
    weekly_completion_rate = calculate_success_rate_for_range(db, user_id, start_of_week, today)

    return {
        "total_check_ins": total_expected,
        "done_count": total_done,
        "missed_count": total_expected - total_done,
        "completion_rate": round(total_done / total_expected, 2) if total_expected > 0 else 0.0,
        "weekly_completion_rate": weekly_completion_rate,
        "habit_count": habit_count,
        "active_habit_count": active_habit_count,
    }


def get_weekly_stats(
    db: Session, user_id: str, days: int = 7, today: date | None = None
) -> list[dict[str, Any]]:
    # ``today`` gelmezse sunucu tarihi kullanılır; frontend kendi yerel tarihini
    # gönderir ki kullanıcı sunucudan ileri bir dilimdeyken bugünkü check-in
    # pencere dışında kalmasın.
    today = today or date.today()
    start = today - timedelta(days=days - 1)

    check_ins = list(
        db.scalars(
            select(CheckIn).where(
                CheckIn.user_id == user_id,
                CheckIn.check_date >= start,
                CheckIn.check_date <= today,
            )
        )
    )
    by_date: dict[date, dict[str, int]] = {
        start + timedelta(days=i): {"done": 0, "missed": 0} for i in range(days)
    }
    for check_in in check_ins:
        bucket = by_date.get(check_in.check_date)
        if bucket is None:
            continue
        if check_in.status == "done":
            bucket["done"] += 1
        else:
            bucket["missed"] += 1

    return [
        {
            "date": day.isoformat(),
            "done": counts["done"],
            "missed": counts["missed"],
            "total": counts["done"] + counts["missed"],
        }
        for day, counts in sorted(by_date.items())
    ]


def get_recurring_excuses(db: Session, user_id: str) -> list[dict[str, Any]]:
    rows = db.execute(
        select(FailureReflection.category, func.count(FailureReflection.id))
        .where(FailureReflection.user_id == user_id)
        .group_by(FailureReflection.category)
        .order_by(func.count(FailureReflection.id).desc())
    ).all()
    return [{"category": category, "count": count} for category, count in rows]
