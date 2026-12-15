"""One job: (snapshot, field, promptVersion) -> one stored suggestion.

Order: skip if a final outcome is already stored -> criteria -> snapshot -> evidence (no readable evidence: unavailable,
no model call) -> model -> quote check -> signal -> conditional write + run counter.

Transient problems raise ``RetryLater`` (the handler reports the message as failed so SQS redelivers
it). On the last delivery the job is stored as ``unavailable/failed`` instead, so the run counters
account for every expected job and the field shows "not available" rather than staying pending.

A stored ``failed`` or ``no_readable_evidence`` item is replaceable: a re-delivery processes the job
again and overwrites it, counting the change on the run that owns the item. Any other stored item is
final (``duplicate``: no extractor or model call). Over a replaceable item a new ``failed``, or an
``unavailable`` with the same reason, writes nothing: it adds no information, and a transient error
must not downgrade a settled ``no_readable_evidence`` to ``failed``.
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal

from app.contract.fields import field_spec
from app.contract.items import (
    ELECTRODB_ENTITY_SUGGESTION,
    ELECTRODB_VERSION,
    AiSuggestionItem,
    suggestion_pk,
    suggestion_sk,
)
from app.contract.messages import AiJobMessage, UnavailableReason
from app.evidence.extractor import EvidenceExtractor, EvidenceOutcome
from app.llm.provider import Effort, LlmProvider, LlmUsage, RetryableLlmError
from app.prompts.builder import ResultContext
from app.prompts.loader import PromptSpec, UnknownPromptVersion, get_prompt
from app.utils.logger.logger_util import get_logger
from app.worker.snapshot import SnapshotReader, read_field_input
from app.worker.suggest import SuggestParams, suggest
from app.worker.store import Counter, StoredState, SuggestionStore

logger = get_logger()

Outcome = Literal["produced", "unavailable", "failed", "duplicate"]

REPLACEABLE = frozenset({"failed", "no_readable_evidence"})
"""Stored ``unavailableReason`` values a new delivery may overwrite. ``available`` and every other reason are final."""

_ID_NAMESPACE = uuid.UUID("3b0c5c55-6a4f-4f0e-9d0a-2f3918a1c0de")


class RetryLater(Exception):
    """Transient: let SQS redeliver the message."""


@dataclass
class JobDeps:
    snapshots: SnapshotReader
    store: SuggestionStore
    extractor: EvidenceExtractor
    provider: LlmProvider
    effort: Effort
    max_tokens: int
    clock: Callable[[], datetime] = field(default=lambda: datetime.now(UTC))
    max_tokens_retry: int = 8000
    """One retry with this cap when the first answer is truncated (thinking counts toward max_tokens)."""


@dataclass
class JobReport:
    """Safe to log: identifiers, counts and reasons only."""

    outcome: Outcome
    reason: str = ""
    signal: str = ""
    usage: list[LlmUsage] = field(default_factory=list)
    evidence_counts: dict[str, int] = field(default_factory=dict)


def process_job(msg: AiJobMessage, deps: JobDeps, final_attempt: bool) -> JobReport:
    job = _Job(msg, deps)
    stored = deps.store.lookup(job.pk, job.sk)
    if stored is not None and stored.reason not in REPLACEABLE:
        return JobReport("duplicate")
    job.stored = stored

    spec = field_spec(msg.fieldKey)
    try:
        prompt = get_prompt(msg.promptVersion, msg.fieldKey)
    except UnknownPromptVersion:
        logger.error("job: unknown promptVersion=%s", msg.promptVersion)
        return job.unavailable("failed", detail="unknown_prompt_version")
    if spec is None or prompt is None:
        return job.unavailable("no_criteria_for_field")

    values = deps.snapshots.values(job.result_code, msg.snapKey)
    if values is None:
        if not final_attempt:
            raise RetryLater("snapshot_not_found")
        return job.unavailable("failed", detail="snapshot_not_found")
    fi = read_field_input(values, msg.fieldKey, spec)

    evidence = deps.extractor.extract(fi.links)
    report_counts = dict(evidence.counts)
    if not evidence.readable:
        if evidence.counts.get("error") and not final_attempt:
            raise RetryLater("evidence_transient")
        reason: UnavailableReason = evidence.unavailable_reason or "no_readable_evidence"
        rep = job.unavailable(reason, reportedValue=fi.reported)
        rep.evidence_counts = report_counts
        return rep

    rep = _suggest(job, prompt, spec, fi, evidence, final_attempt)
    rep.evidence_counts = report_counts
    return rep


def record_failure(msg: AiJobMessage, deps: JobDeps, detail: str) -> JobReport:
    """Last-resort write used by the handler after an unexpected error on the final attempt."""
    job = _Job(msg, deps)
    stored = deps.store.lookup(job.pk, job.sk)
    # A final item stays out of `job.stored`: the insert is attempted and its condition fails (duplicate).
    job.stored = stored if stored is not None and stored.reason in REPLACEABLE else None
    return job.unavailable("failed", detail=detail)


def _suggest(job, prompt: PromptSpec, spec, fi, evidence: EvidenceOutcome, final_attempt: bool) -> JobReport:
    deps = job.deps
    params = SuggestParams(deps.effort, deps.max_tokens, deps.max_tokens_retry)
    try:
        out = suggest(deps.provider, prompt, spec, ResultContext(fi.title, fi.description), fi.reported, evidence, params)
    except RetryableLlmError as err:
        if not final_attempt:
            raise RetryLater(f"llm_retryable_{err.status}") from err
        return job.unavailable("failed", detail="llm_retryable_exhausted")

    if out.kind != "ok" or out.output is None:
        return job.unavailable(out.kind if out.kind != "ok" else "invalid_output", modelId=out.model_id, usage=out.usage)
    norm = out.output
    item = job.item(
        status="available",
        signal=out.signal,
        explanation=norm.explanation,
        evidenceQuote=None if spec.indicative else norm.evidence_quote,
        evidenceSource=out.source_url,
        evidenceSourceIndex=out.source_index,
        valueKind=spec.value_kind,
        suggestedValue=norm.value,
        reportedValue=fi.reported,
        coversFieldKeys=list(spec.covers) or None,
        quoteVerified=out.quote_verified,
        partialEvidence=evidence.partial,
        modelId=out.model_id,
        evidenceHash=evidence.evidence_hash,
    )
    written = deps.store.write(item, "produced", job.stored)
    return JobReport("produced" if written else "duplicate", signal=out.signal or "", usage=out.usage)


class _Job:
    def __init__(self, msg: AiJobMessage, deps: JobDeps):
        self.msg = msg
        self.deps = deps
        self.result_code = int(msg.resultCode)
        self.pk = suggestion_pk(self.result_code)
        self.sk = suggestion_sk(msg.snapKey, msg.fieldKey, msg.promptVersion)
        self.stored: StoredState | None = None
        """The replaceable item this job would overwrite, or None when nothing is stored."""

    def item(self, **fields) -> AiSuggestionItem:
        return AiSuggestionItem.model_validate(
            {
                "pk": self.pk,
                "sk": self.sk,
                "__edb_e__": ELECTRODB_ENTITY_SUGGESTION,
                "__edb_v__": ELECTRODB_VERSION,
                "resultCode": self.result_code,
                "snapKey": self.msg.snapKey,
                "fieldKey": self.msg.fieldKey,
                "promptVersion": self.msg.promptVersion,
                "suggestionId": uuid.uuid5(_ID_NAMESPACE, f"{self.pk}|{self.sk}").hex,
                "runId": self.msg.runId,
                "createdAt": self.deps.clock().isoformat().replace("+00:00", "Z"),
                **fields,
            }
        )

    def unavailable(
        self, reason: UnavailableReason, detail: str = "", usage: list[LlmUsage] | None = None, **fields
    ) -> JobReport:
        counter: Counter = "failed" if reason == "failed" else "unavailable"
        if self.stored is not None and (reason == "failed" or reason == self.stored.reason):
            # Nothing new to store over a replaceable item: report the outcome, never `duplicate`.
            return JobReport("failed" if reason == "failed" else "unavailable", reason=detail or reason, usage=usage or [])
        written = self.deps.store.write(
            self.item(status="unavailable", unavailableReason=reason, **fields), counter, self.stored
        )
        outcome: Outcome = ("failed" if reason == "failed" else "unavailable") if written else "duplicate"
        return JobReport(outcome, reason=detail or reason, usage=usage or [])
