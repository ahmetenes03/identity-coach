import api from "./api";

/**
 * Kaçırılan alışkanlık için AI koçtan yansıma/öneri ister.
 * @param {{habit_id: string, reason_text: string, check_in_id?: string}} payload
 */
export const reflectOnFailure = async (payload) => {
  const response = await api.post("/api/coach/reflect", payload);
  return response.data;
};

export const getStrategies = async () => {
  const response = await api.get("/api/coach/strategies");
  return response.data;
};

/** Önerilen bir stratejiye 👍/👎 kaydeder (kişiselleştirme sinyali). */
export const sendStrategyFeedback = async ({ interactionId, strategyId, helpful }) => {
  await api.post("/api/coach/feedback", {
    interaction_id: interactionId,
    strategy_id: strategyId,
    helpful,
  });
};

/** Bu alışkanlık için henüz oylanmamış son koçluk etkileşimi (yoksa null). */
export const getLatestCoachInteraction = async (habitId) => {
  const response = await api.get("/api/coach/interactions/latest", {
    params: { habit_id: habitId },
  });
  return response.data;
};
