"""Fan step test in the digital twin: does a short fan command change separate fan
performance loss (F01) from a fan command/feedback mismatch (F07)?

Passive data confuses the two (about 81 % on the synthetic test set). The report asks
the technician to change the fan command briefly and watch the feedback. This module
measures how well that works in the twin. The decision rules are fixed before any
measurement and are not tuned on its results:

- ``follows``: the feedback moves by at least a fifth of the command change
  (gain ≥ 0,2). A feedback that does not follow points to a mismatch.
- ``proportional``: the feedback moves in proportion to its own level, as a fan that
  turns slower but still obeys does (gain / (feedback ÷ command before the step) ≥ 0,9).
  A feedback pulled toward a fixed value moves less than proportionally.

Synthetic only. In the twin the two faults differ exactly in how feedback answers the
command, so a clean separation here is partly by construction; it is no field result.
"""

from dataclasses import dataclass
from statistics import fmean

from ..contracts import SensorSample
from ..operating import ExperimentVariation, GenerationMetadata, generate_experiment_case

FOLLOWS_GAIN = 0.2
PROPORTIONAL_RATIO = 0.9
SETTLE_S = 10
# A load swing moves the command by a few points on its own; a test step must be larger.
MIN_COMMAND_CHANGE_PCT = 5.0


@dataclass(frozen=True)
class StepResponse:
    command_change_pct: float
    feedback_change_pct: float
    gain: float
    proportional_gain: float

    def verdict(self, rule: str) -> str:
        """'fan_loss' or 'fan_mismatch' under the named rule."""
        if rule == "follows":
            return "fan_loss" if self.gain >= FOLLOWS_GAIN else "fan_mismatch"
        if rule == "proportional":
            return "fan_loss" if self.proportional_gain >= PROPORTIONAL_RATIO else "fan_mismatch"
        raise ValueError(f"Unknown rule {rule}")


def step_response(samples: tuple[SensorSample, ...], start: int, duration_s: int) -> StepResponse:
    """Mean command and feedback over the 10 s before the step and its last 10 s."""
    if start < SETTLE_S or start + duration_s > len(samples) or duration_s < SETTLE_S:
        raise ValueError("The step and its settling spans must lie inside the window")
    before = samples[start - SETTLE_S : start]
    during = samples[start + duration_s - SETTLE_S : start + duration_s]
    command_before = fmean(s.fan_command_pct for s in before)
    feedback_before = fmean(s.fan_feedback_pct for s in before)
    command_change = fmean(s.fan_command_pct for s in during) - command_before
    feedback_change = fmean(s.fan_feedback_pct for s in during) - feedback_before
    if abs(command_change) < MIN_COMMAND_CHANGE_PCT:
        raise ValueError("The fan command did not change enough; the step test says nothing")
    gain = feedback_change / command_change
    level = feedback_before / command_before if command_before else 0.0
    return StepResponse(
        command_change_pct=command_change,
        feedback_change_pct=feedback_change,
        gain=gain,
        proportional_gain=gain / level if level else 0.0,
    )


def run_step_test(metadata: GenerationMetadata, variation: ExperimentVariation) -> StepResponse:
    case = generate_experiment_case(metadata, variation)
    start = int(metadata.count * variation.command_step_fraction)
    return step_response(case.window.samples, start, variation.command_step_s)
