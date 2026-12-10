export const labels: Record<string, string> = {
  open: 'Açık',
  investigating: 'İnceleniyor',
  closed: 'Kapalı',
  completed: 'Tamamlandı',
  blocked: 'Engellendi',
  clear: 'Belirti yok',
  needs_review: 'İnceleme gerekli',
  insufficient_data: 'Veri yetersiz',
  // Engine 0.11.0: insufficient for a diagnosis, but nothing on the measured channels.
  partial_clear: 'Belirti yok (kısmi kapsam)',
  failed: 'Başarısız',
  active: 'Uygulanmış',
  planned: 'Planlı',
  candidate: 'Aday neden',
  uncertain: 'Belirsiz aday',
  retained: 'Korundu',
  weak: 'Zayıf',
  inconclusive: 'Sonuçsuz',
  incident_created: 'Olay oluşturuldu',
  analysis_saved: 'Analiz kaydedildi',
  status_changed: 'Durum değişti',
  illustrative_only: 'Yalnızca örnek',
  reduction_in_model: 'Modelde azalma',
  no_material_reduction: 'Belirgin azalma yok',
  synthetic: 'Sentetik ölçüm',
  declared_external: 'Beyanlı dış ölçüm',
  historical_snapshot: 'Dondurulmuş geçmiş',
  document_snapshot: 'Dondurulmuş doküman',
  simulation: 'Simülasyon',
  FAULT_F01: 'Fan performans kaybı',
  FAULT_F02: 'Sensör sapması',
  FAULT_F03: 'Eksik sensör verisi',
  FAULT_F04: 'IT yükü artışı',
  FAULT_F05: 'Soğutma kaybı',
  FAULT_F06: 'Hava akışı kısıtlaması',
  FAULT_F07: 'Fan komutu / geri bildirim uyumsuzluğu',
  FAULT_F08: 'Haberleşme kaybı',
  FAULT_F09: 'Kontrol salınımı',
  FAULT_F10: 'Birleşik arıza',
};
export const label = (value: string | null | undefined) => (value ? (labels[value] ?? value) : '—');

/** Turkish display names; the API keeps the proposal's canonical English role names. */
export const agentNames: Record<string, string> = {
  A02: 'Sensör doğrulayıcı',
  A03: 'Sinyal analizcisi',
  A06: 'Eksik veri analizcisi',
  B02: 'Anormallik araştırmacısı',
  B03: 'Kök neden analizcisi',
  B05: 'Geçmiş vaka eşleştirici',
  B06: 'Hipotez eleştirmeni',
  D02: 'Simülasyon tasarımcısı',
  D06: 'Simülasyon doğrulayıcı',
  F02: 'Teknik doküman arayıcı',
  F03: 'Kanıt doğrulayıcı',
  F04: 'Rapor yazarı',
};
export const agentName = (id: string, fallback?: string) => agentNames[id] ?? fallback ?? id;

