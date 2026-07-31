"""Check-in kayıtlarından anlık istatistikler üretir."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models
from app.models import (
    CheckIn,
    FailureReflection,
    Habit,
)


def calculate_expected_and_done(
    db: Session,
    user_id: str,
    habit_id: str | None = None,
    today: date | None = None,
) -> tuple[int, int]:
    """
    Toplam beklenen ve tamamlanan tekrar sayısını hesaplar.

    Daily:
    - Geçmiş günler beklenen tekrar sayılır.
    - Bugün yalnızca check-in varsa hesaba katılır.
    - Gelecek günler hesaba katılmaz.

    Weekly:
    - Başlangıç tarihinden itibaren tamamlanan her
      7 günlük dönem bir beklenen tekrar sayılır.
    - Devam eden dönem yalnızca check-in varsa
      hesaba katılır.
    """
    today = today or date.today()
    yesterday = today - timedelta(days=1)

    query = select(Habit).where(
        Habit.user_id == user_id,
        Habit.is_active.is_(True),
    )

    if habit_id:
        query = query.where(
            Habit.id == habit_id
        )

    habits = list(db.scalars(query))

    total_expected = 0
    total_done = 0

    for habit in habits:
        habit_start = habit.created_at.date()

        check_ins = list(
            db.scalars(
                select(CheckIn).where(
                    CheckIn.habit_id == habit.id
                )
            )
        )

        if habit.frequency == "daily":
            has_today_check_in = any(
                check_in.check_date == today
                for check_in in check_ins
            )

            effective_end = (
                today
                if has_today_check_in
                else yesterday
            )

            if habit_start > effective_end:
                continue

            expected = (
                effective_end - habit_start
            ).days + 1

            done = sum(
                1
                for check_in in check_ins
                if (
                    check_in.status == "done"
                    and habit_start
                    <= check_in.check_date
                    <= effective_end
                )
            )

            total_expected += expected
            total_done += done

        elif habit.frequency == "weekly":
            days_since_start = (
                today - habit_start
            ).days

            if days_since_start < 0:
                continue

            completed_cycle_count = (
                days_since_start // 7
            )

            expected = completed_cycle_count
            done = 0

            for cycle_index in range(
                completed_cycle_count
            ):
                cycle_start = (
                    habit_start
                    + timedelta(
                        days=cycle_index * 7
                    )
                )

                cycle_end = (
                    cycle_start
                    + timedelta(days=6)
                )

                has_done_check_in = any(
                    check_in.status == "done"
                    and cycle_start
                    <= check_in.check_date
                    <= cycle_end
                    for check_in in check_ins
                )

                if has_done_check_in:
                    done += 1

            current_cycle_start = (
                habit_start
                + timedelta(
                    days=(
                        completed_cycle_count
                        * 7
                    )
                )
            )

            current_cycle_end = (
                current_cycle_start
                + timedelta(days=6)
            )

            current_cycle_check_ins = [
                check_in
                for check_in in check_ins
                if (
                    current_cycle_start
                    <= check_in.check_date
                    <= min(
                        current_cycle_end,
                        today,
                    )
                )
            ]

            if current_cycle_check_ins:
                expected += 1

                if any(
                    check_in.status == "done"
                    for check_in
                    in current_cycle_check_ins
                ):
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
    Belirtilen tarih aralığındaki başarı oranını hesaplar.

    Formül:
    tamamlanan beklenen tekrar /
    toplam beklenen tekrar
    """
    if start_date > end_date:
        return 0.0

    today = date.today()

    habits = list(
        db.scalars(
            select(Habit).where(
                Habit.user_id == user_id,
                Habit.is_active.is_(True),
            )
        )
    )

    total_expected = 0
    total_done = 0

    for habit in habits:
        habit_start = habit.created_at.date()

        if habit_start > end_date:
            continue

        check_ins = list(
            db.scalars(
                select(CheckIn).where(
                    CheckIn.habit_id == habit.id,
                    CheckIn.check_date
                    >= start_date,
                    CheckIn.check_date
                    <= min(end_date, today),
                )
            )
        )

        if habit.frequency == "daily":
            effective_start = max(
                habit_start,
                start_date,
            )

            effective_end = min(
                end_date,
                today,
            )

            if effective_end == today:
                has_today_check_in = any(
                    check_in.check_date == today
                    for check_in in check_ins
                )

                if not has_today_check_in:
                    effective_end = (
                        today
                        - timedelta(days=1)
                    )

            if effective_start > effective_end:
                continue

            expected = (
                effective_end
                - effective_start
            ).days + 1

            done = sum(
                1
                for check_in in check_ins
                if (
                    check_in.status == "done"
                    and effective_start
                    <= check_in.check_date
                    <= effective_end
                )
            )

            total_expected += expected
            total_done += done

        elif habit.frequency == "weekly":
            cycle_index = 0

            while True:
                cycle_start = (
                    habit_start
                    + timedelta(
                        days=cycle_index * 7
                    )
                )

                cycle_end = (
                    cycle_start
                    + timedelta(days=6)
                )

                if cycle_start > end_date:
                    break

                overlaps_range = (
                    max(cycle_start, start_date)
                    <= min(
                        cycle_end,
                        end_date,
                        today,
                    )
                )

                if overlaps_range:
                    cycle_check_ins = [
                        check_in
                        for check_in in check_ins
                        if (
                            cycle_start
                            <= check_in.check_date
                            <= min(
                                cycle_end,
                                today,
                            )
                        )
                    ]

                    cycle_is_finished = (
                        cycle_end < today
                    )

                    has_check_in = bool(
                        cycle_check_ins
                    )

                    if (
                        cycle_is_finished
                        or has_check_in
                    ):
                        total_expected += 1

                        if any(
                            check_in.status == "done"
                            for check_in
                            in cycle_check_ins
                        ):
                            total_done += 1

                cycle_index += 1

    if total_expected == 0:
        return 0.0

    return round(
        total_done / total_expected,
        2,
    )


