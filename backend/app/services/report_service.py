from datetime import date, datetime, time
from typing import Any

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app import models
from app.agents import CoachAgent
from app.models.weekly_report import WeeklyReport
from app.services.stats_service import calculate_success_rate_for_range


def compile_weekly_report_data(
    db: Session, user_id: str, start_date: date, end_date: date
) -> dict[str, Any]:
    """
    Compile all relevant statistics and metrics for the given user and date range.
    """
    # Calculate completion rate
    completion_rate = calculate_success_rate_for_range(db, user_id, start_date, end_date)

    # Count habits active/created before or on end_date
    end_datetime = datetime.combine(end_date, time.max)
    habits_query = select(models.Habit).where(
        models.Habit.user_id == user_id,
        models.Habit.created_at <= end_datetime
    )
    habits = list(db.scalars(habits_query))
    total_habits = len(habits)

    # Get check-ins in the range
    check_ins = list(
        db.scalars(
            select(models.CheckIn).where(
                models.CheckIn.user_id == user_id,
                models.CheckIn.check_date >= start_date,
                models.CheckIn.check_date <= end_date,
            )
        )
    )
    done_count = sum(1 for c in check_ins if c.status == "done")
    missed_count = sum(1 for c in check_ins if c.status == "missed")

    # Get failure reflections created in the range
    start_datetime = datetime.combine(start_date, time.min)
    reflections = list(
        db.scalars(
            select(models.FailureReflection).where(
                models.FailureReflection.user_id == user_id,
                models.FailureReflection.created_at >= start_datetime,
                models.FailureReflection.created_at <= end_datetime,
            )
        )
    )

    category_counts: dict[str, int] = {}
    for ref in reflections:
        category_counts[ref.category] = category_counts.get(ref.category, 0) + 1

    # Sort categories by frequency
    sorted_categories = sorted(category_counts.items(), key=lambda x: x[1], reverse=True)
    top_failure_categories = [
        {"category": cat, "count": count} for cat, count in sorted_categories
    ]

    return {
        "start_date": start_date,
        "end_date": end_date,
        "completion_rate": completion_rate,
        "total_habits": total_habits,
        "done_count": done_count,
        "missed_count": missed_count,
        "top_failure_categories": top_failure_categories,
    }


async def generate_weekly_report(
    db: Session, user_id: str, start_date: date, end_date: date
) -> WeeklyReport:
    """
    Compile report data, generate AI evaluation using the LLM provider,
    and persist the weekly report in the database.
    """
    # 1. Compile statistics
    data = compile_weekly_report_data(db, user_id, start_date, end_date)

    completion_rate = data["completion_rate"]
    total_habits = data["total_habits"]
    done_count = data["done_count"]
    missed_count = data["missed_count"]
    top_categories = data["top_failure_categories"]

    # Format failure reasons string for prompt
    if top_categories:
        top_cats_str = "\n".join([f"- {c['category']}: {c['count']} kez" for c in top_categories])
    else:
        top_cats_str = "- Hiç zorlanma kaydedilmedi."

    # 2. Build LLM prompt
    system_prompt = (
        "Sen 'Identity Coach' adında, davranış bilimi temelli bir alışkanlık "
        "koçusun. Amacın, kullanıcının olmak istediği kimliğe (identity-based "
        "habits) sadık kalmasına yardım etmek. Türkçe, empatik, yargılamayan, yapıcı "
        "ve motive edici haftalık değerlendirme raporu sun. Kullanıcıyı suçlama; "
        "aksamaların normal olduğunu hatırlat, kimlik gelişimini takdir et ve "
        "gelecek hafta için somut, tek bir sonraki adım öner. Yanıtın kısa ve öz "
        "(3-5 cümle) olsun."
    )

    user_prompt = f"""
    Haftalık Rapor Dönemi: {start_date} - {end_date}
    Haftalık İstatistikler:
    - Başarı Oranı: %{int(completion_rate * 100)}
    - Aktif Alışkanlık Sayısı: {total_habits}
    - Tamamlanan Check-in: {done_count}
    - Kaçırılan Check-in: {missed_count}

    En Çok Zorlanılan Başarısızlık Nedenleri:
    {top_cats_str}

    Lütfen bu bilgilere göre kullanıcı için haftalık bir değerlendirme yap.
    """

    # 3. Call LLM
    agent = CoachAgent()
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    try:
        result = await agent._llm.chat(messages, temperature=0.7)
        ai_evaluation = (result.get("content") or "").strip()
        if not ai_evaluation:
            raise ValueError("empty ai evaluation content")
    except Exception:
        # Fallback evaluation
        success_pct = int(completion_rate * 100)
        ai_evaluation = (
            f"Bu hafta %{success_pct} başarı oranıyla {done_count} check-in tamamladın. "
            "Her tamamlanan adım, olmak istediğin kimlik için atılmış değerli bir oydur. "
            "Aksamalar bu yolculuğun doğal bir parçasıdır; önemli olan istikrarlı bir şekilde "
            "devam etmektir. Gelecek hafta için odağını koru ve küçük adımlarla ilerlemeyi sürdür!"
        )

    # 4. Save to Database
    report = WeeklyReport(
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
        completion_rate=completion_rate,
        total_habits=total_habits,
        done_count=done_count,
        missed_count=missed_count,
        ai_evaluation=ai_evaluation,
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    return report