export const observationTitles: Record<string, string> = {
  TEMPERATURE_RISE: 'Sıcaklık artışı',
  HIGH_TEMPERATURE: 'Yüksek sıcaklık',
  SENSOR_DISAGREEMENT: 'Sensörler arasında fark',
  FAN_TRACKING: 'Fan komutu izlenmiyor',
  LOW_AIRFLOW: 'Düşük hava debisi',
  LOW_COOLING: 'Düşük soğutma verimi',
  LOAD_INCREASE: 'IT yükü arttı',
  CONTROL_OSCILLATION: 'Kontrol salınımı',
  FAULT_SIGNATURE: 'Arıza imzası',
  HUMIDITY_HIGH: 'Yüksek nem',
  HUMIDITY_LOW: 'Düşük nem',
  MISSING_SENSOR_VALUES: 'Eksik sensör değerleri',
  STALE_STREAM: 'Veri akışı durdu',
  STREAM_GAPS: 'Veri akışında boşluk',
  QUALITY_MISSING_VALUES: 'Eksik ölçüm',
  QUALITY_UNMEASURED_CHANNELS: 'Ölçülmeyen kanallar',
  QUALITY_OUT_OF_RANGE_VALUES: 'Aralık dışı ölçüm',
  QUALITY_AIR_TEMPERATURE_ORDER_VIOLATIONS: 'Hava sıcaklığı sırası tutarsız',
  QUALITY_DUPLICATE_SAMPLE_IDS: 'Tekrarlanan ölçüm',
  QUALITY_NON_INCREASING_TIMESTAMPS: 'Zaman sırası bozuk',
  QUALITY_MAX_GAP_S: 'Ölçüm boşluğu',
  QUALITY_WINDOW_SPAN_S: 'Pencere çok uzun',
  QUALITY_LATEST_AGE_S: 'Son ölçüm eski',
  QUALITY_INLET_UNCHANGED_S: 'Giriş sensörü değişmiyor',
  QUALITY_REFERENCE_INLET_UNCHANGED_S: 'Referans sensör değişmiyor',
  QUALITY_INLET_CONSTANT_S: 'Giriş sıcaklığı hiç değişmiyor',
  COOLING_CAPACITY_LIMIT: 'Soğutma kapasitesi sınırda',
  MEASURED_TEMPERATURE_RISE: 'Ölçülen kanallarda sıcaklık artışı',
  MEASURED_HIGH_TEMPERATURE: 'Ölçülen kanallarda yüksek sıcaklık',
  MEASURED_LOW_TEMPERATURE: 'Ölçülen kanallarda düşük sıcaklık',
  MEASURED_LOW_AIR_DELTA: 'Dönüş ile besleme arasında fark yok',
  MEASURED_LOAD_INCREASE: 'Ölçülen BT yükü arttı',
  PARTIAL_CLEAR: 'Ölçülen kanallarda belirti yok',
  CALM_WINDOW_TOO_SHORT: 'Pencere çok kısa',
  CALM_WINDOW_TOO_LONG: 'Pencere çok uzun',
};
export const observationTitle = (code: string) => observationTitles[code] ?? 'Gözlem';

/**
 * The same findings as clauses of one Turkish sentence for the plain summary.
 * Anomalies read in the past tense, data-quality findings in the present.
 */
