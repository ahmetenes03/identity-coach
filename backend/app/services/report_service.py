from datetime import date, datetime, time
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.agents import CoachAgent
from app.models.weekly_report import WeeklyReport
from app.services.stats_service import (
    get_current_week_by_habit,
)


def compile_weekly_report_data(
    db: Session,
    user_id: str,
    start_date: date,
    end_date: date,
) -> dict[str, Any]:
    """
    Belirtilen tarih aralığındaki haftalık
    rapor verilerini hazırlar.
    """
    weekly = get_current_week_by_habit(
        db=db,
        user_id=user_id,
        period_start=start_date,
        period_end=end_date,
    )

    totals = weekly["totals"]

    completion_rate = totals[
        "completion_rate"
    ]

    end_datetime = datetime.combine(
        end_date,
        time.max,
    )

    habits_query = select(
        models.Habit
    ).where(
        models.Habit.user_id == user_id,
        models.Habit.created_at
        <= end_datetime,
    )

    habits = list(
        db.scalars(habits_query)
    )

    total_habits = len(habits)

    done_count = totals["done"]

    missed_count = (
        totals["explicit_missed"]
        + totals["not_checked_in"]
    )

    start_datetime = datetime.combine(
        start_date,
        time.min,
    )

    reflections = list(
        db.scalars(
            select(
                models.FailureReflection
            ).where(
                models.FailureReflection.user_id
                == user_id,
                models.FailureReflection.created_at
                >= start_datetime,
                models.FailureReflection.created_at
                <= end_datetime,
            )
        )
    )

    category_counts: dict[
        str,
        int,
    ] = {}

    for reflection in reflections:
        category_counts[
            reflection.category
        ] = (
            category_counts.get(
                reflection.category,
                0,
            )
            + 1
        )

    sorted_categories = sorted(
        category_counts.items(),
        key=lambda item: item[1],
        reverse=True,
    )

    top_failure_categories = [
        {
            "category": category,
            "count": count,
        }
        for category, count
        in sorted_categories
    ]

    return {
        "start_date": start_date,
        "end_date": end_date,
        "completion_rate": (
            completion_rate
        ),
        "total_habits": total_habits,
        "done_count": done_count,
        "missed_count": missed_count,
        "top_failure_categories": (
            top_failure_categories
        ),
    }


async def generate_weekly_report(
    db: Session,
    user_id: str,
    start_date: date,
    end_date: date,
    existing_report: (
        WeeklyReport | None
    ) = None,
) -> WeeklyReport:
    """
    Haftalık rapor verilerini hazırlar,
    AI değerlendirmesi üretir ve kaydeder.
    """
    data = compile_weekly_report_data(
        db=db,
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
    )

    completion_rate = data[
        "completion_rate"
    ]

    total_habits = data[
        "total_habits"
    ]

    done_count = data[
        "done_count"
    ]

    missed_count = data[
        "missed_count"
    ]

    top_categories = data[
        "top_failure_categories"
    ]

    total_expected = (
        done_count
        + missed_count
    )

    if top_categories:
        top_categories_text = "\n".join(
            [
                (
                    f"- {item['category']}: "
                    f"{item['count']} kez"
                )
                for item
                in top_categories
            ]
        )
    else:
        top_categories_text = (
            "- Hiç zorlanma kaydedilmedi."
        )

    system_prompt = (
        "Sen 'Identity Coach' adında, davranış bilimi "
        "temelli bir alışkanlık koçusun. Amacın, "
        "kullanıcının olmak istediği kimliğe "
        "(identity-based habits) sadık kalmasına yardım "
        "etmek. Türkçe, empatik, yargılamayan, yapıcı "
        "ve motive edici haftalık değerlendirme raporu "
        "sun. Kullanıcıyı suçlama; aksamaların normal "
        "olduğunu hatırlat, kimlik gelişimini takdir et "
        "ve gelecek hafta için somut, tek bir sonraki "
        "adım öner. Yanıtın kısa ve öz, 3-5 cümle olsun."
    )

    success_percentage = int(
        completion_rate * 100
    )

    user_prompt = f"""
Haftalık rapor dönemi: {start_date} - {end_date}

Haftalık istatistikler:
- Pazartesiden bugüne kadarki başarı oranı: %{success_percentage}
- Aktif alışkanlık sayısı: {total_habits}
- Beklenen alışkanlık uygulaması: {total_expected}
- Başarıyla gerçekleştirilen: {done_count}
- Gerçekleştirilmeyen: {missed_count}

En çok zorlanılan başarısızlık nedenleri:
{top_categories_text}

Kullanıcının yaptığı işlemleri "check-in tamamladı" şeklinde
ifade etme. Bunun yerine "alışkanlığını gerçekleştirdi",
"kez yaptı" veya "uyguladı" gibi kullanıcı açısından
anlaşılır ifadeler kullan.

Yukarıdaki bilgilere göre kullanıcı için kısa, empatik ve
somut bir haftalık değerlendirme oluştur.
"""

    agent = CoachAgent()

    messages = [
        {
            "role": "system",
            "content": system_prompt,
        },
        {
            "role": "user",
            "content": user_prompt,
        },
    ]

    try:
        ai_evaluation = (
            await agent.generate_text(
                messages,
                temperature=0.7,
            )
        )

        if not ai_evaluation:
            raise ValueError(
                "Empty AI evaluation"
            )

    except Exception:
        ai_evaluation = (
            "Pazartesiden bugüne kadar değerlendirilen "
            f"{total_expected} alışkanlık uygulamasının "
            f"{done_count} tanesini gerçekleştirdin. "
            "Şu ana kadarki haftalık başarı oranın "
            f"%{success_percentage}. "
            "Her gerçekleştirdiğin alışkanlık, olmak "
            "istediğin kimlik için atılmış değerli "
            "bir adımdır. Aksamalar bu yolculuğun "
            "doğal bir parçasıdır; önemli olan "
            "istikrarlı bir şekilde devam etmektir. "
            "Gelecek hafta odağını koruyarak küçük "
            "adımlarla ilerlemeyi sürdür."
        )

    report = (
        existing_report
        or WeeklyReport(
            user_id=user_id,
            start_date=start_date,
            end_date=end_date,
        )
    )

    report.completion_rate = (
        completion_rate
    )

    report.total_habits = (
        total_habits
    )

    report.done_count = done_count
    report.missed_count = missed_count

    report.ai_evaluation = (
        ai_evaluation
    )

    if existing_report is None:
        db.add(report)

    db.commit()
    db.refresh(report)

    return report