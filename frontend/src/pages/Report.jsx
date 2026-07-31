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
  getCurrentWeekByHabit,
} from "../services/statsService";

import { getStoredName } from "../services/authService";
import { getApiErrorMessage } from "../services/api";
import { getOrGenerateLatestReport } from "../services/reportService";
import { todayLocal } from "../utils/date";

import "../styles/report.css";

const REPORT_DATE_FORMATTER =
  new Intl.DateTimeFormat("tr-TR", {
    dateStyle: "long",
  });

/*
 * Daha önce veritabanına kaydedilmiş eski AI metinlerini
 * de ekranda anlaşılır hâle getirir.
 */
const formatAiEvaluation = (aiReport) => {
  if (!aiReport?.ai_evaluation) {
    return "";
  }

  const doneCount =
    Number(aiReport.done_count ?? 0);

  const missedCount =
    Number(aiReport.missed_count ?? 0);

  const expectedCount =
    doneCount + missedCount;

  const successRate = Math.round(
    Number(aiReport.completion_rate ?? 0) * 100
  );

  const clearSummary =
    `Pazartesiden bugüne kadar değerlendirilen ` +
    `${expectedCount} alışkanlık uygulamasının ` +
    `${doneCount} tanesini gerçekleştirdin. ` +
    `Şu ana kadarki haftalık başarı oranın ` +
    `%${successRate}.`;

  /*
   * Eski fallback cümlesini yenisiyle değiştirir.
   */
  if (
    /Bu hafta %\d+ başarı oranıyla \d+ check-in tamamladın\./
      .test(aiReport.ai_evaluation)
  ) {
    return aiReport.ai_evaluation.replace(
      /Bu hafta %\d+ başarı oranıyla \d+ check-in tamamladın\./,
      clearSummary
    );
  }

  /*
   * Yeni backend metni zaten doğruysa tekrar ekleme.
   */
  if (
    aiReport.ai_evaluation.startsWith(
      "Bu hafta toplam"
    )
  ) {
    return aiReport.ai_evaluation;
  }

  /*
   * Gemini farklı bir giriş cümlesi oluşturduysa
   * AI metnine dokunmadan önüne açık özeti ekler.
   */
  return `${clearSummary} ${aiReport.ai_evaluation}`;
};