export const observationClauses: Record<string, string> = {
  TEMPERATURE_RISE: 'sıcaklık pencere boyunca yükseldi',
  HIGH_TEMPERATURE: 'giriş sıcaklığı eşiğin üzerine çıktı',
  SENSOR_DISAGREEMENT: 'aynı bölgedeki sıcaklık sensörleri birbirinden ayrıştı',
  FAN_TRACKING: 'fan geri bildirimi komutu izlemedi',
  LOW_AIRFLOW: 'hava debisi fan hızına göre düşük kaldı',
  LOW_COOLING: 'soğutma gücü hava debisine göre düşük kaldı',
  LOAD_INCREASE: 'IT yükü pencere başına göre arttı',
  CONTROL_OSCILLATION: 'fan komutu tekrar tekrar yön değiştirdi',
  FAULT_SIGNATURE: 'ölçüm örüntüsü normal çalışmadan ayrıştı',
  HUMIDITY_HIGH: 'nem hedef aralığın üzerine çıktı',
  HUMIDITY_LOW: 'nem hedef aralığın altına indi',
  // Both missing-data findings say the same thing; one clause, so it reads once.
  MISSING_SENSOR_VALUES: 'bazı sensör ölçümleri eksik',
  STALE_STREAM: 'veri akışı durmuş görünüyor',
  STREAM_GAPS: 'veri akışında boşluklar var',
  QUALITY_MISSING_VALUES: 'bazı sensör ölçümleri eksik',
  QUALITY_UNMEASURED_CHANNELS: 'kaynak bazı kanalları hiç ölçmüyor',
  QUALITY_OUT_OF_RANGE_VALUES: 'bazı ölçümler fiziksel aralığın dışında',
  QUALITY_AIR_TEMPERATURE_ORDER_VIOLATIONS: 'dönüş havası üfleme havasından soğuk görünüyor',
  QUALITY_DUPLICATE_SAMPLE_IDS: 'aynı ölçüm kimliği tekrarlanıyor',
  QUALITY_NON_INCREASING_TIMESTAMPS: 'zaman sırası bozuk',
  QUALITY_MAX_GAP_S: 'ölçümler arasında boşluk var',
  QUALITY_WINDOW_SPAN_S: 'inceleme penceresi çok uzun',
  QUALITY_LATEST_AGE_S: 'son ölçüm güncel değil',
  QUALITY_INLET_UNCHANGED_S: 'giriş sıcaklık sensörü uzun süre aynı değeri gösteriyor',
  QUALITY_REFERENCE_INLET_UNCHANGED_S: 'referans sıcaklık sensörü uzun süre aynı değeri gösteriyor',
  QUALITY_INLET_CONSTANT_S: 'giriş sıcaklığı pencere boyunca tek bir değer gösteriyor',
  COOLING_CAPACITY_LIMIT: 'BT yükü soğutma kapasitesinin sınırına yaklaştı',
  MEASURED_TEMPERATURE_RISE: 'giriş sıcaklığı yükseldi',
  MEASURED_HIGH_TEMPERATURE: 'giriş sıcaklığı eşiğin üzerine çıktı',
  MEASURED_LOW_TEMPERATURE: 'giriş sıcaklığı olağan alt sınırın altına indi',
  MEASURED_LOW_AIR_DELTA: 'dönüş ile besleme havası arasında neredeyse fark yok',
  MEASURED_LOAD_INCREASE: 'BT yükü arttı',
  PARTIAL_CLEAR: 'ölçülen kanallarda belirti yok',
  // Engine 0.12.0: nothing was found, but the window is too short to call that calm.
  CALM_WINDOW_TOO_SHORT: 'pencere "belirti yok" demek için çok kısa',
  // Engine 0.13.0: or too long (over 12 hours) for the rules' first and last third.
  CALM_WINDOW_TOO_LONG: 'pencere "belirti yok" demek için çok uzun',
};

/**
 * What kind of equipment a catalog entry is (application 0.25.1): a synthetic twin unit,
 * the site asset that holds uploaded files, or an identifier seen only in past records.
 */
export function assetKind(
  definition?: { source?: string } | null,
): 'synthetic' | 'site' | 'observed' {
  if (!definition) return 'observed';
  return definition.source === 'site' ? 'site' : 'synthetic';
}

/**
 * The report's state for badges and colours: a partial source with nothing on its measured
 * channels (engine 0.11.0, PARTIAL_CLEAR) is a calm result of its own, not "Veri yetersiz".
 */
export function reportState(
  status: string | null | undefined,
  codes: readonly string[] = [],
): string | null | undefined {
  return status === 'insufficient_data' && codes.includes('PARTIAL_CLEAR')
    ? 'partial_clear'
    : status;
}

/**
 * What a list row or the summary card names as the likely cause: the leading candidate,
 * otherwise what the report status means. Never only an identifier. ``codes`` are the
 * report's observation codes: they tell a partial source (engine 0.10.0+) apart, in the
 * same words the report uses.
 */
export function likelyCause(
  status: string | null | undefined,
  faultCode?: string | null,
  capacityLimit = false,
  codes: readonly string[] = [],
) {
  if (faultCode) return label(faultCode);
  if (status === 'insufficient_data')
    return codes.includes('PARTIAL_CLEAR') ? 'Belirti yok (kısmi kapsam)' : 'Veri yetersiz';
  if (status === 'blocked') return 'Analiz tamamlanmadı';
  if (capacityLimit) return 'Soğutma kapasitesi sınırda';
  if (status === 'needs_review' && codes.includes('MEASURED_LOAD_INCREASE'))
    return 'Yük artışıyla uyumlu';
  if (status === 'needs_review' && codes.some((code) => code.startsWith('MEASURED_')))
    return 'Neden belirlenemedi (kısmi kapsam)';
  if (status === 'needs_review') return 'Destekli aday yok';
  if (status === 'clear') return 'Arıza bulunmadı';
  return '—';
}

