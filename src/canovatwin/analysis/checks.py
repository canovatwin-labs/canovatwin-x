"""Field checks an engineer can run to confirm or rule out each candidate cause.

The checks are advice for people. They never command equipment, and the report keeps
them separate from evidence.
"""

from ..contracts import FaultCode, Hypothesis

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

MAX_CHECKS = 4


def next_checks(hypotheses: tuple[Hypothesis, ...]) -> tuple[str, ...]:
    """Checks in candidate order; the fan discrimination test leads when both fan faults remain."""
    codes = [hypothesis.fault_code for hypothesis in hypotheses]
    checks = []
    if FaultCode.FAN_LOSS in codes and FaultCode.FAN_MISMATCH in codes:
        checks.append(FAN_PAIR_TEST)
    checks.extend(CHECKS[code] for code in dict.fromkeys(codes))
    return tuple(checks[:MAX_CHECKS])
