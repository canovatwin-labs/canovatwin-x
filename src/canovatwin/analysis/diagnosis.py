"""Fault candidates: learned signatures when in distribution, interpretable rules otherwise.

Hypotheses remain candidates for engineering review, never confirmed faults.
"""

from ..contracts import AnomalyResult, DiagnosisResult, FaultCode, Hypothesis, Observation
from ..learning.model import SIGNATURE_FAULTS, decide, load_model
from ..state import AnalysisContext
from .signature import signature_from

_SIGNATURE_TEXT = {
    "fan_loss": "Öğrenilmiş imza fan kapasite kaybıyla uyumlu",
    "sensor_bias": "Öğrenilmiş imza giriş sıcaklık sensörü sapmasıyla uyumlu",
    "load_surge": "Öğrenilmiş imza IT ısı yükü artışıyla uyumlu",
    "cooling_loss": "Öğrenilmiş imza soğutma kapasitesi kaybıyla uyumlu",
    "airflow_restriction": "Öğrenilmiş imza hava yolu kısıtlanmasıyla uyumlu",
    "fan_mismatch": "Öğrenilmiş imza fan komut/geri bildirim uyumsuzluğuyla uyumlu",
    "control_oscillation": "Öğrenilmiş imza kontrol salınımıyla uyumlu",
    "combined": "Öğrenilmiş imza fan ve soğutma kaybının birlikte görüldüğü duruma uyumlu",
}
# Rule observations that corroborate a learned signature, cited as additional support.
_CORROBORATION = {
    FaultCode.FAN_LOSS: ("FAN_TRACKING", "LOW_AIRFLOW"),
    FaultCode.FAN_MISMATCH: ("FAN_TRACKING",),
    FaultCode.SENSOR_BIAS: ("SENSOR_DISAGREEMENT",),
    FaultCode.LOAD_SURGE: ("LOAD_INCREASE",),
    FaultCode.COOLING_LOSS: ("LOW_COOLING",),
    FaultCode.AIRFLOW_RESTRICTION: ("LOW_AIRFLOW",),
    FaultCode.CONTROL_OSCILLATION: ("CONTROL_OSCILLATION",),
}


def _percent(probability: float) -> str:
    """Turkish percent text that never reads as certainty: 0.42 -> '%42,0', 0.9996 -> '> %99'."""
    if probability >= 0.995:
        return "> %99"
    return "%" + f"{probability * 100:.1f}".replace(".", ",")


