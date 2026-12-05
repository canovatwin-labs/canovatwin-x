"""Human-readable presentation, separate from analysis and persistence."""

import re

from .contracts import AnalysisRun, Hypothesis
from .persistence.models import RecordedAnalysis

_PROBABILITY = re.compile(r"model olasılığı ([^;()]+)")

SELF_CONSISTENCY_NOTE = (
    "  Not: Bu pencere referans üreticiyle (veya dynamic-1.0 ile) üretildi. Üretici, D06 modeliyle "
    "aynı ısıl denklemi ve parametreleri kullanır; bu hata öz-tutarlılıktır, doğrulama değil. "
    "Modelden ayrışan tesis için panel/API'deki dynamic-1.1 ikizini kullanın."
)


def model_check_is_self_consistent(record: RecordedAnalysis) -> bool:
    """True when the synthetic plant shares D06's equation, so its error only shows self-consistency."""
    if record.request.window.source != "synthetic":
        return False
    generation = record.generation or (
        record.stream_experiment.recipe.generation if record.stream_experiment else None
    )
    return generation is None or generation.generator_version == "dynamic-1.0"


def confidence_level(probability: float) -> str:
    """Display band for an uncalibrated classifier probability (same bands as the panel)."""
    if probability >= 0.8:
        return "Yüksek"
    if probability >= 0.5:
        return "Orta"
    return "Düşük"


def _explanation(run: AnalysisRun, hypothesis: Hypothesis) -> str:
    """Lead with the confidence band; the number follows with its calibration caveat."""
    supporting = set(hypothesis.supporting_evidence)
    values = [
        e.value for e in run.evidence if e.evidence_id in supporting and e.metric.startswith("signature_p_")
    ]
    if not values:
        return hypothesis.explanation
    level = confidence_level(max(values))
    return _PROBABILITY.sub(
        lambda match: f"{level} güven; model olasılığı {match.group(1)}, kalibre edilmedi",
        hypothesis.explanation,
    )


def render_text(run: AnalysisRun, *, self_consistency: bool = False) -> str:
    """Plain text report. ``self_consistency`` marks a model error that is not an independent check."""
    lines = [
        f"CanovaTwin X | {run.incident_id}",
        f"Çalışma: {run.status} | Saat: {run.clock_mode} | Kaynak: sentetik",
        "Çalışan roller: " + " → ".join(r.agent_id for r in run.trace),
        f"Araç çağrısı: {run.total_tool_calls} | LLM çağrısı: {run.llm_calls}",
    ]
    if run.failure:
        lines.append(f"Engel: {run.failure.code} — {run.failure.message}")
    if run.report:
        lines.extend([f"Sonuç: {run.report.status}", run.report.summary])
        lines.extend(
            f"Bulgu: {o.message} [kanıt: {', '.join(o.evidence_ids)}]" for o in run.report.observations
        )
        for h in run.report.hypotheses:
            lines.append(f"Aday {h.fault_code}: {_explanation(run, h)}")
            lines.append(f"  Destek: {', '.join(h.supporting_evidence)}")
            if h.contradicting_evidence:
                lines.append(f"  Karşı kanıt: {', '.join(h.contradicting_evidence)}")
        research = run.report.research
        if research:
            lines.extend(
                f"Geçmiş benzerlik: {match.run_id} | skor={match.score:.3f} | doğrulanmamış adaylar"
                for match in research.historical_matches
            )
            lines.extend(
                f"Kaynak: {hit.document_id} / {hit.version} [{hit.start}:{hit.end}] — {hit.excerpt}"
                for hit in research.document_hits
            )
            lines.extend(
                f"Hipotez kontrolü {review.fault_code}: {review.verdict} — {review.reason}"
                for review in research.hypothesis_reviews
            )
            lines.extend(
                f"What-if {case.scenario_id}: son={case.final_c:.2f}°C | modelde düşüş={case.reduction_vs_baseline_c:.2f}°C"
                for case in research.simulation_cases
            )
            if research.model_adequate is not None:
                verdict = "eşik içinde" if research.model_adequate else "eşik dışında"
                lines.append(
                    f"Model hatası: {verdict} | MAE={research.model_mae_c:.4f}°C | RMSE={research.model_rmse_c:.4f}°C"
                    + (
                        f" | sabit sıcaklık RMSE={research.model_persistence_rmse_c:.4f}°C"
                        if research.model_persistence_rmse_c is not None
                        else ""
                    )
                )
                if self_consistency:
                    lines.append(SELF_CONSISTENCY_NOTE)
        lines.extend(f"Kontrol: {check}" for check in run.report.next_checks)
        lines.extend(f"Sınır: {limitation}" for limitation in run.report.limitations)
    return "\n".join(lines)