def get_most_missed_days(
    db: Session,
    user_id: str,
) -> list[dict[str, Any]]:
    """
    Kullanıcının özellikle Yapmadım seçtiği
    check-in kayıtlarını günlere göre sayar.
    """
    day_names = [
        "Pazartesi",
        "Salı",
        "Çarşamba",
        "Perşembe",
        "Cuma",
        "Cumartesi",
        "Pazar",
    ]

    check_ins = list(
        db.scalars(
            select(CheckIn).where(
                CheckIn.user_id == user_id,
                CheckIn.status == "missed",
            )
        )
    )

    counts = [0] * 7

    for check_in in check_ins:
        counts[
            check_in.check_date.weekday()
        ] += 1

    result = [
        {
            "day": day_names[index],
            "count": counts[index],
        }
        for index in range(7)
        if counts[index] > 0
    ]

    result.sort(
        key=lambda item: (
            -item["count"],
            day_names.index(item["day"]),
        )
    )

    return result


def get_user_stats(
    db: Session,
    user_id: str,
    today: date | None = None,
) -> dict[str, Any]:
    """
    Dashboard kartlarını raporla aynı haftalık
    hesaplama kaynağından oluşturur.
    """
    today = today or date.today()

    weekly_data = get_current_week_by_habit(
        db=db,
        user_id=user_id,
        today=today,
    )

    totals = weekly_data["totals"]

    habit_count = (
        db.scalar(
            select(
                func.count(Habit.id)
            ).where(
                Habit.user_id == user_id
            )
        )
        or 0
    )

    active_habit_count = (
        db.scalar(
            select(
                func.count(Habit.id)
            ).where(
                Habit.user_id == user_id,
                Habit.is_active.is_(True),
            )
        )
        or 0
    )

    return {
        "total_check_ins": totals["expected"],
        "done_count": totals["done"],
        "missed_count": (
            totals["explicit_missed"]
            + totals["not_checked_in"]
        ),
        "completion_rate": (
            totals["completion_rate"]
        ),
        "weekly_completion_rate": (
            totals["completion_rate"]
        ),
        "habit_count": habit_count,
        "active_habit_count": (
            active_habit_count
        ),
    }


def get_weekly_stats(
    db: Session,
    user_id: str,
    today: date | None = None,
) -> list[dict[str, Any]]:
    """
    Pazartesi-Pazar haftalık grafik verisini döndürür.
    """
    today = today or date.today()

    weekly_data = get_current_week_by_habit(
        db=db,
        user_id=user_id,
        today=today,
    )

    return [
        {
            "date": day["date"],
            "done": day["done"],
            "missed": (
                day["explicit_missed"]
                + day["not_checked_in"]
            ),
            "total": (
                day["done"]
                + day["explicit_missed"]
                + day["not_checked_in"]
            ),
        }
        for day in weekly_data["days"]
    ]


