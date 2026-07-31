import {
  useEffect,
  useMemo,
  useState,
} from "react";

import {
  Link,
  NavLink,
  useNavigate,
} from "react-router-dom";

import toast from "react-hot-toast";

import {
  FaPlus,
  FaCheckCircle,
  FaChartLine,
  FaBrain,
  FaSignOutAlt,
  FaListUl,
  FaFileAlt,
  FaSmile,
  FaLightbulb,
} from "react-icons/fa";

import HabitCard from "../components/HabitCard";
import WeeklyChart from "../components/WeeklyChart";

import {
  deleteHabit,
  getCheckIns,
  getHabits,
} from "../services/habitService";

import {
  getOverview,
  getWeekly,
  getCurrentWeekByHabit,
} from "../services/statsService";

import {
  getStoredName,
  logoutUser,
} from "../services/authService";

import {
  getApiErrorMessage,
} from "../services/api";

import {
  todayLocal,
} from "../utils/date";

import "../styles/dashboard.css";

const dayNameFormatter =
  new Intl.DateTimeFormat(
    "tr-TR",
    {
      weekday: "long",
    }
  );

function Dashboard() {
  const [habits, setHabits] = useState([]);
  const [checkIns, setCheckIns] = useState([]);
  const [overview, setOverview] = useState(null);
  const [weekly, setWeekly] = useState([]);
  const [currentWeek, setCurrentWeek] =
    useState(null);

  const [loading, setLoading] =
    useState(true);

  const [apiError, setApiError] =
    useState("");

  const [refreshKey, setRefreshKey] =
    useState(0);

  const navigate = useNavigate();
  const userName = getStoredName();

  useEffect(() => {
    let ignore = false;

    const loadDashboard = async () => {
      setLoading(true);

      try {
        const [
          habitsData,
          checkInsData,
          overviewData,
          weeklyData,
          currentWeekData,
        ] = await Promise.all([
          getHabits(),
          getCheckIns(),
          getOverview(),
          getWeekly(todayLocal()),
          getCurrentWeekByHabit(
            todayLocal()
          ),
        ]);

        if (ignore) {
          return;
        }

        setHabits(habitsData ?? []);
        setCheckIns(checkInsData ?? []);
        setOverview(overviewData ?? null);
        setWeekly(weeklyData ?? []);
        setCurrentWeek(
          currentWeekData ?? null
        );
        setApiError("");
      } catch (error) {
        if (!ignore) {
          setApiError(
            getApiErrorMessage(
              error,
              "Dashboard verileri yüklenirken hata oluştu."
            )
          );
        }
      } finally {
        if (!ignore) {
          setLoading(false);
        }
      }
    };

    loadDashboard();

    return () => {
      ignore = true;
    };
  }, [refreshKey]);

  const dashboardAnalysis = useMemo(() => {
    const successRate = Math.round(
      (
        currentWeek?.totals
          ?.completion_rate ?? 0
      ) * 100
    );

    /*
     * Haftalık ortalama ruh hâli:
     *
     * Sadece içinde bulunulan haftanın
     * pazartesi gününden bugüne kadar
     * girilen ve ruh hâli puanı bulunan
     * check-in kayıtları kullanılır.
     */
    const moodValues = checkIns
      .filter((checkIn) => {
        const isInCurrentWeek =
          currentWeek?.start_date &&
          checkIn.check_date >=
            currentWeek.start_date &&
          checkIn.check_date <=
            todayLocal();

        const hasMood =
          checkIn.mood_score !== null &&
          checkIn.mood_score !==
            undefined;

        return (
          isInCurrentWeek &&
          hasMood
        );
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

    const weeklyTotals = {
      done:
        currentWeek?.totals?.done ?? 0,

      missed:
        (
          currentWeek?.totals
            ?.explicit_missed ?? 0
        ) +
        (
          currentWeek?.totals
            ?.not_checked_in ?? 0
        ),
    };

    const weeklyTotalCheckIns =
      currentWeek?.totals?.expected ?? 0;

    const weeklySuccessRate =
      weeklyTotalCheckIns > 0
        ? Math.round(
            (
              weeklyTotals.done /
              weeklyTotalCheckIns
            ) * 100
          )
        : 0;

    const bestDayData = weekly.reduce(
      (bestDay, currentDay) => {
        const currentDone = Number(
          currentDay.done ?? 0
        );

        if (currentDone === 0) {
          return bestDay;
        }

        if (
          !bestDay ||
          currentDone >
            Number(bestDay.done ?? 0)
        ) {
          return currentDay;
        }

        return bestDay;
      },
      null
    );

    let bestDay =
      "Bu hafta veri yok";

    if (
      weeklyTotalCheckIns > 0 &&
      !bestDayData
    ) {
      bestDay =
        "Henüz tamamlanan gün yok";
    }

    if (bestDayData?.date) {
      bestDay =
        dayNameFormatter.format(
          new Date(
            `${bestDayData.date}T00:00:00`
          )
        );
    }

    let analysisTitle =
      "Haftalık değerlendirme için veri birikiyor";

    let analysisText =
      "Bu hafta henüz check-in bulunmuyor. Düzenli check-in yaptıkça haftalık gelişimin hakkında daha anlamlı yorumlar oluşturulacaktır.";

    if (
      weeklyTotalCheckIns > 0 &&
      weeklyTotalCheckIns < 4
    ) {
      analysisText =
        "Bu haftaya ait henüz sınırlı sayıda check-in var. Daha anlamlı bir değerlendirme için birkaç gün daha düzenli check-in yapmalısın.";
    } else if (
      weeklyTotalCheckIns >= 4
    ) {
      analysisTitle = bestDayData
        ? `En güçlü gün: ${bestDay}`
        : "Haftalık sonuçların";

      if (weeklySuccessRate >= 80) {
        analysisText =
          "Bu haftaki check-in sonuçların olumlu görünüyor. Bu düzeni sürdürmen, alışkanlıklarının daha istikrarlı hâle gelmesine yardımcı olabilir.";
      } else if (
        weeklySuccessRate >= 50
      ) {
        analysisText =
          "Bu hafta alışkanlıklarını kısmen sürdürebildin. Kaçırdığın günlerde tekrar eden nedenleri inceleyerek rutinini daha uygulanabilir hâle getirebilirsin.";
      } else {
        analysisText =
          "Bu hafta alışkanlıklarını sürdürmekte zorlanmış görünüyorsun. Daha küçük adımlarla başlamak ve uygulama zamanını netleştirmek yardımcı olabilir.";
      }
    }

    return {
      successRate,
      averageMood,
      bestDay,
      analysisTitle,
      analysisText,
      weeklyTotalCheckIns,
    };
  }, [
    checkIns,
    currentWeek,
    weekly,
  ]);

  const handleDeleteHabit = async (
    habitId
  ) => {
    try {
      await deleteHabit(habitId);

      toast.success(
        "Alışkanlık silindi."
      );

      setRefreshKey(
        (currentKey) =>
          currentKey + 1
      );
    } catch (error) {
      toast.error(
        getApiErrorMessage(
          error,
          "Silme işlemi sırasında hata oluştu."
        )
      );
    }
  };

  const handleLogout = () => {
    logoutUser();
    navigate("/");
  };

  const getLatestCheckIn = (
    habitId
  ) =>
    checkIns
      .filter(
        (checkIn) =>
          checkIn.habit_id === habitId
      )
      .reduce(
        (latest, current) => {
          if (!latest) {
            return current;
          }

          return (
            current.check_date >
            latest.check_date
          )
            ? current
            : latest;
        },
        null
      );

  const getTodayCheckIn = (
    habitId
  ) =>
    checkIns.find(
      (checkIn) =>
        checkIn.habit_id ===
          habitId &&
        checkIn.check_date ===
          todayLocal()
    ) ?? null;

  return (
    <div className="dashboard-page">
      <aside className="dashboard-sidebar">
        <h2>
          <FaBrain />
          Identity Coach
        </h2>

        <nav>
          <NavLink to="/dashboard">
            <FaListUl />
            Dashboard
          </NavLink>

          <NavLink to="/habit/create">
            <FaPlus />
            Yeni Alışkanlık
          </NavLink>

          <NavLink to="/report">
            <FaFileAlt />
            Gelişim Raporu
          </NavLink>
        </nav>

        <button
          type="button"
          className="logout-button"
          onClick={handleLogout}
        >
          <FaSignOutAlt />
          Çıkış Yap
        </button>
      </aside>

      <main className="dashboard-main">
        <header className="dashboard-header">
          <div>
            <h1>
              Hoş geldin
              {userName
                ? `, ${
                    userName.split(
                      " "
                    )[0]
                  }`
                : ""}
              {" 👋"}
            </h1>

            <p>
              Bugün attığın her küçük
              adım, kimliğine verilmiş
              bir oy.
            </p>
          </div>

          <div className="dashboard-header-actions">
            <Link
              to="/report"
              className="report-button"
            >
              <FaFileAlt />
              Raporu Gör
            </Link>

            <Link
              to="/habit/create"
              className="add-habit-button"
            >
              <FaPlus />
              Yeni Alışkanlık
            </Link>
          </div>
        </header>

        {apiError && (
          <div className="error">
            {apiError}
          </div>
        )}

        <section className="stats-grid dashboard-stats-grid">
          <div className="stat-card">
            <div className="stat-icon brand">
              <FaListUl />
            </div>

            <h3>
              {overview
                ? overview
                    .active_habit_count
                : "–"}

              <span className="stat-sub">
                / 3
              </span>
            </h3>

            <p>Aktif Alışkanlık</p>
          </div>

          <div className="stat-card">
            <div className="stat-icon success">
              <FaChartLine />
            </div>

            <h3>
              %
              {
                dashboardAnalysis
                  .successRate
              }
            </h3>

            <p>
              Haftalık Başarı Oranı
            </p>
          </div>

          <div className="stat-card">
            <div className="stat-icon violet">
              <FaCheckCircle />
            </div>

            <h3>
              {currentWeek?.totals
                ?.expected ?? 0}
            </h3>

            <p>Beklenen Check-in</p>
          </div>

          <div className="stat-card">
            <div className="stat-icon mood">
              <FaSmile />
            </div>

            <h3>
              {
                dashboardAnalysis
                  .averageMood
              }
            </h3>

            <p>
              Haftalık Ortalama Ruh Hali
            </p>
          </div>
        </section>

        <section className="dashboard-analysis-card">
          <div className="analysis-icon">
            <FaLightbulb />
          </div>

          <div>
            <span>
              Bu haftanın analizi
            </span>

            <h2>
              {
                dashboardAnalysis
                  .analysisTitle
              }
            </h2>

            <p>
              {
                dashboardAnalysis
                  .analysisText
              }
            </p>
          </div>
        </section>

        <section className="chart-card">
          <h2>
            Haftalık Check-in Grafiği
          </h2>

          <WeeklyChart
            data={currentWeek}
          />
        </section>

        <section className="habit-section">
          <div className="section-header">
            <h2>Alışkanlıklarım</h2>

            <p>
              Kimlik temelli
              alışkanlıklarını buradan
              takip edebilirsin.
            </p>
          </div>

          {loading ? (
            <p className="loading-text">
              Alışkanlıklar yükleniyor...
            </p>
          ) : habits.length === 0 ? (
            <div className="empty-state">
              <FaBrain />

              <h3>
                İlk alışkanlığını oluştur
              </h3>

              <p>
                Identity Coach,
                alışkanlıklarını kimlik
                temelli hedeflerle takip
                etmene yardımcı olur.
              </p>

              <Link
                to="/habit/create"
                className="empty-button"
              >
                Alışkanlık Oluştur
              </Link>
            </div>
          ) : (
            <div className="habit-list">
              {habits.map((habit) => (
                <HabitCard
                  key={habit.id}
                  habit={habit}
                  latestCheckIn={
                    getLatestCheckIn(
                      habit.id
                    )
                  }
                  todayCheckIn={
                    getTodayCheckIn(
                      habit.id
                    )
                  }
                  onDelete={
                    handleDeleteHabit
                  }
                />
              ))}
            </div>
          )}
        </section>
      </main>
    </div>
  );
}

export default Dashboard;