def investigate(ctx: AnalysisContext) -> AnomalyResult:
    if ctx.signals is None:
        raise ValueError("Anomaly investigation requires signal statistics")
    signals = {e.metric: e for e in ctx.signals.evidence}
    p = ctx.policy
    checks = (
        (
            "HIGH_TEMPERATURE",
            "inlet_max_c",
            lambda v: v >= p.high_inlet_c,
            "Giriş sıcaklığı örnek eşiğin üzerinde.",
        ),
        (
            "TEMPERATURE_RISE",
            "inlet_rise_c",
            lambda v: v >= p.temperature_rise_c,
            "Pencere boyunca sıcaklık yükseliyor.",
        ),
        (
            "FAN_TRACKING",
            "fan_error_pct",
            lambda v: v >= p.fan_error_pct,
            "Fan komutu ile geri bildirimi ayrışıyor.",
        ),
        (
            "LOW_AIRFLOW",
            "airflow_efficiency",
            lambda v: v < p.min_airflow_efficiency,
            "Fan geri bildirimine göre hava debisi düşük.",
        ),
        (
            "LOW_COOLING",
            "cooling_efficiency",
            lambda v: v < p.min_cooling_efficiency,
            "Hava debisine göre soğutma kapasitesi düşük.",
        ),
        (
            "LOAD_INCREASE",
            "load_increase_kw",
            lambda v: v >= p.load_increase_kw,
            "IT ısı yükü başlangıca göre yükseldi.",
        ),
        (
            "SENSOR_DISAGREEMENT",
            "sensor_disagreement_c",
            lambda v: v >= p.sensor_disagreement_c,
            "Aynı bölgenin sıcaklık sensörleri ayrışıyor.",
        ),
        ("HUMIDITY_LOW", "humidity_min_pct", lambda v: v < 30, "Nem örnek hedef aralığının altında."),
        ("HUMIDITY_HIGH", "humidity_max_pct", lambda v: v > 60, "Nem örnek hedef aralığının üzerinde."),
    )
    observations = [
        Observation(code=code, message=message, evidence_ids=(signals[key].evidence_id,))
        for code, key, predicate, message in checks
        if predicate(signals[key].value)
    ]
    if (
        signals["fan_variation_pct"].value >= p.fan_variation_pct
        and signals["fan_direction_reversals"].value >= 3
    ):
        observations.append(
            Observation(
                code="CONTROL_OSCILLATION",
                message="Fan komutunda tekrarlayan yön değişimleri var.",
                evidence_ids=(
                    signals["fan_variation_pct"].evidence_id,
                    signals["fan_direction_reversals"].evidence_id,
                ),
            )
        )
    signature = signature_from(ctx.signals)
    if signature is not None:
        score, evidence = signature
        alarm, _ = decide(score, load_model().decision)
        if score.in_distribution and alarm:
            observations.append(
                Observation(
                    code="FAULT_SIGNATURE",
                    message="Öğrenilmiş arıza imzası normal çalışmadan ayrışıyor.",
                    evidence_ids=(evidence["normal"].evidence_id,),
                )
            )
    detected = bool(observations)
    capacity = signals.get("cooling_capacity_use")
    # Context for an anomaly already found, not an alarm of its own: a normal unit near
    # its capacity warms up, and the report should say so instead of naming no cause.
    if detected and capacity is not None and capacity.value >= p.capacity_use_ratio:
        observations.append(
            Observation(
                code="COOLING_CAPACITY_LIMIT",
                message=(
                    "Soğutma kapasitesi sınırda: son bölümde BT yükünün anma soğutma kapasitesine "
                    f"oranı %{capacity.value * 100:.0f}. Isınma, yükün kapasiteye yaklaşmasından "
                    "kaynaklanabilir."
                ),
                evidence_ids=(capacity.evidence_id,),
            )
        )
    return AnomalyResult(detected=detected, observations=tuple(observations))


def _data_availability(ctx: AnalysisContext) -> DiagnosisResult:
    """Unusable windows still name the data faults their quality findings point to."""
    issues = {issue.code: issue for issue in ctx.quality.issues}
    stale = {e.metric: e for e in ctx.quality.evidence}["latest_age_s"].value > ctx.policy.max_age_s
    hypotheses = []
    if "QUALITY_MISSING_VALUES" in issues:
        hypotheses.append(
            Hypothesis(
                fault_code=FaultCode.SENSOR_MISSING,
                explanation="Penceredeki eksik ölçümler sensör veya kanal kaybına işaret ediyor.",
                supporting_evidence=issues["QUALITY_MISSING_VALUES"].evidence_ids,
            )
        )
    if "QUALITY_LATEST_AGE_S" in issues and stale:
        hypotheses.append(
            Hypothesis(
                fault_code=FaultCode.COMMUNICATION_LOSS,
                explanation="Son ölçüm güncellik sınırını aştı; telemetri akışı kesilmiş olabilir.",
                supporting_evidence=issues["QUALITY_LATEST_AGE_S"].evidence_ids,
            )
        )
    elif "QUALITY_MAX_GAP_S" in issues:
        hypotheses.append(
            Hypothesis(
                fault_code=FaultCode.COMMUNICATION_LOSS,
                explanation="Ölçümler arasında boşluk var; aralıklı haberleşme kaybı olabilir.",
                supporting_evidence=issues["QUALITY_MAX_GAP_S"].evidence_ids,
                assessment="uncertain",
            )
        )
    return DiagnosisResult(hypotheses=tuple(hypotheses))


