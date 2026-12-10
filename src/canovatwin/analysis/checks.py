"""Field checks an engineer can run to confirm or rule out each candidate cause.

The checks are advice for people. They never command equipment, and the report keeps
them separate from evidence.
"""

from ..contracts import FaultCode, Hypothesis, Observation

FAN_PAIR_TEST = (
    "Fan arızalarını ayırmak için fan komutunu kısa süre değiştirin (örneğin %60 → %80): geri "
    "bildirim komutla orantılı değişiyorsa fan kapasite kaybı, sabit kalıyorsa sürücü/geri "
    "bildirim uyumsuzluğu daha olasıdır."
)

CHECKS: dict[FaultCode, str] = {
    FaultCode.FAN_LOSS: (
        "Fan hızını bağımsız ölçün (takometre) ve kayış, rulman, kanat kirliliğini kontrol edin; hız "
        "komuta göre orantılı düşükse kapasite kaybı doğrulanır."
    ),
    FaultCode.SENSOR_BIAS: (
        "Giriş sıcaklık sensörünü kalibre edilmiş bir referans termometreyle karşılaştırın; sabit sapma "
        "varsa kalibrasyon veya sensör değişimi planlayın."
    ),
    FaultCode.SENSOR_MISSING: (
        "Eksik kanalın sensör bağlantısını, besleme gerilimini ve veri toplayıcı eşlemesini kontrol edin."
    ),
    FaultCode.LOAD_SURGE: (
        "Yük artışının planlı bir işten veya yeni donanımdan gelip gelmediğini doğrulayın; soğutma "
        "kapasitesindeki payı gözden geçirin."
    ),
    FaultCode.COOLING_LOSS: (
        "Soğutma tarafını kontrol edin: kompresör veya chiller durumu, valf konumu, besleme suyu "
        "sıcaklığı ve debisi."
    ),
    FaultCode.AIRFLOW_RESTRICTION: (
        "Filtre basınç farkını, damper konumlarını ve hava yolunda tıkanıklık olup olmadığını kontrol edin."
    ),
    FaultCode.FAN_MISMATCH: (
        "Fan sürücüsünün komut girişini ve hız geri bildirim kablajını kontrol edin; komut değiştiği hâlde "
        "geri bildirim sabit kalıyorsa sürücü/geri bildirim uyumsuzluğu doğrulanır."
    ),
    FaultCode.COMMUNICATION_LOSS: (
        "Veri toplayıcı ile kontrolör arasındaki ağ bağlantısını, ağ geçidini ve saat eşitlemesini kontrol edin."
    ),
    FaultCode.CONTROL_OSCILLATION: (
        "Fan kontrol döngüsünün PID ayarlarını ve sensör gecikmesini inceleyin; salınım sürüyorsa kazancın "
        "düşürülmesini değerlendirin."
    ),
    FaultCode.COMBINED: "Hem fan/hava tarafını hem soğutma tarafını ayrı ayrı kontrol edin.",
}

