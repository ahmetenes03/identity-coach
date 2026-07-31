import api from "./api";

export const getReports = async () => {
  const response = await api.get("/api/reports");
  return response.data;
};

/**
 * Geçen haftanın (Pzt-Paz) AI değerlendirmeli raporunu üretir.
 * Rapor zaten varsa backend 409 döner; bu durumda mevcut listeden
 * en yenisi kullanılmalıdır (bkz. getOrGenerateLatestReport).
 */
export const generateWeeklyReport = async (startDate, endDate) => {
  const response = await api.post("/api/reports/generate", {
    start_date: startDate || undefined,
    end_date: endDate || undefined,
  });
  return response.data;
};

/**
 * Rapor sayfası için tek çağrı: önce üretmeyi dener (idempotent değilse
 * 409'da mevcut olanı listeden alır). Rapor üretilemezse null döner —
 * sayfa kural-tabanlı yerel değerlendirmesine geri düşer.
 */
export const getOrGenerateLatestReport = async (startDate, endDate) => {
  try {
    return await generateWeeklyReport(startDate, endDate);
  } catch (error) {
    if (error.response?.status === 409) {
      const reports = await getReports();
      return reports?.[0] ?? null;
    }
    return null;
  }
};