def get_current_week_by_habit(
    db: Session,
    user_id: str,
    today: date | None = None,
    period_start: date | None = None,
    period_end: date | None = None,
) -> dict[str, Any]:
    """
    Pazartesi-Pazar sonuçlarını alışkanlık bazında döndürür.

    done:
        Yapıldı.

    explicit_missed:
        Kullanıcı Yapmadım seçti.

    not_checked_in:
        Geçmiş beklenen tekrar için check-in girilmedi.

    Gelecek günler boş bırakılır. Bugün yalnızca
    check-in girilmişse hesaba katılır.
    """
    today = today or date.today()

    week_start = (
        today
        - timedelta(
            days=today.weekday()
        )
    )

    period_start = (
        period_start or week_start
    )

    period_end = (
        period_end
        or (
            period_start
            + timedelta(days=6)
        )
    )

    habits = list(
        db.scalars(
            select(Habit).where(
                Habit.user_id == user_id,
                Habit.is_active.is_(True),
            )
        )
    )

    day_names = [
        "Pazartesi",
        "Salı",
        "Çarşamba",
        "Perşembe",
        "Cuma",
        "Cumartesi",
        "Pazar",
    ]

    calendar_days: list[
        dict[str, Any]
    ] = []

    for offset in range(7):
        current_day = (
            period_start
            + timedelta(days=offset)
        )

        calendar_days.append(
            {
                "date": (
                    current_day.isoformat()
                ),
                "day": day_names[offset],
                "is_today": (
                    current_day == today
                ),
                "is_future": (
                    current_day > today
                ),
                "done": 0,
                "explicit_missed": 0,
                "not_checked_in": 0,
                "expected": 0,
                "done_habits": [],
                "explicit_missed_habits": [],
                "not_checked_in_habits": [],
            }
        )

    calendar_by_date = {
        date.fromisoformat(
            day["date"]
        ): day
        for day in calendar_days
    }

    habit_rows: list[
        dict[str, Any]
    ] = []

    for habit in habits:
        habit_start = (
            habit.created_at.date()
        )

        query_start = period_start

        # Weekly dönemi Pazartesi günü başlamayabilir.
        # Bu nedenle takvim haftasından önce başlayan
        # aktif weekly dönemin check-in kayıtları da okunur.
        if habit.frequency == "weekly":
            elapsed_days = max(
                0,
                (
                    period_start
                    - habit_start
                ).days,
            )

            cycle_number = (
                elapsed_days // 7
            )

            query_start = (
                habit_start
                + timedelta(
                    days=cycle_number * 7
                )
            )

            if query_start > period_start:
                query_start -= timedelta(
                    days=7
                )

        check_ins = list(
            db.scalars(
                select(CheckIn).where(
                    CheckIn.habit_id == habit.id,
                    CheckIn.check_date
                    >= query_start,
                    CheckIn.check_date
                    <= min(
                        period_end,
                        today,
                    ),
                )
            )
        )

        check_ins_by_date = {
            check_in.check_date: check_in
            for check_in in check_ins
        }

        done = 0
        explicit_missed = 0
        not_checked_in = 0

        if habit.frequency == "daily":
            current_day = max(
                period_start,
                habit_start,
            )

            effective_end = min(
                period_end,
                today,
            )

            while current_day <= effective_end:
                check_in = (
                    check_ins_by_date.get(
                        current_day
                    )
                )

                # Bugün henüz check-in yapılmadıysa bugünü
                # başarısız ve beklenen olarak sayma.
                if (
                    current_day == today
                    and check_in is None
                ):
                    current_day += timedelta(
                        days=1
                    )
                    continue

                calendar_day = (
                    calendar_by_date[
                        current_day
                    ]
                )

                calendar_day["expected"] += 1

                if check_in is None:
                    not_checked_in += 1

                    calendar_day[
                        "not_checked_in"
                    ] += 1

                    calendar_day[
                        "not_checked_in_habits"
                    ].append(
                        habit.title
                    )

                elif check_in.status == "done":
                    done += 1
                    calendar_day["done"] += 1

                    calendar_day[
                        "done_habits"
                    ].append(
                        habit.title
                    )

                else:
                    explicit_missed += 1

                    calendar_day[
                        "explicit_missed"
                    ] += 1

                    calendar_day[
                        "explicit_missed_habits"
                    ].append(
                        habit.title
                    )

                current_day += timedelta(
                    days=1
                )

        elif habit.frequency == "weekly":
            days_from_start = (
                period_start
                - habit_start
            ).days

            cycle_index = max(
                0,
                days_from_start // 7,
            )

            cycle_start_candidate = (
                habit_start
                + timedelta(
                    days=cycle_index * 7
                )
            )

            if (
                cycle_start_candidate
                > period_start
            ):
                cycle_index = max(
                    0,
                    cycle_index - 1,
                )

            while True:
                cycle_start = (
                    habit_start
                    + timedelta(
                        days=cycle_index * 7
                    )
                )

                cycle_end = (
                    cycle_start
                    + timedelta(days=6)
                )

                if (
                    cycle_start
                    > min(period_end, today)
                ):
                    break

                cycle_check_ins = [
                    check_in
                    for check_in in check_ins
                    if (
                        cycle_start
                        <= check_in.check_date
                        <= min(
                            cycle_end,
                            today,
                        )
                    )
                ]

                done_check_in = next(
                    (
                        check_in
                        for check_in
                        in cycle_check_ins
                        if (
                            check_in.status
                            == "done"
                        )
                    ),
                    None,
                )

                missed_check_in = next(
                    (
                        check_in
                        for check_in
                        in cycle_check_ins
                        if (
                            check_in.status
                            != "done"
                        )
                    ),
                    None,
                )

                # Tamamlanmış 7 günlük weekly dönem,
                # dönemin bitiş tarihinde gösterilir.
                if cycle_end < today:
                    result_day = cycle_end

                # Devam eden weekly dönem yalnızca check-in
                # yapılmışsa check-in tarihinde gösterilir.
                elif (
                    done_check_in
                    or missed_check_in
                ):
                    selected_check_in = (
                        done_check_in
                        or missed_check_in
                    )

                    result_day = (
                        selected_check_in.check_date
                    )

                else:
                    cycle_index += 1
                    continue

                if (
                    period_start
                    <= result_day
                    <= period_end
                ):
                    calendar_day = (
                        calendar_by_date[
                            result_day
                        ]
                    )

                    calendar_day[
                        "expected"
                    ] += 1

                    if done_check_in:
                        done += 1
                        calendar_day["done"] += 1

                        calendar_day[
                            "done_habits"
                        ].append(
                            habit.title
                        )

                    elif missed_check_in:
                        explicit_missed += 1

                        calendar_day[
                            "explicit_missed"
                        ] += 1

                        calendar_day[
                            "explicit_missed_habits"
                        ].append(
                            habit.title
                        )

                    else:
                        not_checked_in += 1

                        calendar_day[
                            "not_checked_in"
                        ] += 1

                        calendar_day[
                            "not_checked_in_habits"
                        ].append(
                            habit.title
                        )

                cycle_index += 1

        expected = (
            done
            + explicit_missed
            + not_checked_in
        )

        habit_rows.append(
            {
                "habit_id": habit.id,
                "habit_title": habit.title,
                "frequency": habit.frequency,
                "start_date": (
                    habit_start.isoformat()
                ),
                "is_new": (
                    period_start
                    <= habit_start
                    <= period_end
                ),
                "done": done,
                "explicit_missed": (
                    explicit_missed
                ),
                "not_checked_in": (
                    not_checked_in
                ),
                "expected": expected,
            }
        )

    totals = {
        "done": sum(
            row["done"]
            for row in habit_rows
        ),
        "explicit_missed": sum(
            row["explicit_missed"]
            for row in habit_rows
        ),
        "not_checked_in": sum(
            row["not_checked_in"]
            for row in habit_rows
        ),
        "expected": sum(
            row["expected"]
            for row in habit_rows
        ),
    }

    totals["completion_rate"] = (
        round(
            totals["done"]
            / totals["expected"],
            2,
        )
        if totals["expected"]
        else 0.0
    )

    return {
        "start_date": (
            period_start.isoformat()
        ),
        "end_date": (
            period_end.isoformat()
        ),
        "habits": habit_rows,
        "days": calendar_days,
        "totals": totals,
    }


def get_recurring_excuses(
    db: Session,
    user_id: str,
) -> list[dict[str, Any]]:
    """
    Kullanıcının zorlanma nedenlerini kategorilere
    göre sayar.
    """
    rows = db.execute(
        select(
            FailureReflection.category,
            func.count(
                FailureReflection.id
            ),
        )
        .where(
            FailureReflection.user_id
            == user_id
        )
        .group_by(
            FailureReflection.category
        )
        .order_by(
            func.count(
                FailureReflection.id
            ).desc()
        )
    ).all()

    return [
        {
            "category": category,
            "count": count,
        }
        for category, count in rows
    ]