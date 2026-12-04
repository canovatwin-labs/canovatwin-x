export const labels: Record<string, string> = {
  open: 'Açık',
  investigating: 'İnceleniyor',
  closed: 'Kapalı',
  completed: 'Tamamlandı',
  blocked: 'Engellendi',
  clear: 'Belirti yok',
  needs_review: 'İnceleme gerekli',
  insufficient_data: 'Veri yetersiz',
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
};
export const observationTitle = (code: string) => observationTitles[code] ?? 'Gözlem';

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
};
export const auditReason = (reason: string) => systemReasons[reason] ?? reason;