/** "a", "a ve b", "a, b ve c". */
export function joinClauses(items: string[]) {
  if (items.length < 2) return items.join('');
  return `${items.slice(0, -1).join(', ')} ve ${items.at(-1)}`;
}

/** First letter upper-cased with Turkish rules (i → İ). */
export function capitalize(text: string) {
  return text ? text[0]!.toLocaleUpperCase('tr-TR') + text.slice(1) : text;
}

export const whatIfNames: Record<string, string> = {
  restore_load: 'Yük eski düzeyine inerse',
  restore_cooling: 'Soğutma kapasitesi geri gelirse',
  restore_fan_tracking: 'Fan komutu yeniden izlenirse',
  restore_airflow: 'Hava yolu açılırsa',
};
export const whatIfName = (id: string) => whatIfNames[id] ?? id;
export const date = (value: string) =>
  new Intl.DateTimeFormat('tr-TR', { dateStyle: 'short', timeStyle: 'medium' }).format(
    new Date(value),
  );
/** "4.12.2026 21:18:34 — 21:24:23": the end date is left out when it is the same day. */
export function timeRange(start: string, end: string) {
  const day = new Intl.DateTimeFormat('tr-TR', { dateStyle: 'short' });
  const time = new Intl.DateTimeFormat('tr-TR', { timeStyle: 'medium' });
  const sameDay = day.format(new Date(start)) === day.format(new Date(end));
  return `${date(start)} — ${sameDay ? time.format(new Date(end)) : date(end)}`;
}
export const number = (value: number | null | undefined, digits = 2) =>
  value == null ? '—' : value.toLocaleString('tr-TR', { maximumFractionDigits: digits });
export const scenarios = [
  ['normal', 'Normal çalışma'],
  ['fan_loss', 'Fan performans kaybı'],
  ['sensor_bias', 'Sensör sapması'],
  ['sensor_missing', 'Eksik sensör verisi'],
  ['load_surge', 'IT yükü artışı'],
  ['cooling_loss', 'Soğutma kaybı'],
  ['airflow_restriction', 'Hava akışı kısıtlaması'],
  ['fan_mismatch', 'Fan uyumsuzluğu'],
  ['communication_loss', 'Haberleşme kaybı'],
  ['control_oscillation', 'Kontrol salınımı'],
  ['combined', 'Birleşik arıza'],
] as const;
export const groups: Record<string, string> = {
  A: 'Sensör ve veri',
  B: 'Arıza ve kök neden',
  C: 'Bakım ve güvenilirlik',
  D: 'Dijital ikiz',
  E: 'PLC ve doğrulama',
  F: 'Bilgi ve raporlama',
};

/** Fixed audit reasons the service writes; operator-written reasons are shown as typed. */
export const systemReasons: Record<string, string> = {
  'Analysis window recorded': 'Analiz penceresi kaydedildi',
  'Analysis result saved': 'Analiz sonucu kaydedildi',
  'Historical replay saved': 'Yeniden analiz sonucu kaydedildi',
  'Analysis window recorded; closed automatically because nothing needs review':
    'Analiz penceresi kaydedildi; incelenecek bulgu olmadığı için olay otomatik kapatıldı',
  'A later analysis needs review; reopened automatically':
    'Sonraki bir analiz inceleme gerektiriyor; olay otomatik yeniden açıldı',
};
export const auditReason = (reason: string) => systemReasons[reason] ?? reason;

/** Technician verdict chosen when an incident is closed. Review metadata only. */
export const outcomes = [
  ['confirmed', 'Doğru teşhis'],
  ['false_alarm', 'Yanlış alarm'],
  ['other_cause', 'Başka neden'],
  ['unknown', 'Bilinmiyor'],
] as const;
export type Outcome = (typeof outcomes)[number][0];
export const outcomeLabel = (value: string) => outcomes.find(([id]) => id === value)?.[1] ?? value;
