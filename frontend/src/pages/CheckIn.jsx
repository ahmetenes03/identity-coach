import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { FaCheckCircle } from "react-icons/fa";

import Button from "../components/Button";
import MoodRating from "../components/MoodRating";
import FailureReasonForm from "../components/FailureReasonForm";
import StrategyFeedbackPanel from "../components/StrategyFeedbackPanel";

import {
  createCheckIn,
  getCheckIns,
  getHabitById,
} from "../services/habitService";
import { getLatestCoachInteraction } from "../services/coachService";

import { getApiErrorMessage } from "../services/api";
import { todayLocal } from "../utils/date";

import "../styles/checkin.css";

const REASON_LABELS = {
  tired: "Yorgundum",
  time: "Zaman bulamadım",
  forgot: "Unuttum",
  motivation: "Motivasyonum yoktu",
  difficult: "Çok zor geldi",
  other: "Başka bir neden",
};

function CheckIn() {
  const { id } = useParams();
  const navigate = useNavigate();

  const [habit, setHabit] = useState(null);
  const [status, setStatus] = useState("");
  const [moodScore, setMoodScore] = useState(5);
  const [failureReason, setFailureReason] = useState("");
  const [reasonDetail, setReasonDetail] = useState("");
  const [note, setNote] = useState("");
  const [apiError, setApiError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [alreadyCheckedIn, setAlreadyCheckedIn] = useState(false);
  const [loading, setLoading] = useState(true);
  // Bu alışkanlık için henüz oylanmamış son koç önerisi (varsa sorulur).
  const [pendingFeedback, setPendingFeedback] = useState(null);

  useEffect(() => {
    let ignore = false;

    const loadCheckInPage = async () => {
      setLoading(true);

      try {
        const [selectedHabit, checkIns, latestInteraction] = await Promise.all([
          getHabitById(id),
          getCheckIns(),
          // Geri bildirim sorusu kritik değil; hata verirse akışı bozmasın.
          getLatestCoachInteraction(id).catch(() => null),
        ]);

        if (ignore) return;

        if (!selectedHabit) {
          navigate("/dashboard");
          return;
        }

        const todayCheckIn = (checkIns ?? []).find(
          (checkIn) =>
            checkIn.habit_id === id &&
            checkIn.check_date === todayLocal()
        );

        setHabit(selectedHabit);
        setAlreadyCheckedIn(Boolean(todayCheckIn));
        setPendingFeedback(latestInteraction ?? null);
        setApiError("");
      } catch (error) {
        if (!ignore) {
          setApiError(
            getApiErrorMessage(
              error,
              "Check-in bilgileri yüklenirken hata oluştu."
            )
          );
        }
      } finally {
        if (!ignore) {
          setLoading(false);
        }
      }
    };

    loadCheckInPage();

    return () => {
      ignore = true;
    };
  }, [id, navigate]);

  const handleStatusChange = (selectedStatus) => {
    setStatus(selectedStatus);
    setApiError("");

    if (selectedStatus === "done") {
      setFailureReason("");
      setReasonDetail("");
    }
  };

  const validateForm = () => {
    if (!status) {
      setApiError("Lütfen Yaptım veya Yapmadım seçeneğini seç.");
      return false;
    }

    if (
      !Number.isInteger(Number(moodScore)) ||
      Number(moodScore) < 1 ||
      Number(moodScore) > 10
    ) {
      setApiError("Lütfen 1 ile 10 arasında bir ruh hâli puanı seç.");
      return false;
    }

    if (status === "missed" && !failureReason) {
      setApiError("Lütfen alışkanlığı neden yapamadığını seç.");
      return false;
    }

    return true;
  };

  const buildCheckInNote = () => {
    if (status === "done") {
      return note.trim();
    }

    return [
      `Neden: ${REASON_LABELS[failureReason]}`,
      reasonDetail.trim()
        ? `Açıklama: ${reasonDetail.trim()}`
        : "",
      note.trim()
        ? `Ek not: ${note.trim()}`
        : "",
    ]
      .filter(Boolean)
      .join(" | ");
  };

  const goToRecommendation = (checkInId) => {
    navigate(`/recommendation/${id}`, {
      state: {
        checkInId: checkInId ?? null,
        habit,
        status,
        moodScore: Number(moodScore),
        failureReason,
        reasonDetail,
      },
    });
  };

  const handleSubmit = async (event) => {
    event.preventDefault();

    if (!validateForm()) return;

    setSubmitting(true);
    setApiError("");

    try {
      const createdCheckIn = await createCheckIn({
        // UUID olduğu için string olarak gönderilmeli.
        habit_id: id,
        check_date: todayLocal(),
        status,

        // Backend güncellendiğinde hem done hem missed için kaydedilecek.
        mood_score: Number(moodScore),

        note: buildCheckInNote(),
      });

      goToRecommendation(createdCheckIn?.id);
    } catch (error) {
      if (error.response?.status === 409) {
        setAlreadyCheckedIn(true);
        setApiError(
          "Bu alışkanlık için bugün zaten check-in yaptın."
        );
        setSubmitting(false);
        return;
      }

      setApiError(
        getApiErrorMessage(
          error,
          "Check-in kaydedilirken bir hata oluştu."
        )
      );

      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <main className="checkin-page">
        <section className="checkin-card">
          <p className="checkin-loading">
            Alışkanlık bilgileri yükleniyor...
          </p>
        </section>
      </main>
    );
  }

  if (!habit) {
    return (
      <main className="checkin-page">
        <section className="checkin-card">
          {apiError && (
            <div className="checkin-error">
              {apiError}
            </div>
          )}

          <Button onClick={() => navigate("/dashboard")}>
            Dashboard'a Dön
          </Button>
        </section>
      </main>
    );
  }

  if (alreadyCheckedIn) {
    return (
      <main className="checkin-page">
        <section className="checkin-card already-checked-card">
          <div className="checkin-icon checkin-icon-success">
            <FaCheckCircle />
          </div>

          <h1>Bugünkü Check-in Tamamlandı</h1>

          <p className="checkin-subtitle">
            <strong>{habit.title}</strong> alışkanlığı için bugün
            zaten check-in yaptın. Aynı alışkanlık için aynı gün
            yalnızca bir check-in kaydedilebilir.
          </p>

          {apiError && (
            <div className="checkin-error">
              {apiError}
            </div>
          )}

          <Button onClick={() => navigate("/dashboard")}>
            Dashboard'a Dön
          </Button>
        </section>
      </main>
    );
  }

  return (
    <main className="checkin-page">
      <section className="checkin-card">
        <div className="checkin-icon">
          <FaCheckCircle />
        </div>

        <h1>Günlük Check-in</h1>

        <p className="checkin-subtitle">
          Bugün <strong>{habit.title}</strong> alışkanlığını
          gerçekleştirdin mi?
        </p>

        {pendingFeedback && (
          <StrategyFeedbackPanel
            interactionId={pendingFeedback.interaction_id}
            strategies={pendingFeedback.strategies}
            title="Geçen sefer önerdiğim stratejiler işe yaradı mı?"
            onAllVoted={() => setPendingFeedback(null)}
          />
        )}

        {apiError && (
          <div className="checkin-error">
            {apiError}
          </div>
        )}

        <form onSubmit={handleSubmit}>
          <div className="checkin-options">
            <button
              type="button"
              className={
                status === "done"
                  ? "status-button done active"
                  : "status-button done"
              }
              onClick={() => handleStatusChange("done")}
            >
              <span>✅</span>
              <strong>Yaptım</strong>
              <small>Bugünkü hedefimi tamamladım.</small>
            </button>

            <button
              type="button"
              className={
                status === "missed"
                  ? "status-button missed active"
                  : "status-button missed"
              }
              onClick={() => handleStatusChange("missed")}
            >
              <span>❌</span>
              <strong>Yapmadım</strong>
              <small>Bugün hedefimi tamamlayamadım.</small>
            </button>
          </div>

          {/* Ruh hâli hem Yaptım hem Yapmadım durumunda alınır. */}
          {status && (
            <MoodRating
              value={moodScore}
              onChange={setMoodScore}
            />
          )}

          {status === "missed" && (
            <FailureReasonForm
              selectedReason={failureReason}
              reasonDetail={reasonDetail}
              onReasonChange={setFailureReason}
              onReasonDetailChange={setReasonDetail}
            />
          )}

          {status && (
            <div className="checkin-note-section">
              <label htmlFor="checkInNote">
                {status === "done"
                  ? "Bugün neyin iyi gitmesini sağladı? (isteğe bağlı)"
                  : "Eklemek istediğin başka bir not var mı? (isteğe bağlı)"}
              </label>

              <textarea
                id="checkInNote"
                value={note}
                onChange={(event) => setNote(event.target.value)}
                placeholder={
                  status === "done"
                    ? "Örn: Sabah erken başladığım için daha kolay oldu."
                    : "Bugünkü deneyimini biraz daha anlatabilirsin."
                }
                maxLength={500}
              />
            </div>
          )}

          {status && (
            <Button
              type="submit"
              disabled={submitting}
            >
              {submitting
                ? "Kaydediliyor..."
                : status === "missed"
                  ? "Kaydet ve Koçtan Öneri Al"
                  : "Check-in'i Kaydet"}
            </Button>
          )}
        </form>
      </section>
    </main>
  );
}

export default CheckIn;