"""Application service joining deterministic analysis with immutable history."""

from collections.abc import Callable
from datetime import UTC, datetime
from uuid import uuid4

from .contracts import AnalysisRequest, AnalysisRun
from .dataset_intake.models import UploadMetadata
from .operating import GenerationMetadata
from .persistence.errors import ReplayIncompatible
from .persistence.models import RecordedAnalysis, ReplayOutcome
from .persistence.repository import AnalysisRepository
from .policy import REPLAYABLE_ENGINE_VERSIONS, Policy, default_policy, replay_policy
from .stream_experiment import StreamExperiment
from .supervisor import Supervisor
from .version import ENGINE_VERSION


def compare_results(before: AnalysisRun, after: AnalysisRun) -> tuple[str, ...]:
    """Elapsed time is measured anew; every other output/trace field must agree."""
    excluded = {"trace": {"__all__": {"elapsed_ms"}}}
    left, right = before.model_dump(exclude=excluded), after.model_dump(exclude=excluded)
    return tuple(key for key in left if left[key] != right[key])


class HistoryService:
    def __init__(self, repository: AnalysisRepository, *, clock: Callable[[], datetime] | None = None):
        self.repository = repository
        self._clock = clock or (lambda: datetime.now(UTC))

    def analyze(
        self,
        request: AnalysisRequest,
        *,
        policy: Policy | None = None,
        actor: str = "local-user",
        replay_of: str | None = None,
        generation: GenerationMetadata | None = None,
        stream_experiment: StreamExperiment | None = None,
        upload: UploadMetadata | None = None,
    ) -> RecordedAnalysis:
        policy = policy or default_policy(request)
        result = Supervisor(policy).run(request)
        record = RecordedAnalysis(
            run_id=f"RUN-{uuid4().hex}",
            recorded_at=self._clock(),
            actor=actor,
            engine_version=ENGINE_VERSION,
            request=request,
            policy=policy,
            result=result,
            replay_of=replay_of,
            generation=generation,
            stream_experiment=stream_experiment,
            upload=upload,
        )
        return self.repository.save(record)

    def replay(self, run_id: str, *, actor: str = "local-user") -> ReplayOutcome:
        original = self.repository.get_run(run_id)
        if original.engine_version not in REPLAYABLE_ENGINE_VERSIONS:
            raise ReplayIncompatible(
                f"Engine {ENGINE_VERSION} replays records of engines {', '.join(sorted(REPLAYABLE_ENGINE_VERSIONS))}"
            )
        # Older records replay with the rules their engine did not have switched off.
        record = self.analyze(
            original.request,
            policy=replay_policy(original.policy, original.engine_version),
            actor=actor,
            replay_of=run_id,
            generation=original.generation,
            stream_experiment=original.stream_experiment,
            upload=original.upload,
        )
        differences = compare_results(original.result, record.result)
        return ReplayOutcome(record=record, matches=not differences, differences=differences)