def _learned(ctx: AnalysisContext) -> DiagnosisResult | None:
    signature = signature_from(ctx.signals)
    if signature is None:
        return None
    score, evidence = signature
    if not score.in_distribution:
        return None
    alarm, ranked = decide(score, load_model().decision)
    if not alarm:
        return DiagnosisResult(hypotheses=())
    findings = {o.code: o for o in ctx.anomaly.observations}
    hypotheses, seen = [], set()
    for item in ranked:
        for code in SIGNATURE_FAULTS[item.signature]:
            if code in seen:
                continue
            seen.add(code)
            corroboration = tuple(
                ref
                for name in _CORROBORATION.get(code, ())
                if name in findings
                for ref in findings[name].evidence_ids
            )
            hypotheses.append(
                Hypothesis(
                    fault_code=code,
                    explanation=(
                        f"{_SIGNATURE_TEXT[item.signature]} (model olasılığı {_percent(item.probability)}; "
                        "simülasyon verisiyle eğitilmiş model)."
                    ),
                    supporting_evidence=tuple(
                        dict.fromkeys((evidence[item.signature].evidence_id, *corroboration))
                    ),
                    assessment=item.assessment,
                )
            )
    return DiagnosisResult(hypotheses=tuple(hypotheses))


def diagnose(ctx: AnalysisContext) -> DiagnosisResult:
    if ctx.quality is not None and not ctx.quality.usable:
        return _data_availability(ctx)
    if ctx.anomaly is None or ctx.signals is None:
        raise ValueError("Diagnosis requires an investigated anomaly")
    learned = _learned(ctx)
    if learned is not None:
        return learned
    return _rules(ctx)


def _rules(ctx: AnalysisContext) -> DiagnosisResult:
    """Fallback for windows the classifier cannot score or that fall outside its training range."""
    findings = {o.code: o for o in ctx.anomaly.observations}
    signals = {e.metric: e for e in ctx.signals.evidence}
    hypotheses = []

    def add(
        code: FaultCode,
        observation: str,
        explanation: str,
        *,
        uncertain: bool = False,
        contradictions: tuple[str, ...] = (),
    ):
        if observation in findings:
            hypotheses.append(
                Hypothesis(
                    fault_code=code,
                    explanation=explanation,
                    supporting_evidence=findings[observation].evidence_ids,
                    contradicting_evidence=contradictions,
                    assessment="uncertain" if uncertain else "candidate",
                )
            )

    add(
        FaultCode.SENSOR_BIAS,
        "SENSOR_DISAGREEMENT",
        "Sensörler ayrışıyor; hangi sensörün hatalı olduğu bağımsız ölçümle doğrulanmalı.",
        uncertain=True,
    )
    add(
        FaultCode.LOAD_SURGE,
        "LOAD_INCREASE",
        "Başlangıç penceresine göre artan IT yükü ısınmayı açıklayabilir.",
    )
    add(
        FaultCode.COOLING_LOSS,
        "LOW_COOLING",
        "Mevcut hava debisine göre düşük soğutma kapasitesi incelenmeli.",
    )
    add(
        FaultCode.FAN_MISMATCH,
        "FAN_TRACKING",
        "Komut/geri bildirim uyumsuzluğu var; sürücü ve geri bildirim ölçümü incelenmeli.",
        uncertain=True,
    )
    add(
        FaultCode.FAN_LOSS,
        "FAN_TRACKING",
        "Fan performans kaybı olası; aynı belirti geri bildirim hatasından da kaynaklanabilir.",
        uncertain=True,
    )
    add(
        FaultCode.AIRFLOW_RESTRICTION,
        "LOW_AIRFLOW",
        "Hava yolu kısıtlanması olası; fanın aerodinamik performansı da aynı belirtiyi üretebilir.",
        uncertain=True,
    )
    add(
        FaultCode.CONTROL_OSCILLATION,
        "CONTROL_OSCILLATION",
        "Tekrarlayan komut salınımı var; parametre hatası ek kontrol testi gerektirir.",
        uncertain=True,
    )
    # Keep available counter-evidence, rather than claiming every warming event is a load change.
    if "TEMPERATURE_RISE" in findings and "LOAD_INCREASE" not in findings:
        hypotheses.append(
            Hypothesis(
                fault_code=FaultCode.LOAD_SURGE,
                explanation="Isınma yük artışıyla açıklanabilir; ölçülen yük artışının küçük olması bu adayı zayıflatıyor.",
                supporting_evidence=findings["TEMPERATURE_RISE"].evidence_ids,
                contradicting_evidence=(signals["load_increase_kw"].evidence_id,),
                assessment="uncertain",
            )
        )
    return DiagnosisResult(hypotheses=tuple(hypotheses))
