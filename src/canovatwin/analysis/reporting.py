"""Reports are composed only after the evidence gate succeeds."""

from ..contracts import ResearchSummary, TechnicalReport
from ..learning.model import load_model
from ..state import AnalysisContext
from .checks import next_checks
from .signature import signature_from

SHORT_WINDOW_SUMMARY = (
    'Kurallar bir anormallik bulmadı, ama pencere "belirti yok" demek için çok kısa; daha uzun bir '
    "pencere incelenmeli."
)
LONG_WINDOW_SUMMARY = (
    'Kurallar bir anormallik bulmadı, ama pencere "belirti yok" demek için çok uzun; daha kısa bir '
    "dönem ya da daha sık örneklenmiş veri incelenmeli."
)


def calm_limit_summary(limits) -> str:
    """Engines 0.12.0 and 0.13.0: why nothing found is not reported as calm."""
    return LONG_WINDOW_SUMMARY if limits[0].code == "CALM_WINDOW_TOO_LONG" else SHORT_WINDOW_SUMMARY


def compose_report(ctx: AnalysisContext) -> TechnicalReport:
    if ctx.quality is None or ctx.verification is None or not ctx.verification.passed:
        raise ValueError("A verified analysis is required before reporting")
    if ctx.verification.checked_evidence_ids != tuple(e.evidence_id for e in ctx.evidence):
        raise ValueError("Evidence changed after verification")
    hypotheses = ctx.diagnosis.hypotheses if ctx.diagnosis else ()
    if ctx.critique:
        weak = {review.fault_code for review in ctx.critique.reviews if review.verdict == "weak"}
        hypotheses = tuple(hypothesis for hypothesis in hypotheses if hypothesis.fault_code not in weak)
    if not ctx.quality.usable and ctx.quality.measured_anomalies:
        status = "needs_review"
        summary = (
            "Ölçülen kanallarda anormallik var; kaynak teşhis için gereken kanalları ölçmediğinden "
            "neden belirlenemedi."
        )
        observations = (
            ctx.quality.measured_anomalies
            + ctx.quality.issues
            + (ctx.missing_data.observations if ctx.missing_data else ())
        )
    elif not ctx.quality.usable and ctx.quality.measured_clear:
        # Engine 0.11.0: still not a diagnosis, so the status stays; the report says the
        # measured channels were checked and showed nothing.
        status = "insufficient_data"
        summary = (
            "Ölçülen kanallarda belirti yok (kısmi kapsam); kaynak teşhis için gereken kanalları "
            "ölçmediğinden tam teşhis yapılamadı."
        )
        observations = (
            ctx.quality.measured_clear
            + ctx.quality.issues
            + (ctx.missing_data.observations if ctx.missing_data else ())
        )
    elif not ctx.quality.usable and ctx.quality.calm_limits:
        # Engine 0.12.0: the measured channels showed nothing, but the window is too short
        # (engine 0.13.0: or too long) to call that calm.
        status = "insufficient_data"
        summary = calm_limit_summary(ctx.quality.calm_limits)
        observations = (
            ctx.quality.calm_limits
            + ctx.quality.issues
            + (ctx.missing_data.observations if ctx.missing_data else ())
        )
    elif not ctx.quality.usable:
        status = "insufficient_data"
        summary = "Veri kalitesi fiziksel arıza teşhisine yeterli değil; belirtilen ölçümler incelenmeli."
        observations = ctx.quality.issues + (ctx.missing_data.observations if ctx.missing_data else ())
    elif ctx.anomaly is not None and ctx.anomaly.detected:
        status = "needs_review"
        summary = "Anormallik bulundu; aday nedenler ve karşı kanıtlar mühendis incelemesi gerektiriyor."
        observations = ctx.anomaly.observations
    elif ctx.quality.calm_limits:
        status = "insufficient_data"
        summary = calm_limit_summary(ctx.quality.calm_limits)
        observations = ctx.quality.calm_limits
    else:
        status = "clear"
        summary = "Bu zaman penceresinde uygulanan örnek kurallar bir anormallik bulmadı."
        observations = ()
    external = ctx.request.window.source == "declared_external"
    limitations = (
        (
            "Dış CSV kaynağı ve lisansı yalnız beyan edilmiştir; sensör eşlemesi, etiketler ve eşikler saha için doğrulanmamıştır."
            if external
            else "Veriler sentetiktir; fiziksel model ve eşikler tesis verisiyle kalibre edilmemiştir."
        ),
        "Kanıt kontrolü hesapların kaynağa uygunluğunu doğrular; fiziksel nedeni kesinleştirmez.",
    )
    signature = signature_from(ctx.signals)
    if signature is not None and signature[0].in_distribution:
        limitations += (
            f"Aday sıralaması dijital ikiz verisiyle eğitilmiş imza sınıflandırıcısından ({load_model().model_id}) "
            "gelir; olasılıklar sentetik test kümesinde kalibre edilmiştir, saha verisiyle yeniden "
            "eğitilmeden tesis doğruluğu varsayılmaz.",
        )
    else:
        if signature is not None:
            limitations += (
                "Pencere sınıflandırıcının eğitim aralığının dışında; adaylar yalnızca örnek kurallardan üretildi.",
            )
        limitations += (
            "Hipotezler deterministik adaylardır; doğrulanmış arıza veya olasılık tahmini değildir.",
        )
    if ctx.quality.measured_clear:
        limitations += (
            "Yalnız ölçülen kanallara bakıldı; belirti olmaması ölçülmeyen taraftaki bir arızayı dışlamaz. "
            "Küçük arızalar ölçülen kanallarda eşiğe ulaşmayabilir.",
        )
    if status == "needs_review" and not hypotheses:
        if ctx.quality.measured_anomalies:
            limitations += (
                "Yalnız ölçülen kanallara bakıldı; neden adayı üretilmedi. Bu bir arıza teşhisi değildir.",
            )
        if any(o.code == "COOLING_CAPACITY_LIMIT" for o in observations):
            limitations += (
                "Arıza adayı yok; ısınma, BT yükünün soğutma kapasitesine yaklaşmasıyla açıklanabilir. "
                "Bu bir arıza teşhisi değildir.",
            )
        elif not ctx.quality.measured_anomalies:
            limitations += ("Mevcut kurallar bu belirti için destekli bir kök neden adayı üretemedi.",)
    research = None
    if ctx.request.research is not None:
        research = ResearchSummary(
            missing_fields=ctx.missing_data.fields if ctx.missing_data else (),
            stale_stream=ctx.missing_data.stale_stream if ctx.missing_data else False,
            historical_matches=ctx.history.matches if ctx.history else (),
            document_hits=ctx.retrieval.hits if ctx.retrieval else (),
            hypothesis_reviews=ctx.critique.reviews if ctx.critique else (),
            simulation_cases=ctx.simulation.cases if ctx.simulation else (),
            model_adequate=ctx.simulation_validation.model_adequate if ctx.simulation_validation else None,
            model_mae_c=ctx.simulation_validation.mae_c if ctx.simulation_validation else None,
            model_rmse_c=ctx.simulation_validation.rmse_c if ctx.simulation_validation else None,
            model_persistence_rmse_c=ctx.simulation_validation.persistence_rmse_c
            if ctx.simulation_validation
            else None,
        )
        limitations += (
            "Geçmiş adaylar doğrulanmamıştır; yerel doküman eşleme sözcük tabanlıdır ve arıza kanıtı değildir.",
        )
        if ctx.simulation:
            limitations += (
                ctx.simulation.limitation,
                "Model hatası, nominal parametreli tek bölge modelinin ölçülen referans sıcaklığa göre "
                "açık çevrim hatasıdır. Sentetik tesis modelle aynı denklemden üretildiyse bu değer "
                "yalnızca öz-tutarlılıktır, doğrulama değildir; hiçbir durumda saha doğruluğunu göstermez.",
            )
        if ctx.simulation_validation and not ctx.simulation_validation.model_adequate:
            limitations += ("Model hata eşiğini aştı; what-if sonuçları yalnızca açıklayıcı örnektir.",)
    return TechnicalReport(
        incident_id=ctx.incident_id,
        status=status,
        summary=summary,
        observations=observations,
        hypotheses=hypotheses,
        evidence_ids=tuple(e.evidence_id for e in ctx.evidence),
        limitations=limitations,
        human_review_required=external or status != "clear",
        research=research,
        next_checks=next_checks(hypotheses, observations, partial_source=ctx.policy.measured_only_anomaly),
    )
