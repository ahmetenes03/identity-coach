import { reflectOnFailure } from "./coachService";

// Kaçırma sebebi seçeneklerinin (FailureReasonForm) serbest-metin karşılığı.
// Bu metin koça reason_text olarak gider; koç kendi kategorisini üretir.
const REASON_LABELS = {
  tired: "Yorgundum, enerjim yoktu",
  time: "Zaman bulamadım, çok yoğundum",
  forgot: "Unuttum, aklımdan çıktı",
  motivation: "Motivasyonum yoktu, canım istemedi",
  difficult: "Çok zor geldi, gözümde büyüdü",
  other: "Başka bir neden",
};

// "done" durumunda koç akışı çalışmaz (koç başarısızlık içindir); başarıyı
// pekiştiren, GÜNÜN RUH HÂLİNE göre değişen bir olumlu kart gösterilir.
const DONE_VARIANTS = {
  // Düşük mood (≤4): "buna rağmen yaptın" — öz-şefkat vurgusu.
  low: {
    category_label: "Güçlü Duruş",
    title: "Zor bir günde bile yaptın",
    summary:
      "Ruh hâlin düşükken bile alışkanlığını tamamladın — bu, motivasyona değil kimliğine dayandığının en güçlü kanıtı.",
    strategyName: "Öz-Şefkat + Kimlik",
    source: "Kristin Neff - Self-Compassion",
    steps: [
      "Bugün kendine nazik davran; zor bir günde yaptığını takdir et.",
      "Bu tamamlamayı 'kanıt defterine' yaz: kötü günde bile yapabiliyorsun.",
      "Yarın için beklentiyi yüksek tutma; küçük bir tekrar yeterli.",
    ],
    example:
      "Bugün 3/10 hissedip yine de yaptıysan, yarın 'sadece başla' demen yeterli.",
    identityMessage:
      "Kimlik, iyi günlerde değil zor günlerde verilen oylarla inşa edilir — bugün öyle bir oy verdin.",
  },
  // Orta mood (5-7): standart pekiştirme.
  mid: {
    category_label: "Başarı",
    title: "Başarını pekiştir",
    summary:
      "Bugün işe yarayan koşulları fark ederek aynı davranışı yarın da tekrarlama ihtimalini artırabilirsin.",
    strategyName: "Olumlu Pekiştirme",
    source: "Davranış Bilimi",
    steps: [
      "Bugün alışkanlığı tamamlamanı kolaylaştıran koşulu belirle.",
      "Yarın aynı zamanı veya ortamı yeniden oluşturmaya çalış.",
      "Tamamladığın davranışı küçük bir şekilde kutla.",
    ],
    example:
      "Sabah erken başladığın için başarılı olduysan yarın da aynı saatte başlamayı planla.",
    identityMessage:
      "Her tamamlanan tekrar, olmak istediğin kişi lehine verilen yeni bir oydur.",
  },
  // Yüksek mood (≥8): momentum — sistemi sabitle.
  high: {
    category_label: "Momentum",
    title: "Harika gündesin — sistemi kilitle",
    summary:
      "Bugün hem yaptın hem de kendini harika hissettin. Bu enerjiyi anı kutlamakla bırakma; işe yarayan düzeni kalıcı sisteme çevir.",
    strategyName: "Alışkanlık İstifleme",
    source: "James Clear - Atomic Habits",
    steps: [
      "Bugün seni başarıya taşıyan sıralamayı (ne zaman, nereden sonra) not et.",
      "Bu sıralamayı sabit bir tetikleyiciye bağla: 'X'ten hemen sonra Y'.",
      "Enerjin yüksekken yarının hazırlığını şimdi yap (kıyafet, kitap, ortam).",
    ],
    example:
      "Kahveden sonra okumak iyi geldiyse, 'kahve biter bitmez kitap' kuralını sabitle.",
    identityMessage:
      "İyi günlerin görevi, kötü günlerin sistemini kurmaktır — momentum tam bunun için var.",
  },
};

const buildDoneRecommendation = (habit, moodScore) => {
  const mood = Number(moodScore);
  const variant =
    Number.isFinite(mood) && mood <= 4
      ? DONE_VARIANTS.low
      : Number.isFinite(mood) && mood >= 8
        ? DONE_VARIANTS.high
        : DONE_VARIANTS.mid;

  return {
    ...variant,
    identityText: habit?.identity_text || "",
    habitTitle: habit?.title || "Alışkanlığın",
  };
};

/**
 * Check-in sonrası öneriyi getirir.
 * - status "done"  → istemci tarafı olumlu kart
 * - status "missed" → gerçek /api/coach/reflect (RAG + LLM) sonucunu karta çevirir
 */
export const getRecommendation = async ({
  status,
  failureReason,
  reasonDetail,
  habit,
  checkInId,
  moodScore,
}) => {
  if (status === "done") {
    return buildDoneRecommendation(habit, moodScore);
  }

  const label = REASON_LABELS[failureReason] || "Belirtilmemiş bir neden";
  const reasonText = reasonDetail?.trim()
    ? `${label}. ${reasonDetail.trim()}`
    : label;

  const coach = await reflectOnFailure({
    habit_id: habit.id,
    reason_text: reasonText,
    check_in_id: checkInId || undefined,
  });

  const strategies = coach.strategies || [];
  const top = strategies[0] || {};

  return {
    category_label: coach.category_label,
    // Koçun kişiselleştirilmiş mesajı kartın ana metni olur.
    title: top.title || "Sana özel öneri",
    summary: coach.message,
    strategyName: top.title || coach.category_label,
    source: top.source || "Davranış Bilimi",
    // Getirilen stratejiler "sonraki adımlar" olarak listelenir.
    steps: strategies.map((s) => `${s.title}: ${s.content}`),
    example: top.example_advice || "",
    identityMessage:
      coach.streak > 0
        ? `${coach.streak} günlük serin hâlâ ayakta; bir aksama onu silmez.`
        : "Bir aksama, olmak istediğin kişiyi tanımlamaz — yarın küçük bir adımla geri dön.",
    identityText: habit?.identity_text || "",
    habitTitle: habit?.title || "Alışkanlığın",
    provider: coach.provider,
  };
};