function Report() {
  const [habits, setHabits] = useState([]);
  const [checkIns, setCheckIns] = useState([]);
  const [overview, setOverview] = useState(null);
  const [currentWeek, setCurrentWeek] =
    useState(null);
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
          currentWeekData,
        ] = await Promise.all([
          getHabits(),
          getCheckIns(),
          getOverview(),
          getCurrentWeekByHabit(todayLocal()),
        ]);

        /*
         * AI raporu haftanın pazartesi gününden
         * bugüne kadar olan dönemi kapsar.
         */
        const reportEndDate = todayLocal();

        const aiReportData =
          currentWeekData?.start_date <=
          reportEndDate
            ? await getOrGenerateLatestReport(
                currentWeekData.start_date,
                reportEndDate
              )
            : null;

        if (ignore) {
          return;
        }

        setHabits(habitsData ?? []);
        setCheckIns(checkInsData ?? []);
        setOverview(overviewData ?? null);
        setCurrentWeek(
          currentWeekData ?? null
        );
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
    const successRate = Math.round(
      (
        currentWeek?.totals
          ?.completion_rate ?? 0
      ) * 100
    );

    /*
     * Yalnızca içinde bulunulan haftada girilen
     * ruh hâli puanları kullanılır.
     */
    const moodValues = checkIns
      .filter((checkIn) => {
        const isInCurrentWeek =
          currentWeek?.start_date &&
          checkIn.check_date >=
            currentWeek.start_date &&
          checkIn.check_date <= todayLocal();

        const hasMood =
          checkIn.mood_score !== null &&
          checkIn.mood_score !== undefined;

        return isInCurrentWeek && hasMood;
      })
      .map((checkIn) =>
        Number(checkIn.mood_score)
      )
      .filter((value) =>
        Number.isFinite(value)
      );

    const averageMood =
      moodValues.length > 0
        ? (
            moodValues.reduce(
              (total, moodValue) =>
                total + moodValue,
              0
            ) / moodValues.length
          ).toFixed(1)
        : "–";

    const weeklyDone =
      currentWeek?.totals?.done ?? 0;

    const weeklyExplicitMissed =
      currentWeek?.totals
        ?.explicit_missed ?? 0;

    const weeklyNotCheckedIn =
      currentWeek?.totals
        ?.not_checked_in ?? 0;

    const weeklyNotDone =
      weeklyExplicitMissed +
      weeklyNotCheckedIn;

    const weeklyExpected =
      currentWeek?.totals?.expected ?? 0;

    const weeklySuccessRate =
      weeklyExpected > 0
        ? Math.round(
            (
              weeklyDone /
              weeklyExpected
            ) * 100
          )
        : 0;

    let evaluation =
      "Bu hafta için henüz alışkanlık uygulaması beklenmiyor. Düzenli check-in yaptıkça gelişimin hakkında daha anlamlı değerlendirmeler oluşturulacaktır.";

    if (
      weeklyExpected > 0 &&
      weeklyExpected < 4
    ) {
      evaluation =
        "Bu haftaya ait henüz sınırlı veri bulunuyor. Daha anlamlı bir gelişim değerlendirmesi için birkaç gün daha düzenli check-in yapmalısın.";
    } else if (weeklyExpected >= 4) {
      if (weeklySuccessRate >= 80) {
        evaluation =
          "Bu hafta alışkanlıklarını büyük ölçüde sürdürebildin. Mevcut düzenini koruman uzun vadeli istikrarını destekleyecektir.";
      } else if (
        weeklySuccessRate >= 50
      ) {
        evaluation =
          "Bu hafta alışkanlıklarını kısmen sürdürebildin. Yapılmayan alışkanlıkların nedenlerini incelemek rutinini güçlendirmene yardımcı olabilir.";
      } else {
        evaluation =
          "Bu hafta alışkanlıklarını sürdürmekte zorlanmış görünüyorsun. Daha küçük hedeflerle başlamak ve uygulama zamanını netleştirmek faydalı olabilir.";
      }
    }

    return {
      successRate,
      averageMood,
      weeklyDone,
      weeklyExplicitMissed,
      weeklyNotCheckedIn,
      weeklyNotDone,
      weeklyExpected,
      weeklySuccessRate,
      evaluation,
    };
  }, [checkIns, currentWeek]);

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

            <h1>
              Haftalık Gelişim Raporu
            </h1>

            <p>
              {userName || "Kullanıcı"} için
              alışkanlık gelişim özeti
            </p>
          </div>

          <time>
            {REPORT_DATE_FORMATTER.format(
              new Date()
            )}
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
                  {overview?.active_habit_count ??
                    0}
                </strong>

                <span>
                  Aktif alışkanlık
                </span>
              </div>

              <div className="report-metric-card">
                <strong>
                  %
                  {
                    reportSummary
                      .successRate
                  }
                </strong>

                <span>
                  Haftalık başarı oranı
                </span>
              </div>

              <div className="report-metric-card">
                <strong>
                  {
                    reportSummary
                      .weeklyExpected
                  }
                </strong>

                <span>
                  Beklenen uygulama
                </span>
              </div>

              <div className="report-metric-card">
                <strong>
                  {
                    reportSummary
                      .averageMood
                  }
                </strong>

                <span>
                  Haftalık ortalama ruh
                  hali
                </span>
              </div>
            </section>

            <section className="report-weekly-summary">
              <div>
                <span>
                  Bu hafta yapıldı
                </span>

                <strong>
                  {
                    reportSummary
                      .weeklyDone
                  }
                </strong>
              </div>

              <div>
                <span>
                  Bu hafta yapılmadı
                </span>

                <strong>
                  {
                    reportSummary
                      .weeklyNotDone
                  }
                </strong>
              </div>
            </section>

            <section className="report-section">
              <h2>
                Haftalık Check-in Grafiği
              </h2>

              <WeeklyChart
                data={currentWeek}
              />
            </section>

            <section className="report-section">
              <h2>
                Takip Edilen Alışkanlıklar
              </h2>

              {habits.length === 0 ? (
                <p className="report-empty-text">
                  Henüz kayıtlı alışkanlık
                  bulunmuyor.
                </p>
              ) : (
                <div className="report-table-wrapper">
                  <table className="report-table">
                    <thead>
                      <tr>
                        <th>
                          Alışkanlık
                        </th>

                        <th>
                          Kimlik hedefi
                        </th>

                        <th>
                          Sıklık
                        </th>

                        <th>
                          Başlangıç tarihi
                        </th>
                      </tr>
                    </thead>

                    <tbody>
                      {habits.map(
                        (habit) => {
                          const weeklyHabit =
                            currentWeek
                              ?.habits
                              ?.find(
                                (item) =>
                                  item.habit_id ===
                                  habit.id
                              );

                          return (
                            <tr key={habit.id}>
                              <td>
                                {habit.title}
                              </td>

                              <td>
                                {habit
                                  .identity_text ||
                                  "–"}
                              </td>

                              <td>
                                {habit
                                  .frequency ||
                                  "–"}
                              </td>

                              <td>
                                {habit.created_at
                                  ? REPORT_DATE_FORMATTER
                                      .format(
                                        new Date(
                                          `${
                                            habit.created_at.slice(
                                              0,
                                              10
                                            )
                                          }T00:00:00`
                                        )
                                      )
                                  : "–"}

                                {weeklyHabit
                                  ?.is_new && (
                                  <span className="report-new-badge">
                                    Yeni
                                  </span>
                                )}
                              </td>
                            </tr>
                          );
                        }
                      )}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            <section className="report-evaluation">
              <h2>
                Genel Değerlendirme
              </h2>

              <p>
                {
                  reportSummary
                    .evaluation
                }
              </p>
            </section>

            {aiReport?.ai_evaluation && (
              <section className="report-evaluation report-ai-evaluation">
                <div className="report-ai-heading">
                  <FaBrain />

                  <h2>
                    AI Koç Değerlendirmesi
                  </h2>

                  <span className="report-ai-period">
                    {REPORT_DATE_FORMATTER.format(
                      new Date(
                        `${aiReport.start_date}T00:00:00`
                      )
                    )}{" "}
                    –{" "}
                    {REPORT_DATE_FORMATTER.format(
                      new Date(
                        `${aiReport.end_date}T00:00:00`
                      )
                    )}
                  </span>
                </div>

                <p>
                  {formatAiEvaluation(
                    aiReport
                  )}
                </p>

                <div className="report-ai-stats">
                  <span>
                    Şu ana kadarki başarı: %
                    {Math.round(
                      (
                        aiReport
                          .completion_rate ?? 0
                      ) * 100
                    )}
                  </span>

                  <span>
                    ✅{" "}
                    {aiReport.done_count}{" "}
                    kez yapıldı
                  </span>

                  <span>
                    ➖{" "}
                    {aiReport.missed_count}{" "}
                    kez yapılmadı
                  </span>

                  {aiReport.provider && (
                    <span>
                      🤖 Kaynak:{" "}
                      {aiReport.provider ===
                      "gemini"
                        ? "Gemini"
                        : aiReport.provider ===
                            "offline"
                          ? "Çevrimdışı koç"
                          : "Yedek değerlendirme"}
                    </span>
                  )}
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