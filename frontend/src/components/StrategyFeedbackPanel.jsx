import { useState } from "react";
import toast from "react-hot-toast";
import { FaRegThumbsDown, FaRegThumbsUp } from "react-icons/fa6";
import { sendStrategyFeedback } from "../services/coachService";

/**
 * Bir koçluk etkileşiminde önerilen stratejiler için 👍/👎 toplar.
 * Verilen her oy, retriever'ın bu kullanıcı için sıralamasını kişiselleştirir.
 */
function StrategyFeedbackPanel({ interactionId, strategies, title, onAllVoted }) {
  const [votes, setVotes] = useState({}); // strategyId -> true/false

  if (!interactionId || !strategies?.length) return null;

  const handleVote = async (strategyId, helpful) => {
    const previous = votes[strategyId];
    setVotes((v) => ({ ...v, [strategyId]: helpful }));
    try {
      await sendStrategyFeedback({ interactionId, strategyId, helpful });
      const next = { ...votes, [strategyId]: helpful };
      if (strategies.every((s) => next[s.id] !== undefined)) {
        onAllVoted?.();
      }
    } catch {
      setVotes((v) => ({ ...v, [strategyId]: previous }));
      toast.error("Geri bildirim kaydedilemedi, tekrar dene.");
    }
  };

  return (
    <section className="strategy-feedback-panel">
      <h3>{title || "Bu stratejiler senin için işe yarar mı?"}</h3>
      <p className="strategy-feedback-hint">
        Oyların, koçun sana bir dahaki sefere neyi önereceğini kişiselleştirir.
      </p>

      <ul>
        {strategies.map((strategy) => {
          const vote = votes[strategy.id];
          return (
            <li key={strategy.id}>
              <span className="feedback-strategy-title">{strategy.title}</span>

              <span className="feedback-buttons">
                <button
                  type="button"
                  className={vote === true ? "vote-btn up active" : "vote-btn up"}
                  onClick={() => handleVote(strategy.id, true)}
                  aria-label={`${strategy.title} işe yaradı`}
                >
                  <FaRegThumbsUp />
                </button>

                <button
                  type="button"
                  className={vote === false ? "vote-btn down active" : "vote-btn down"}
                  onClick={() => handleVote(strategy.id, false)}
                  aria-label={`${strategy.title} işe yaramadı`}
                >
                  <FaRegThumbsDown />
                </button>
              </span>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

export default StrategyFeedbackPanel;