UNCHANGED_SENSOR_CHECK = (
    "Değişmeyen sıcaklık sensörünü yerinde kontrol edin: referans termometreyle karşılaştırın ve "
    "veri toplayıcının sensörden yeni değer alıp almadığına, son değeri tekrar edip etmediğine bakın."
)
CAPACITY_CHECK = (
    "BT yükünü soğutma ünitesinin anma kapasitesiyle karşılaştırın ve fan komutunun üst sınıra "
    "yaklaşıp yaklaşmadığına bakın; yük kalıcı olarak yüksekse yükü dağıtmayı veya ek soğutma "
    "kapasitesini değerlendirin."
)
CONFIRM_TEMPERATURE_CHECK = (
    "Sıcaklığı yerinde doğrulayın: kabin önünde bağımsız bir termometreyle ölçün ve BT yükünde "
    "planlı bir artış olup olmadığını sorun."
)
UNMEASURED_SIDE_CHECK = (
    "Ölçülmeyen tarafı yerinde kontrol edin: fan dönüyor mu ve hızı komuta uyuyor mu; soğutma "
    "ünitesi (kompresör, valf, soğutma suyu sıcaklığı) çalışıyor mu; filtre ve damperler açık mı."
)
UNMEASURED_CHANNELS_CHECK = (
    "Teşhis için eksik kanalları (fan komutu ve geri bildirimi, hava debisi, soğutma gücü) veri "
    "toplayıcıdan dışa aktarıp yeniden yükleyin; yoksa ölçüm eklemeyi değerlendirin."
)
# Engine 0.12.0.
LOW_TEMPERATURE_CHECK = (
    "Giriş sensörünün birimini (°C, °F, K) ve kanal eşlemesini kontrol edin; kabin önünde bağımsız "
    "bir termometreyle ölçün."
)
AIR_DELTA_CHECK = (
    "Soğutma ünitesinin çalıştığını (kompresör, valf, soğutma suyu sıcaklığı) ve dönüş ile besleme "
    "sensörlerinin doğru yerde olup doğru kanala eşlendiğini kontrol edin."
)
LONGER_WINDOW_CHECK = (
    "Daha uzun bir ölçüm penceresi yükleyin (gözlemde yazan en kısa süre ve örnek sayısı kadar) ve "
    "analizi yeniden çalıştırın."
)
SHORTER_WINDOW_CHECK = (
    "En fazla 12 saatlik bir dönemi ya da daha sık örneklenmiş veriyi yükleyin ve analizi yeniden çalıştırın."
)
# Observations that call for a check of their own, after the candidates' checks.
OBSERVATION_CHECKS = {
    "CALM_WINDOW_TOO_SHORT": LONGER_WINDOW_CHECK,
    "CALM_WINDOW_TOO_LONG": SHORTER_WINDOW_CHECK,
    "QUALITY_INLET_UNCHANGED_S": UNCHANGED_SENSOR_CHECK,
    "QUALITY_INLET_CONSTANT_S": UNCHANGED_SENSOR_CHECK,
    "QUALITY_REFERENCE_INLET_UNCHANGED_S": UNCHANGED_SENSOR_CHECK,
    "MEASURED_LOW_TEMPERATURE": LOW_TEMPERATURE_CHECK,
    "MEASURED_LOW_AIR_DELTA": AIR_DELTA_CHECK,
    "COOLING_CAPACITY_LIMIT": CAPACITY_CHECK,
    "MEASURED_TEMPERATURE_RISE": CONFIRM_TEMPERATURE_CHECK,
    "MEASURED_HIGH_TEMPERATURE": CONFIRM_TEMPERATURE_CHECK,
}

MAX_CHECKS = 4


def next_checks(
    hypotheses: tuple[Hypothesis, ...],
    observations: tuple[Observation, ...] = (),
    *,
    partial_source: bool = False,
) -> tuple[str, ...]:
    """Checks in candidate order; the fan discrimination test leads when both fan faults remain.

    ``partial_source`` (engine 0.10.0) adds checks for a source that does not measure every
    channel: the unmeasured side when its measured channels show an anomaly, and how to
    complete the data. Older engines' records replay without them.
    """
    codes = [hypothesis.fault_code for hypothesis in hypotheses]
    checks = []
    if FaultCode.FAN_LOSS in codes and FaultCode.FAN_MISMATCH in codes:
        checks.append(FAN_PAIR_TEST)
    checks.extend(CHECKS[code] for code in dict.fromkeys(codes))
    checks.extend(OBSERVATION_CHECKS[o.code] for o in observations if o.code in OBSERVATION_CHECKS)
    codes = {o.code for o in observations}
    if partial_source and "QUALITY_UNMEASURED_CHANNELS" in codes:
        if any(code.startswith("MEASURED_") for code in codes):
            checks.append(UNMEASURED_SIDE_CHECK)
        checks.append(UNMEASURED_CHANNELS_CHECK)
    return tuple(dict.fromkeys(checks))[:MAX_CHECKS]
