import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  FaArrowLeft,
  FaBrain,
  FaPrint,
} from "react-icons/fa";

import WeeklyChart from "../components/WeeklyChart";

import {
  getCheckIns,
  getHabits,
} from "../services/habitService";

import {
  getOverview,
  getWeekly,
} from "../services/statsService";

import { getStoredName } from "../services/authService";
import { getApiErrorMessage } from "../services/api";
import { getOrGenerateLatestReport } from "../services/reportService";
import { todayLocal } from "../utils/date";

import "../styles/report.css";

const REPORT_DATE_FORMATTER = new Intl.DateTimeFormat(
  "tr-TR",
  {
    dateStyle: "long",
  }
);

function Report() {
  const [habits, setHabits] = useState([]);
  const [checkIns, setCheckIns] = useState([]);
  const [overview, setOverview] = useState(null);
  const [weekly, setWeekly] = useState([]);
  // Geçen haftanın AI değerlendirmeli raporu (/api/reports); alınamazsa
  // sayfa kural-tabanlı yerel değerlendirmeye geri düşer.
  const [aiReport, setAiReport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [apiError, setApiError] = useState("");

  const userName = getStoredName();

  useEffect(() => {
    let ignore = false;

    const loadReport = async () => {
      setLoading(true);

      try {
        const [
          habitsData,
          checkInsData,
          overviewData,
          weeklyData,
          aiReportData,
        ] = await Promise.all([
          getHabits(),
          getCheckIns(),
          getOverview(),
          getWeekly(todayLocal()),
          getOrGenerateLatestReport(),
        ]);

        if (ignore) {
          return;
        }

        setHabits(habitsData ?? []);
        setCheckIns(checkInsData ?? []);
        setOverview(overviewData ?? null);
        setWeekly(weeklyData ?? []);
        setAiReport(aiReportData ?? null);
        setApiError("");
      } catch (error) {
        if (!ignore) {
          setApiError(
            getApiErrorMessage(
              error,
              "Rapor verileri yüklenirken hata oluştu."
            )
          );
        }
      } finally {
        if (!ignore) {
          setLoading(false);
        }
      }
    };

    loadReport();

    return () => {
      ignore = true;
    };
  }, []);

  const reportSummary = useMemo(() => {
    /*
     * Genel başarı oranı backend'deki overview endpoint'inden gelir.
     * Bu oran rapor kartında tarihsel başarı oranı olarak gösterilir.
     */
    const successRate = overview
      ? Math.round(
          (overview.completion_rate ?? 0) * 100
        )
      : 0;

    /*
     * Ortalama ruh hâli bütün geçmiş check-in kayıtları üzerinden
     * hesaplanır.
     */
    const moodValues = checkIns
      .map((checkIn) => Number(checkIn.mood_score))
      .filter((value) => Number.isFinite(value));

    const averageMood = moodValues.length
      ? (
          moodValues.reduce(
            (total, moodValue) => total + moodValue,
            0
          ) / moodValues.length
        ).toFixed(1)
      : "–";

    /*
     * Haftalık tamamlanan ve kaçırılan check-in sayıları yalnızca
     * son 7 günlük weekly verisi üzerinden hesaplanır.
     */
    const weeklyDone = weekly.reduce(
      (total, day) =>
        total + Number(day.done ?? 0),
      0
    );

    const weeklyMissed = weekly.reduce(
      (total, day) =>
        total + Number(day.missed ?? 0),
      0
    );

    const weeklyTotalCheckIns =
      weeklyDone + weeklyMissed;

    const weeklySuccessRate = weeklyTotalCheckIns
      ? Math.round(
          (weeklyDone / weeklyTotalCheckIns) * 100
        )
      : 0;

    /*
     * Genel değerlendirme yalnızca son 7 günlük verilere göre
     * oluşturulur. Böylece tarihsel başarı oranı haftalık yorumla
     * karıştırılmaz.
     */
    let evaluation =
      "Bu hafta için henüz check-in bulunmuyor. Düzenli check-in yaptıkça gelişimin hakkında daha anlamlı değerlendirmeler oluşturulacaktır.";

    if (
      weeklyTotalCheckIns > 0 &&
      weeklyTotalCheckIns < 4
    ) {
      evaluation =
        "Bu haftaya ait henüz sınırlı sayıda check-in bulunuyor. Daha anlamlı bir gelişim değerlendirmesi için birkaç gün daha düzenli check-in yapmalısın.";
    } else if (weeklyTotalCheckIns >= 4) {
      if (weeklySuccessRate >= 80) {
        evaluation =
          "Bu hafta alışkanlıklarını büyük ölçüde sürdürebildin. Mevcut düzenini koruman uzun vadeli istikrarını destekleyecektir.";
      } else if (weeklySuccessRate >= 50) {
        evaluation =
          "Bu hafta alışkanlıklarını kısmen sürdürebildin. Kaçırdığın günlerde tekrar eden nedenleri incelemek rutinini güçlendirmene yardımcı olabilir.";
      } else {
        evaluation =
          "Bu hafta alışkanlıklarını sürdürmekte zorlanmış görünüyorsun. Daha küçük hedeflerle başlamak ve uygulama zamanını netleştirmek faydalı olabilir.";
      }
    }

    return {
      successRate,
      averageMood,
      weeklyDone,
      weeklyMissed,
      weeklyTotalCheckIns,
      weeklySuccessRate,
      evaluation,
    };
  }, [checkIns, overview, weekly]);

  const handlePrint = () => {
    window.print();
  };

  return (
    <main className="report-page">
      <div className="report-toolbar no-print">
        <Link
          to="/dashboard"
          className="report-back-button"
        >
          <FaArrowLeft />
          Dashboard’a Dön
        </Link>

        <button
          type="button"
          className="report-print-button"
          onClick={handlePrint}
        >
          <FaPrint />
          PDF Olarak Kaydet
        </button>
      </div>

      <article className="report-sheet">
        <header className="report-header">
          <div>
            <span className="report-brand">
              <FaBrain />
              Identity Coach
            </span>

            <h1>Haftalık Gelişim Raporu</h1>

            <p>
              {userName || "Kullanıcı"} için alışkanlık
              gelişim özeti
            </p>
          </div>

          <time>
            {REPORT_DATE_FORMATTER.format(new Date())}
          </time>
        </header>

        {apiError && (
          <div className="error">
            {apiError}
          </div>
        )}

        {loading ? (
          <p className="report-loading">
            Rapor hazırlanıyor...
          </p>
        ) : (
          <>
            <section className="report-metrics">
              <div className="report-metric-card">
                <strong>
                  {overview?.active_habit_count ?? 0}
                </strong>

                <span>Aktif alışkanlık</span>
              </div>

              <div className="report-metric-card">
                <strong>
                  %{reportSummary.successRate}
                </strong>

                <span>Başarı oranı</span>
              </div>

              <div className="report-metric-card">
                <strong>
                  {overview?.total_check_ins ?? 0}
                </strong>

                <span>Toplam check-in</span>
              </div>

              <div className="report-metric-card">
                <strong>
                  {reportSummary.averageMood}
                </strong>

                <span>Ortalama ruh hali</span>
              </div>
            </section>

            <section className="report-weekly-summary">
              <div>
                <span>Bu hafta tamamlanan</span>

                <strong>
                  {reportSummary.weeklyDone}
                </strong>
              </div>

              <div>
                <span>Bu hafta kaçırılan</span>

                <strong>
                  {reportSummary.weeklyMissed}
                </strong>
              </div>
            </section>

            <section className="report-section">
              <h2>Haftalık Check-in Grafiği</h2>

              <WeeklyChart days={weekly} />
            </section>

            <section className="report-section">
              <h2>Takip Edilen Alışkanlıklar</h2>

              {habits.length === 0 ? (
                <p className="report-empty-text">
                  Henüz kayıtlı alışkanlık bulunmuyor.
                </p>
              ) : (
                <div className="report-table-wrapper">
                  <table className="report-table">
                    <thead>
                      <tr>
                        <th>Alışkanlık</th>
                        <th>Kimlik hedefi</th>
                        <th>Sıklık</th>
                      </tr>
                    </thead>

                    <tbody>
                      {habits.map((habit) => (
                        <tr key={habit.id}>
                          <td>{habit.title}</td>

                          <td>
                            {habit.identity_text || "–"}
                          </td>

                          <td>
                            {habit.frequency || "–"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            <section className="report-evaluation">
              <h2>Genel Değerlendirme</h2>

              <p>
                {reportSummary.evaluation}
              </p>
            </section>

            {aiReport?.ai_evaluation && (
              <section className="report-evaluation report-ai-evaluation">
                <div className="report-ai-heading">
                  <FaBrain />
                  <h2>AI Koç Değerlendirmesi</h2>
                  <span className="report-ai-period">
                    {REPORT_DATE_FORMATTER.format(
                      new Date(`${aiReport.start_date}T00:00:00`)
                    )}{" "}
                    –{" "}
                    {REPORT_DATE_FORMATTER.format(
                      new Date(`${aiReport.end_date}T00:00:00`)
                    )}
                  </span>
                </div>

                <p>{aiReport.ai_evaluation}</p>

                <div className="report-ai-stats">
                  <span>
                    Haftalık başarı: %
                    {Math.round((aiReport.completion_rate ?? 0) * 100)}
                  </span>
                  <span>✅ {aiReport.done_count} tamamlanan</span>
                  <span>➖ {aiReport.missed_count} kaçırılan</span>
                </div>
              </section>
            )}
          </>
        )}
      </article>
    </main>
  );
}

export default Report;