import gzip
import json
import re
from datetime import UTC, datetime

import boto3
import pytest
from botocore.stub import ANY, Stubber

from app.contract.fields import AI_FIELDS
from app.contract.items import AiSuggestionItem, suggestion_pk, suggestion_sk
from app.contract.messages import AiJobMessage
from app.evidence.extractor import EvidenceSource, summarize
from app.handlers.worker import handler
from app.llm.output_schema import SuggestionOutputV2, V1ResultCategoryOutput, V1UseNumbersOutput
from app.llm.provider import LlmUsage, RetryableLlmError, SuggestionResult
from app.worker.process import JobDeps, RetryLater, process_job, record_failure
from app.worker.snapshot import DynamoSnapshotReader, read_field_input
from app.worker.store import DynamoSuggestionStore, StoredState
from tests.fakes import FakeLlmProvider

GENDER = "general.gender_tag"
SNAP = "2026#000012#00000003#0000000042"
QUOTE = "The project trained 1,200 women farmers in seed business management in 2025."
VALUES = {
    "general.title": "Women-led seed enterprises",
    "general.description": {"value": "Seed businesses run by women's groups."},
    GENDER: {"value": 3},
    "evidence.items": [
        {"source": 0, "link": "https://example.org/report", "gender_related": True},
        {"source": 0, "link": "https://example.org/other"},
        {"source": 1, "file_url": "https://example.org/file.pdf", "gender_related": {"value": True}},
    ],
}


class FakeSnapshots:
    def __init__(self, values=VALUES):
        self.data = {(1001, SNAP): values}

    def values(self, result_code, snap_key):
        return self.data.get((result_code, snap_key))


class FakeStore:
    """Models the table: the item and its stored run. A replace is counted on the STORED run (never on the
    message's), and is refused when the reason or the run changed since the read."""

    def __init__(self):
        self.items: dict[tuple[str, str], AiSuggestionItem] = {}
        self.runs: dict[str, dict[str, int]] = {}

    def lookup(self, pk, sk):
        item = self.items.get((pk, sk))
        return None if item is None else StoredState(item.unavailableReason, item.runId)

    def write(self, item, counter, replaces=None):
        key = (item.pk, item.sk)
        current = self.items.get(key)
        if replaces is None:
            if current is not None:
                return False
        elif current is None or current.unavailableReason != replaces.reason or current.runId != replaces.run_id:
            return False
        else:
            item = item.model_copy(update={"runId": current.runId})
        owner = item.runId if replaces is None else current.runId
        self.items[key] = item
        run = self.runs.setdefault(owner, {"produced": 0, "unavailable": 0, "failed": 0})
        run[counter] += 1
        if replaces is not None:
            run["failed" if current.unavailableReason == "failed" else "unavailable"] -= 1
        return True


class FakeExtractor:
    def __init__(self, sources):
        self.sources = sources
        self.cache = None
        self.calls: list[list[str]] = []

    def extract(self, urls):
        self.calls.append(urls)
        return summarize([s for s in self.sources if s.url in urls])


def text_source(i, url, text=QUOTE):
    return EvidenceSource(i, url, "text", text=text)


def ok(value=2, quote=QUOTE, index=0):
    out = SuggestionOutputV2(
        reasoning="r", value=value, component="Gender Equality", evidence_quote=quote,
        evidence_source_index=index, explanation="Women-led enterprises are the result's main objective.",
    )
    return SuggestionResult("ok", "anthropic.claude-haiku-5-5", LlmUsage(100, 20, 80, 0), out)


def deps(llm=None, sources=None, store=None, snapshots=None):
    return JobDeps(
        snapshots=snapshots or FakeSnapshots(),
        store=store or FakeStore(),
        extractor=FakeExtractor(sources if sources is not None else [text_source(0, "https://example.org/report")]),
        provider=llm or FakeLlmProvider(),
        effort="medium",
        max_tokens=4000,
        clock=lambda: datetime(2026, 11, 20, 12, 0, tzinfo=UTC),
    )


def job(field=GENDER, version="v2-1.0.0", run="run-1"):
    return AiJobMessage(runId=run, resultCode="1001", snapKey=SNAP, fieldKey=field, promptVersion=version)


def stored(d, field=GENDER, version="v2-1.0.0") -> AiSuggestionItem:
    return d.store.items[(suggestion_pk(1001), suggestion_sk(SNAP, field, version))]


# ---- snapshot reading ----

def test_field_input_uses_flagged_links_and_maps_the_tag_level():
    fi = read_field_input(VALUES, GENDER, AI_FIELDS[GENDER])
    assert fi.title == "Women-led seed enterprises" and fi.description.startswith("Seed businesses")
    assert fi.reported == 2  # tag_levels id 3 = Principal
    assert fi.links == ["https://example.org/report", "https://example.org/file.pdf"]
    assert fi.evidence_scope == "field"


def test_without_flagged_links_all_result_links_are_used():
    fi = read_field_input(VALUES, "general.climate_tag", AI_FIELDS["general.climate_tag"])
    assert fi.evidence_scope == "result" and len(fi.links) == 3
    assert fi.reported is None  # not reported


def test_control_list_ids_map_to_levels_and_unknown_ids_are_not_guessed():
    irl, iul = "innovation_dev.readiness_level", "innovation_use.use_level.innovation_use_level"
    assert read_field_input({irl: {"value": 11}}, irl, AI_FIELDS[irl]).reported == 0
    assert read_field_input({irl: 20}, irl, AI_FIELDS[irl]).reported == 9
    assert read_field_input({iul: {"value": 1}}, iul, AI_FIELDS[iul]).reported == 0
    assert read_field_input({iul: {"value": 10}}, iul, AI_FIELDS[iul]).reported == 9
    fi = read_field_input({irl: {"value": 7}}, irl, AI_FIELDS[irl])  # 7 is not a readiness_levels id
    assert fi.reported is None and fi.links == [] and fi.evidence_scope == "none"


def test_dynamo_snapshot_reader_handles_plain_and_gzipped_values():
    client = boto3.client("dynamodb", region_name="us-east-1", aws_access_key_id="x", aws_secret_access_key="x")
    reader = DynamoSnapshotReader("cgiar-qa-test", client)
    with Stubber(client) as stub:
        key = {"pk": {"S": "RESULT#1001"}, "sk": {"S": f"SNAP#{SNAP}"}}
        expected = {"TableName": "cgiar-qa-test", "Key": key, "ProjectionExpression": ANY, "ExpressionAttributeNames": ANY}
        stub.add_response("get_item", {"Item": {"values": {"S": json.dumps({"a": 1})}}}, expected)
        stub.add_response("get_item", {"Item": {"valuesGz": {"B": gzip.compress(b'{"b": 2}')}}}, expected)
        stub.add_response("get_item", {}, expected)
        assert reader.values(1001, SNAP) == {"a": 1}
        assert reader.values(1001, SNAP) == {"b": 2}
        assert reader.values(1001, SNAP) is None


# ---- one job ----

def test_available_suggestion_is_stored_with_signal_and_counted():
    d = deps(FakeLlmProvider().enqueue(ok()))
    rep = process_job(job(), d, final_attempt=False)
    item = stored(d)
    assert rep.outcome == "produced" and rep.signal == "green"
    assert item.status == "available" and item.signal == "green" and item.quoteVerified is True
    assert item.suggestedValue == 2 and item.reportedValue == 2
    assert item.evidenceSource == "https://example.org/report" and item.evidenceSourceIndex == 0
    assert item.keys_consistent() and item.createdAt == "2026-11-20T12:00:00Z"
    assert d.store.runs["run-1"] == {"produced": 1, "unavailable": 0, "failed": 0}
    assert d.extractor.calls == [["https://example.org/report", "https://example.org/file.pdf"]]


def test_duplicate_delivery_neither_calls_the_model_nor_counts_twice():
    llm = FakeLlmProvider().enqueue(ok())
    d = deps(llm)
    process_job(job(), d, final_attempt=False)
    rep = process_job(job(), d, final_attempt=False)
    assert rep.outcome == "duplicate" and len(llm.calls) == 1
    assert d.store.runs["run-1"]["produced"] == 1


def test_suggestion_id_is_deterministic():
    a, b = deps(FakeLlmProvider().enqueue(ok())), deps(FakeLlmProvider().enqueue(ok()))
    process_job(job(), a, False)
    process_job(job(), b, False)
    assert stored(a).suggestionId == stored(b).suggestionId
    assert re.fullmatch(r"[0-9a-f]{32}", stored(a).suggestionId)


def test_unverified_quote_is_amber():
    d = deps(FakeLlmProvider().enqueue(ok(quote="A sentence that is not in the evidence at all.")))
    process_job(job(), d, False)
    assert stored(d).signal == "amber" and stored(d).quoteVerified is False


CATEGORY = "general.result_type"
USE_NUMBERS = "innovation_use.current_use.actors"
ROW = {"user": "actors", "user_type": "Farmers/ (agro)pastoralist/ herders/ fishers", "user_subtype": None,
       "quantity": 1200, "women": 700, "youth_women": None, "non_youth_women": None, "men": 500, "youth_men": None,
       "non_youth_men": None, "geolocation": "Kenya", "other_quantitative_measures": None}
INNOVATION_VALUES = {
    **VALUES,
    CATEGORY: {"value": 7},
    "innovation_use.current_use.actors": [{"actor_type": 1, "how_many": 1000}],
    "innovation_use.current_use.measures": [{"unit_of_measure": "hectares", "quantity": 40.5}],
    "innovation_use.projection_2030.actors": [{"actor_type": 1, "how_many": 99999}],
}


def v1_result(model, data):
    return SuggestionResult("ok", "anthropic.claude-haiku-5-5", LlmUsage(100, 20), model.model_validate(data))


def test_result_category_is_indicative_with_the_prompt_06_category():
    data = {"Reasoning": "r", "is_innovation": "False", "predicted_category_if_not": "Knowledge Product",
            "justification": "- A synthesis report, no new solution."}
    d = deps(FakeLlmProvider().enqueue(v1_result(V1ResultCategoryOutput, data)), snapshots=FakeSnapshots(INNOVATION_VALUES))
    assert process_job(job(field=CATEGORY, version="v1-1.0.0"), d, False).outcome == "produced"
    item = stored(d, field=CATEGORY, version="v1-1.0.0")
    assert (item.signal, item.valueKind, item.suggestedValue) == ("indicative", "category", "Knowledge Product")
    assert item.reportedValue == "innovation_development" and item.evidenceQuote is None
    assert item.explanation.startswith("- A synthesis report") and item.quoteVerified is False


def test_result_category_innovation_and_invalid_combination():
    yes = {"Reasoning": "r", "is_innovation": "True", "predicted_category_if_not": None, "justification": "j"}
    d = deps(FakeLlmProvider().enqueue(v1_result(V1ResultCategoryOutput, yes)), snapshots=FakeSnapshots(INNOVATION_VALUES))
    process_job(job(field=CATEGORY, version="v1-1.0.0"), d, False)
    assert stored(d, field=CATEGORY, version="v1-1.0.0").suggestedValue == "Innovation"

    no_category = {**yes, "is_innovation": "False"}
    d = deps(FakeLlmProvider().enqueue(v1_result(V1ResultCategoryOutput, no_category)))
    process_job(job(field=CATEGORY, version="v1-1.0.0"), d, False)
    assert stored(d, field=CATEGORY, version="v1-1.0.0").unavailableReason == "invalid_output"


def test_use_numbers_are_indicative_and_reported_as_the_three_current_use_lists():
    data = {"Reasoning": "r", "innovation_user_numbers": [ROW, {**ROW, "user": "other type", "user_type": "hectares",
            "quantity": 50.5, "women": None, "men": None}], "justification": "Total 1,250.5 ..."}
    d = deps(FakeLlmProvider().enqueue(v1_result(V1UseNumbersOutput, data)), snapshots=FakeSnapshots(INNOVATION_VALUES))
    process_job(job(field=USE_NUMBERS, version="v1-1.0.0"), d, False)
    item = stored(d, field=USE_NUMBERS, version="v1-1.0.0")
    assert item.signal == "indicative" and item.valueKind == "use_numbers"
    assert [r.quantity for r in item.suggestedValue] == [1200, 50.5]
    assert item.reportedValue == {  # projection_2030 is not part of it
        "actors": [{"actor_type": 1, "how_many": 1000}],
        "measures": [{"unit_of_measure": "hectares", "quantity": 40.5}],
    }
    assert item.coversFieldKeys == ["innovation_use.current_use.organizations", "innovation_use.current_use.measures"]


def test_use_numbers_empty_list_is_a_valid_suggestion():
    data = {"Reasoning": "r", "innovation_user_numbers": [], "justification": "No valid use numbers."}
    d = deps(FakeLlmProvider().enqueue(v1_result(V1UseNumbersOutput, data)))
    process_job(job(field=USE_NUMBERS, version="v1-1.0.0"), d, False)
    item = stored(d, field=USE_NUMBERS, version="v1-1.0.0")
    assert item.status == "available" and item.suggestedValue == [] and item.reportedValue is None


def test_indicative_fields_have_no_v2_criteria():
    d = deps()
    process_job(job(field=CATEGORY, version="v2-1.0.0"), d, False)
    assert stored(d, field=CATEGORY).unavailableReason == "no_criteria_for_field"


IRL = "innovation_dev.readiness_level"


@pytest.mark.parametrize("quote", ["A sentence that is not in the evidence at all.", "", "   "])
def test_irl_iul_without_a_verified_quote_is_unavailable(quote):
    for field in (IRL, "innovation_use.use_level.innovation_use_level"):
        d = deps(FakeLlmProvider().enqueue(ok(value=4, quote=quote)))
        rep = process_job(job(field=field), d, False)
        item = stored(d, field=field)
        assert rep.outcome == "unavailable" and item.unavailableReason == "no_supporting_quote"
        assert item.suggestedValue is None and item.modelId == "anthropic.claude-haiku-5-5"


def test_irl_with_a_verified_quote_has_level_and_quote():
    d = deps(FakeLlmProvider().enqueue(ok(value=6)))
    process_job(job(field=IRL), d, False)
    item = stored(d, field=IRL)
    assert item.status == "available" and item.suggestedValue == 6
    assert item.evidenceQuote == QUOTE and item.quoteVerified is True


@pytest.mark.parametrize(
    ("sources", "reason"),
    [
        ([], "no_readable_evidence"),
        ([EvidenceSource(0, "https://example.org/report", "private", reason="authentication_required")], "private_link"),
        ([EvidenceSource(0, "https://example.org/report", "unreadable", reason="too_short")], "no_readable_evidence"),
    ],
)
def test_no_readable_evidence_is_unavailable_without_a_model_call(sources, reason):
    llm = FakeLlmProvider()
    d = deps(llm, sources=sources)
    rep = process_job(job(), d, False)
    assert rep.outcome == "unavailable" and llm.calls == []
    assert stored(d).unavailableReason == reason and stored(d).reportedValue == 2
    assert d.store.runs["run-1"]["unavailable"] == 1


def test_transient_evidence_errors_retry_until_the_last_attempt():
    sources = [EvidenceSource(0, "https://example.org/report", "error", reason="timeout")]
    d = deps(sources=sources)
    with pytest.raises(RetryLater):
        process_job(job(), d, final_attempt=False)
    assert d.store.items == {}
    process_job(job(), d, final_attempt=True)
    assert stored(d).unavailableReason == "no_readable_evidence"


def test_refusal_truncation_and_out_of_range_values():
    refusal = SuggestionResult("refusal", "m", LlmUsage(10, 0))
    d = deps(FakeLlmProvider().enqueue(refusal))
    process_job(job(), d, False)
    assert stored(d).unavailableReason == "model_declined"

    truncated = SuggestionResult("truncated", "m", LlmUsage(10, 4000))
    llm = FakeLlmProvider().enqueue(truncated, truncated)
    d = deps(llm)
    rep = process_job(job(), d, False)
    assert stored(d).unavailableReason == "invalid_output" and len(llm.calls) == 2
    assert llm.calls[1].max_tokens == 8000 and len(rep.usage) == 2

    d = deps(FakeLlmProvider().enqueue(ok(value=5)))
    process_job(job(), d, False)
    assert stored(d).unavailableReason == "invalid_output"


def test_truncated_then_ok_is_stored():
    llm = FakeLlmProvider().enqueue(SuggestionResult("truncated", "m", LlmUsage(10, 4000)), ok())
    d = deps(llm)
    assert process_job(job(), d, False).outcome == "produced"


def test_field_without_criteria_and_unknown_prompt_version():
    d = deps()
    process_job(job(field="general.title"), d, False)
    assert stored(d, field="general.title").unavailableReason == "no_criteria_for_field"
    process_job(job(version="v9-0.0.0"), d, False)
    assert stored(d, version="v9-0.0.0").unavailableReason == "failed"
    assert d.store.runs["run-1"] == {"produced": 0, "unavailable": 1, "failed": 1}


def test_missing_snapshot_retries_then_fails():
    d = deps(snapshots=FakeSnapshots(values=None))
    d.snapshots.data = {}
    with pytest.raises(RetryLater):
        process_job(job(), d, False)
    assert process_job(job(), d, True).outcome == "failed"


def test_a_failed_job_can_be_replaced_and_counters_move():
    d = deps(FakeLlmProvider().enqueue(RetryableLlmError("throttled", 429)))
    assert process_job(job(), d, final_attempt=True).outcome == "failed"
    assert d.store.runs["run-1"]["failed"] == 1
    d.provider = FakeLlmProvider().enqueue(ok())
    assert process_job(job(), d, final_attempt=False).outcome == "produced"
    assert d.store.runs["run-1"] == {"produced": 1, "unavailable": 0, "failed": 0}


def test_v1_prompt_runs_through_the_same_path():
    from app.llm.output_schema import V1ImpactAreaOutput

    out = V1ImpactAreaOutput(reasoning="r", short_justification="Principal focus on women.", score=2,
                             component="Gender Equality", evidence_quote=QUOTE)
    d = deps(FakeLlmProvider().enqueue(SuggestionResult("ok", "m", LlmUsage(1, 1), out)))
    process_job(job(version="v1-1.0.0"), d, False)
    item = stored(d, version="v1-1.0.0")
    assert item.signal == "green" and item.explanation == "Principal focus on women."
    assert item.evidenceSource == "https://example.org/report"  # found by the quote


# ---- replaceable items and the owning run (bugfix package-evidence-reprocess) ----

FINAL_REASONS = ["no_supporting_quote", "private_link", "invalid_output", "model_declined",
                 "out_of_scope_funding", "no_criteria_for_field"]


def seed(d, reason, run="load-1", field=GENDER, version="v2-1.0.0"):
    """Put a stored item (`reason` None = available) and count it on its run, as the worker would have."""
    extra = dict(status="available", unavailableReason=None, signal="green", explanation="e", quoteVerified=True) \
        if reason is None else dict(status="unavailable", unavailableReason=reason)
    item = _item(runId=run, sk=suggestion_sk(SNAP, field, version), fieldKey=field, promptVersion=version, **extra)
    d.store.items[(item.pk, item.sk)] = item
    counts = d.store.runs.setdefault(run, {"produced": 0, "unavailable": 0, "failed": 0})
    counts["produced" if reason is None else "failed" if reason == "failed" else "unavailable"] += 1
    return item


def no_evidence(d):
    d.extractor.sources = []  # nothing readable: the extractor returns no usable evidence


def test_no_readable_evidence_item_is_reprocessed_and_becomes_available():  # FR-2.S1
    d = deps(FakeLlmProvider().enqueue(ok()))
    seed(d, "no_readable_evidence", run="load-1")
    rep = process_job(job(run="load-1"), d, final_attempt=False)
    assert rep.outcome == "produced", f"FR-2.S1 second: {rep.outcome} llm calls: {len(d.provider.calls)}"
    assert len(d.provider.calls) == 1 and stored(d).status == "available"


def test_still_no_evidence_leaves_the_stored_item_and_the_counters_unchanged():  # FR-2.S2
    d = deps()
    before = seed(d, "no_readable_evidence", run="load-1")
    no_evidence(d)
    d.clock = lambda: datetime(2027, 1, 1, tzinfo=UTC)
    rep = process_job(job(run="load-2"), d, final_attempt=False)
    assert rep.outcome == "unavailable" and rep.reason == "no_readable_evidence"
    assert stored(d) == before and stored(d).runId == "load-1" and stored(d).createdAt == before.createdAt
    assert d.provider.calls == [] and d.store.runs == {"load-1": {"produced": 0, "unavailable": 1, "failed": 0}}


@pytest.mark.parametrize("reason", [None, *FINAL_REASONS])
def test_final_outcomes_stay_final_with_no_extractor_or_model_call(reason):  # FR-2.S3
    d = deps(FakeLlmProvider().enqueue(ok()))
    before = seed(d, reason, run="load-1")
    runs = {k: dict(v) for k, v in d.store.runs.items()}
    rep = process_job(job(run="load-2"), d, final_attempt=True)
    assert rep.outcome == "duplicate"
    assert d.extractor.calls == [] and d.provider.calls == []
    assert stored(d) == before and d.store.runs == runs


def test_failed_is_replaced_by_a_success_and_a_new_failed_over_it_writes_nothing():  # FR-2.S4
    d = deps(FakeLlmProvider().enqueue(RetryableLlmError("throttled", 429)))
    before = seed(d, "failed", run="load-1")
    assert process_job(job(run="load-1"), d, final_attempt=True).outcome == "failed"
    assert stored(d) == before and d.store.runs["load-1"] == {"produced": 0, "unavailable": 0, "failed": 1}
    d.provider = FakeLlmProvider().enqueue(ok())
    assert process_job(job(run="load-1"), d, final_attempt=False).outcome == "produced"
    assert d.store.runs["load-1"] == {"produced": 1, "unavailable": 0, "failed": 0}


def test_a_concurrent_replacement_makes_the_slower_delivery_a_duplicate_that_counts_nothing():  # FR-2.S5
    class Racing(FakeStore):
        def lookup(self, pk, sk):
            state = super().lookup(pk, sk)
            # another delivery of the same job replaces the item right after this read
            winner = _item(status="available", unavailableReason=None, signal="green", explanation="e",
                           quoteVerified=True, runId="load-1")
            assert self.write(winner, "produced", state) is True
            return state

    d = deps(FakeLlmProvider().enqueue(ok()), store=Racing())
    seed(d, "no_readable_evidence", run="load-1")
    rep = process_job(job(run="load-1"), d, final_attempt=False)
    assert rep.outcome == "duplicate"
    assert d.store.runs == {"load-1": {"produced": 1, "unavailable": 0, "failed": 0}}  # the winner's count only


@pytest.mark.parametrize("final_attempt", [True, False])
def test_a_transient_failure_does_not_downgrade_a_settled_item(final_attempt):  # FR-2.S6
    d = deps(FakeLlmProvider().enqueue(RetryableLlmError("throttled", 429)))
    before = seed(d, "no_readable_evidence", run="load-1")
    if final_attempt:
        rep = process_job(job(run="load-1"), d, final_attempt=True)
    else:
        with pytest.raises(RetryLater):
            process_job(job(run="load-1"), d, final_attempt=False)
        rep = record_failure(job(run="load-1"), d, "error_KeyError")
    assert rep.outcome == "failed"
    assert stored(d) == before and stored(d).unavailableReason == "no_readable_evidence"
    assert d.store.runs["load-1"] == {"produced": 0, "unavailable": 1, "failed": 0}


def test_record_failure_inserts_over_an_absent_item_and_writes_nothing_over_a_final_one():  # FR-2.S7
    d = deps()
    assert record_failure(job(), d, "error_KeyError").outcome == "failed"
    assert stored(d).unavailableReason == "failed" and d.store.runs["run-1"]["failed"] == 1
    final = deps()
    before = seed(final, None, run="load-1")
    assert record_failure(job(run="load-2"), final, "error_KeyError").outcome == "duplicate"
    assert stored(final) == before and final.store.runs == {"load-1": {"produced": 1, "unavailable": 0, "failed": 0}}


def test_a_replacement_in_the_same_run_moves_the_count_and_keeps_the_total():  # FR-3.S1
    d = deps(FakeLlmProvider().enqueue(ok()))
    seed(d, "no_readable_evidence", run="load-1")
    assert process_job(job(run="load-1"), d, False).outcome == "produced"
    assert d.store.runs == {"load-1": {"produced": 1, "unavailable": 0, "failed": 0}}


def test_a_delivery_under_another_run_counts_a_no_readable_evidence_replacement_on_the_owning_run():  # FR-3.S2a
    d = deps(FakeLlmProvider().enqueue(ok()))
    seed(d, "no_readable_evidence", run="load-1")
    assert process_job(job(run="load-2"), d, False).outcome == "produced"
    assert d.store.runs == {"load-1": {"produced": 1, "unavailable": 0, "failed": 0}}, f"FR-3.S2a runs: {d.store.runs}"
    assert stored(d).runId == "load-1"


def test_a_delivery_under_another_run_counts_a_failed_replacement_on_the_owning_run():  # FR-3.S2b
    d = deps(FakeLlmProvider().enqueue(ok()))
    seed(d, "failed", run="load-1")
    assert process_job(job(run="load-2"), d, False).outcome == "produced"
    assert d.store.runs == {"load-1": {"produced": 1, "unavailable": 0, "failed": 0}}, \
        f"FR-3.S2b runs: {d.store.runs} item runId: {stored(d).runId}"
    assert stored(d).runId == "load-1"


def test_a_replacement_to_the_same_counter_moves_no_count():  # FR-3.S4
    d = deps()
    seed(d, "no_readable_evidence", run="load-1")
    d.extractor.sources = [EvidenceSource(0, "https://example.org/report", "private")]
    rep = process_job(job(run="load-1"), d, False)
    assert rep.outcome == "unavailable" and rep.reason == "private_link"
    assert stored(d).unavailableReason == "private_link"
    assert d.store.runs == {"load-1": {"produced": 0, "unavailable": 1, "failed": 0}}


# ---- SQS handler ----

def record(message_id, body, attempt=1):
    return {"messageId": message_id, "body": body, "attributes": {"ApproximateReceiveCount": str(attempt)}}


def test_handler_reports_only_the_failed_messages():
    llm = FakeLlmProvider().enqueue(ok(), RetryableLlmError("throttled", 429))
    d = deps(llm)
    event = {
        "Records": [
            record("m1", job().model_dump_json()),
            record("m2", "{not json"),
            record("m3", job(field="general.poverty_tag").model_dump_json()),
        ]
    }
    out = handler(event, deps=d)
    assert out == {"batchItemFailures": [{"itemIdentifier": "m2"}, {"itemIdentifier": "m3"}]}
    assert d.store.runs["run-1"]["produced"] == 1


def test_handler_stores_failed_on_the_last_attempt_and_acknowledges():
    d = deps(FakeLlmProvider().enqueue(RetryableLlmError("throttled", 429)))
    out = handler({"Records": [record("m1", job().model_dump_json(), attempt=3)]}, deps=d)
    assert out == {"batchItemFailures": []}
    assert stored(d).unavailableReason == "failed" and d.store.runs["run-1"]["failed"] == 1


def test_handler_unexpected_error_retries_then_records_failure():
    class Boom(FakeLlmProvider):
        def suggest(self, request):
            raise KeyError("x")

    d = deps(Boom())
    assert handler({"Records": [record("m1", job().model_dump_json(), 1)]}, deps=d)["batchItemFailures"]
    assert handler({"Records": [record("m1", job().model_dump_json(), 3)]}, deps=d)["batchItemFailures"] == []
    assert stored(d).unavailableReason == "failed"


# ---- DynamoDB adapter ----

def _client():
    return boto3.client("dynamodb", region_name="us-east-1", aws_access_key_id="x", aws_secret_access_key="x")


def _item(**over):
    base = dict(
        pk="RESULT#1001", sk=suggestion_sk(SNAP, GENDER, "v2-1.0.0"), resultCode=1001, snapKey=SNAP,
        fieldKey=GENDER, promptVersion="v2-1.0.0", suggestionId="0" * 32, runId="run-1",
        status="unavailable", unavailableReason="no_readable_evidence", createdAt="2026-11-20T12:00:00Z",
    )
    base.update(over)
    return AiSuggestionItem.model_validate({"__edb_e__": "aiSuggestion", "__edb_v__": "1", **base})


def test_store_writes_use_numbers_with_decimal_quantities():
    client = _client()
    calls = []
    client.transact_write_items = lambda **kw: calls.append(kw) or {}
    item = _item(sk=suggestion_sk(SNAP, USE_NUMBERS, "v1-1.0.0"), fieldKey=USE_NUMBERS, promptVersion="v1-1.0.0",
                 status="available", unavailableReason=None, signal="indicative", valueKind="use_numbers",
                 suggestedValue=[{**ROW, "quantity": 50.5}], reportedValue={"measures": [{"quantity": 40.5}]},
                 explanation="e", quoteVerified=False)
    assert DynamoSuggestionStore("cgiar-qa-test", client).write(item, "produced") is True
    put = calls[0]["TransactItems"][0]["Put"]["Item"]
    assert put["suggestedValue"]["L"][0]["M"]["quantity"] == {"N": "50.5"}
    assert put["suggestedValue"]["L"][0]["M"]["women"] == {"N": "700"}
    assert put["reportedValue"]["M"]["measures"]["L"][0]["M"]["quantity"] == {"N": "40.5"}


def _recorded(replaces=None, counter="unavailable", item=None):
    client = _client()
    calls = []
    client.transact_write_items = lambda **kw: calls.append(kw) or {}
    assert DynamoSuggestionStore("cgiar-qa-test", client).write(item or _item(), counter, replaces) is True
    (call,) = calls
    items = call["TransactItems"]
    assert len(items) == 2 and set(items[0]) == {"Put"} and set(items[1]) == {"Update"}  # Put first, one Update
    return items[0]["Put"], items[1]["Update"]


def _paths(update):
    """The attribute each action of an update expression targets (placeholders resolved), one entry per action."""
    import re as _re

    names = update["ExpressionAttributeNames"]
    return [names[ph] for ph in _re.findall(r"(?:ADD|,|SET)\s+(#\w+)", update["UpdateExpression"])]


def test_store_insert_is_one_conditional_transaction_with_a_single_add():
    put, update = _recorded()
    assert put["ConditionExpression"] == "attribute_not_exists(pk)" and "ExpressionAttributeValues" not in put
    assert put["Item"]["__edb_e__"] == {"S": "aiSuggestion"} and put["Item"]["resultCode"] == {"N": "1001"}
    assert "signal" not in put["Item"]  # None fields are not written
    assert update["Key"] == {"pk": {"S": "AIRUN#run-1"}, "sk": {"S": "RUN"}}
    assert update["UpdateExpression"].startswith("ADD #c :one SET")
    assert update["ExpressionAttributeNames"]["#c"] == "unavailable"
    assert update["ExpressionAttributeValues"][":one"] == {"N": "1"} and ":minus" not in update["ExpressionAttributeValues"]


def test_store_replace_across_counters_is_conditional_on_reason_and_run_and_counts_on_the_stored_run():  # FR-3.S2a/S2b
    # the message belongs to load-2; the stored item belongs to load-1
    put, update = _recorded(StoredState("no_readable_evidence", "load-1"), "produced", _item(runId="load-2"))
    assert put["ConditionExpression"] == "unavailableReason = :oldReason AND runId = :oldRun"
    assert put["ExpressionAttributeValues"] == {":oldReason": {"S": "no_readable_evidence"}, ":oldRun": {"S": "load-1"}}
    assert put["Item"]["runId"] == {"S": "load-1"}  # the item keeps its owning run
    assert update["Key"] == {"pk": {"S": "AIRUN#load-1"}, "sk": {"S": "RUN"}}  # never the message's run
    assert update["UpdateExpression"].startswith("ADD #c :one, #o :minus SET")
    assert update["ExpressionAttributeNames"]["#c"] == "produced" and update["ExpressionAttributeNames"]["#o"] == "unavailable"
    assert update["ExpressionAttributeValues"][":minus"] == {"N": "-1"} and update["ExpressionAttributeValues"][":one"] == {"N": "1"}
    assert update["ExpressionAttributeValues"][":r"] == {"S": "load-1"}
    paths = _paths(update)
    assert len(paths) == len(set(paths))  # no path twice in one expression


def test_store_replace_of_a_failed_item_subtracts_from_failed():  # FR-3.S2b
    put, update = _recorded(StoredState("failed", "load-1"), "produced", _item(runId="load-2"))
    assert put["ExpressionAttributeValues"][":oldReason"] == {"S": "failed"}
    assert update["Key"]["pk"] == {"S": "AIRUN#load-1"} and update["ExpressionAttributeNames"]["#o"] == "failed"


def test_store_replace_to_the_same_counter_has_no_add_and_names_no_path_twice():  # FR-3.S4
    put, update = _recorded(StoredState("no_readable_evidence", "load-1"), "unavailable", _item(unavailableReason="private_link"))
    expr = update["UpdateExpression"]
    paths = _paths(update)
    assert len(paths) == len(set(paths)), f"one path named twice in one expression: {paths}"
    assert "ADD" not in expr and expr.startswith("SET") and len(paths) == 3
    assert set(update["ExpressionAttributeNames"]) == {"#e", "#v", "#r"}  # no unused placeholder (DynamoDB rejects them)
    assert set(update["ExpressionAttributeValues"]) == {":e", ":v", ":r"}
    assert update["Key"]["pk"] == {"S": "AIRUN#load-1"}


def test_store_replace_always_carries_the_run_identity_for_a_missing_run_item():  # FR-3.S3
    for old, counter in (("no_readable_evidence", "produced"), ("failed", "unavailable"), ("no_readable_evidence", "unavailable")):
        _, update = _recorded(StoredState(old, "load-1"), counter, _item(runId="load-2"))
        expr, names, values = update["UpdateExpression"], update["ExpressionAttributeNames"], update["ExpressionAttributeValues"]
        for ph, attr, val in (("#e", "__edb_e__", ":e"), ("#v", "__edb_v__", ":v"), ("#r", "runId", ":r")):
            assert f"{ph} = if_not_exists({ph}, {val})" in expr and names[ph] == attr
        assert values[":e"] == {"S": "aiRun"} and values[":v"] == {"S": "1"} and values[":r"] == {"S": "load-1"}


def test_store_returns_false_when_the_put_condition_fails():  # FR-2.S5
    client = _client()
    store = DynamoSuggestionStore("cgiar-qa-test", client)
    with Stubber(client) as stub:
        for _ in range(2):
            stub.add_client_error(
                "transact_write_items",
                service_error_code="TransactionCanceledException",
                modeled_fields={"CancellationReasons": [{"Code": "ConditionalCheckFailed"}, {"Code": "None"}]},
            )
        assert store.write(_item(), "unavailable") is False
        assert store.write(_item(), "produced", StoredState("no_readable_evidence", "load-1")) is False


def test_store_raises_when_the_cancellation_is_not_the_put_condition():
    client = _client()
    store = DynamoSuggestionStore("cgiar-qa-test", client)
    with Stubber(client) as stub:
        stub.add_client_error(
            "transact_write_items",
            service_error_code="TransactionCanceledException",
            modeled_fields={"CancellationReasons": [{"Code": "None"}, {"Code": "ValidationError"}]},
        )
        with pytest.raises(client.exceptions.TransactionCanceledException):
            store.write(_item(), "unavailable")


def test_store_lookup_returns_the_stored_state_and_projects_no_reserved_word():
    client = _client()
    store = DynamoSuggestionStore("cgiar-qa-test", client)
    key = {"pk": {"S": "p"}, "sk": {"S": "s"}}
    expected = {"TableName": "cgiar-qa-test", "Key": key, "ProjectionExpression": "unavailableReason, runId", "ConsistentRead": True}
    with Stubber(client) as stub:
        stub.add_response("get_item", {}, expected)
        stub.add_response("get_item", {"Item": {}}, expected)
        stub.add_response("get_item", {"Item": {"unavailableReason": {"S": "failed"}, "runId": {"S": "load-1"}}}, expected)
        stub.add_response("get_item", {"Item": {"runId": {"S": "load-2"}}}, expected)
        assert [store.lookup("p", "s") for _ in range(4)] == [
            None, None, StoredState("failed", "load-1"), StoredState(None, "load-2")
        ]
    assert "status" not in expected["ProjectionExpression"]


def test_reported_result_type_maps_catalogued_ids_only():
    spec = AI_FIELDS["general.result_type"]
    assert read_field_input({"general.result_type": {"value": 7}}, "general.result_type", spec).reported == "innovation_development"
    assert read_field_input({"general.result_type": 2}, "general.result_type", spec).reported == "innovation_use"
    for not_catalogued in (3, 11, 99, None):  # capacity change, complementary innovation: no catalog key
        assert read_field_input({"general.result_type": not_catalogued}, "general.result_type", spec).reported is None


def test_www_links_without_scheme_get_https_and_other_text_is_ignored():
    spec = AI_FIELDS[GENDER]
    items = [{"link": "www.example.org/report"}, {"link": "see attached"}, {"file_url": "example.org"}]
    assert read_field_input({"evidence.items": items}, GENDER, spec).links == ["https://www.example.org/report"]


# ---- innovation package evidence (bugfix innovation-package-evidence) ----

RESULT_TYPE = "general.result_type"
USE_EVIDENCES = "ipsr_step_3.core.use_evidences"
READINESS_EVIDENCES = "ipsr_step_3.core.readiness_evidences"
PKG_A = "https://hdl.handle.net/10568/183220"
PKG_B = "https://hdl.handle.net/10568/186778"
ENV = "general.environment_tag"


def pkg_element(link, **flags):
    """An ipsr evidence element, as in the 10212 snapshot: every flag present, mostly false."""
    base = {
        "evidence_source": 0, "link": link, "is_public_file": True, "file_name": None, "file_url": None,
        "gender_related": False, "climate_related": False, "nutrition_related": False,
        "environmental_biodiversity_related": False, "poverty_related": False, "innovation_use_related": False,
        "description": None,
    }
    return {**base, **flags}


def package(use=None, readiness=None, result_type=10, **extra):
    values = {"general.title": "A package", "general.description": "Bundles two innovations.", GENDER: {"value": 3}, **extra}
    if result_type is not None:
        values[RESULT_TYPE] = result_type
    if use is not None:
        values[USE_EVIDENCES] = use
    if readiness is not None:
        values[READINESS_EVIDENCES] = readiness
    return values


def links_of(values, field=GENDER):
    fi = read_field_input(values, field, AI_FIELDS[field])
    return fi.links, fi.evidence_scope


def test_package_links_come_from_use_evidences():  # FR-1.S1
    assert links_of(package(use=[pkg_element(PKG_A)])) == ([PKG_A], "result")


def test_package_job_with_readable_use_evidence_is_available_and_indexes_the_merged_list():  # FR-1.S1, JD-9
    values = package(use=[pkg_element(PKG_A)])
    d = deps(FakeLlmProvider().enqueue(ok()), sources=[text_source(0, PKG_A)], snapshots=FakeSnapshots(values))
    rep = process_job(job(), d, False)
    item = stored(d)
    assert rep.outcome == "produced" and item.status == "available"
    assert item.evidenceSource == PKG_A and item.evidenceSourceIndex == 0
    assert d.extractor.calls == [[PKG_A]]

    # a link that comes only from readiness_evidences sits after the use_evidences ones
    values = package(use=[pkg_element(PKG_A)], readiness=[pkg_element(PKG_B)])
    d = deps(FakeLlmProvider().enqueue(ok(index=1)), sources=[text_source(1, PKG_B)], snapshots=FakeSnapshots(values))
    process_job(job(), d, False)
    assert d.extractor.calls == [[PKG_A, PKG_B]]
    assert stored(d).evidenceSource == PKG_B and stored(d).evidenceSourceIndex == 1


def test_package_same_url_in_both_lists_is_read_once_at_its_first_position():  # FR-1.S2
    values = package(use=[pkg_element(PKG_A), pkg_element(PKG_B)], readiness=[pkg_element(PKG_B), pkg_element("https://example.org/c")])
    assert links_of(values) == ([PKG_A, PKG_B, "https://example.org/c"], "result")
    d = deps(FakeLlmProvider().enqueue(ok()), sources=[text_source(0, PKG_A)], snapshots=FakeSnapshots(values))
    process_job(job(), d, False)
    assert d.extractor.calls == [[PKG_A, PKG_B, "https://example.org/c"]]


def test_package_links_are_use_first_then_readiness_capped_at_five():  # FR-1.S3
    use = [pkg_element(f"https://example.org/u{i}") for i in range(4)]
    readiness = [pkg_element(f"https://example.org/r{i}") for i in range(3)]
    links, scope = links_of(package(use=use, readiness=readiness))
    assert links == [f"https://example.org/u{i}" for i in range(4)] + ["https://example.org/r0"]
    assert scope == "result"


def test_package_with_only_readiness_evidences_uses_them():  # FR-1.S4
    for use in (None, []):
        assert links_of(package(use=use, readiness=[pkg_element(PKG_B)])) == ([PKG_B], "result")


def test_package_never_reads_evidence_items():  # FR-1.S5
    other = [{"source": 0, "link": "https://example.org/items-only", "gender_related": True}]
    assert links_of(package(use=[pkg_element(PKG_A)], **{"evidence.items": other})) == ([PKG_A], "result")
    assert links_of(package(use=[], readiness=[], **{"evidence.items": other})) == ([], "none")


@pytest.mark.parametrize(
    ("raw", "is_package"),
    [(10, True), ("10", True), ({"value": 10}, True), (True, False), (None, False), ("abc", False), ([10], False)],
)
def test_result_type_forms_decide_package_with_the_same_parse_as_the_reported_category(raw, is_package):  # FR-1.S6
    values = package(use=[pkg_element(PKG_A)], **{"evidence.items": [{"link": "https://example.org/items"}]})
    values[RESULT_TYPE] = raw  # set explicitly, so None is a present null
    expected = [PKG_A] if is_package else ["https://example.org/items"]
    assert links_of(values)[0] == expected
    reported = read_field_input(values, RESULT_TYPE, AI_FIELDS[RESULT_TYPE]).reported
    assert (reported == "innovation_package") is is_package  # the category and the source can never disagree


def test_package_flagged_element_is_the_only_link_with_field_scope():  # FR-1.S7
    use = [pkg_element(PKG_A), pkg_element(PKG_B, gender_related=True)]
    assert links_of(package(use=use)) == ([PKG_B], "field")


def test_package_10212_shape_uses_the_environment_flag_alias_only_for_package_elements():  # FR-1.S8
    values = package(
        use=[pkg_element(PKG_A)],
        readiness=[pkg_element(PKG_B, nutrition_related=True, environmental_biodiversity_related=True)],
    )
    assert links_of(values, ENV) == ([PKG_B], "field")
    assert links_of(values, "general.nutrition_tag") == ([PKG_B], "field")
    assert links_of(values, GENDER) == ([PKG_A, PKG_B], "result")
    # BUT: evidence.items elements keep environment_related; the package name does not flag them
    items = [
        {"link": "https://example.org/x", "environmental_biodiversity_related": True},
        {"link": "https://example.org/y"},
    ]
    non_package = {RESULT_TYPE: 2, "evidence.items": items}
    assert links_of(non_package, ENV) == (["https://example.org/x", "https://example.org/y"], "result")


@pytest.mark.parametrize(
    "values",
    [
        package(),
        package(use=[], readiness=[]),
        package(use=[{"evidence_source": 0, "link": None, "file_url": None}], readiness=[{"link": "see attached"}]),
    ],
)
def test_package_without_a_usable_link_has_no_links_and_no_model_call(values):  # FR-2.S1
    assert links_of(values) == ([], "none")
    llm = FakeLlmProvider()
    d = deps(llm, snapshots=FakeSnapshots(values))
    rep = process_job(job(), d, False)
    assert rep.outcome == "unavailable" and llm.calls == []
    assert stored(d).unavailableReason == "no_readable_evidence"


def test_package_private_source_is_private_link_and_is_public_file_is_not_consulted():  # FR-2.S2
    values = package(use=[pkg_element(PKG_A)])
    llm = FakeLlmProvider()
    d = deps(llm, sources=[EvidenceSource(0, PKG_A, "private", reason="authentication_required")], snapshots=FakeSnapshots(values))
    process_job(job(), d, False)
    assert stored(d).unavailableReason == "private_link" and llm.calls == []

    # BUT: is_public_file false does not make a readable source private
    values = package(use=[pkg_element(PKG_A, is_public_file=False)])
    d = deps(FakeLlmProvider().enqueue(ok()), sources=[text_source(0, PKG_A)], snapshots=FakeSnapshots(values))
    process_job(job(), d, False)
    assert stored(d).status == "available" and d.extractor.calls == [[PKG_A]]


@pytest.mark.parametrize("bad_use", ["https://example.org/not-a-list", {"link": "https://example.org/obj"}, 42, True])
def test_package_malformed_lists_add_nothing_and_do_not_raise(bad_use):  # FR-2.S3
    values = package(use=bad_use, readiness=[None, "https://example.org/str", pkg_element(PKG_B)])
    assert links_of(values) == ([PKG_B], "result")


def test_non_package_type_ignores_the_ipsr_keys():  # FR-3.S1
    values = package(use=[pkg_element(PKG_A)], readiness=[pkg_element(PKG_B)], result_type=7,
                     **{"evidence.items": [{"link": "https://example.org/items"}]})
    assert links_of(values) == (["https://example.org/items"], "result")


def test_without_a_result_type_the_ipsr_keys_are_not_read():  # FR-3.S2
    assert links_of(package(use=[pkg_element(PKG_A)], result_type=None)) == ([], "none")


# ---- package complementary evidence (bugfix package-evidence-reprocess) ----

COMPLEMENTARY = "ipsr_step_3.complementary_components"
URLS = {name: f"https://example.org/{name}" for name in ("c1", "e1", "e2", "e3", "e4", "e5", "u", "r", "x")}


def entry(use=None, readiness=None):
    return {"use_evidences": [] if use is None else use, "readiness_evidences": [] if readiness is None else readiness}


def test_package_links_include_complementary_entries_when_the_core_lists_are_empty():  # FR-1.S1 (7949 shape)
    values = package(use=[], readiness=[], **{COMPLEMENTARY: [
        entry([pkg_element(PKG_A)], [pkg_element(PKG_B)]),
        entry(),
    ]})
    assert links_of(values) == ([PKG_A, PKG_B], "result")


def test_package_links_are_core_then_entries_in_order_without_duplicates_capped_at_five():  # FR-1.S2
    el = {name: pkg_element(url) for name, url in URLS.items()}
    values = package(use=[el["c1"]], readiness=[], **{COMPLEMENTARY: [
        entry([el["e1"]], [el["e2"]]),
        entry([el["e3"]], [el["e1"]]),
        entry([el["e4"]], [el["e5"]]),
    ]})
    assert links_of(values) == ([URLS["c1"], URLS["e1"], URLS["e2"], URLS["e3"], URLS["e4"]], "result")


def test_package_flag_in_a_complementary_entry_decides_field_scope_and_the_alias():  # FR-1.S3
    u = pkg_element(URLS["u"])
    r = pkg_element(URLS["r"], environmental_biodiversity_related=True)
    values = package(use=[], readiness=[], **{COMPLEMENTARY: [entry([u], [r])]})
    assert links_of(values, ENV) == ([URLS["r"]], "field")
    assert links_of(values, GENDER) == ([URLS["u"], URLS["r"]], "result")


@pytest.mark.parametrize("complementary", [
    "https://example.org/not-a-list",
    [
        None,
        "https://example.org/a-string",
        {},
        {"use_evidences": {"link": "https://example.org/obj"}, "readiness_evidences": "https://example.org/str"},
        {"use_evidences": [None, "https://example.org/el", pkg_element(PKG_A)], "readiness_evidences": 7},
    ],
])
def test_package_malformed_complementary_data_adds_only_valid_links_and_does_not_raise(complementary):  # FR-1.S4
    values = package(use=[], readiness=[], **{COMPLEMENTARY: complementary})
    expected = [] if isinstance(complementary, str) else [PKG_A]
    assert links_of(values) == (expected, "result" if expected else "none")


def test_non_package_type_does_not_read_complementary_entries():  # FR-1.S5
    values = package(result_type=7, **{
        "evidence.items": [{"link": URLS["x"]}],
        COMPLEMENTARY: [entry([pkg_element(PKG_A)], [pkg_element(PKG_B)])],
    })
    assert links_of(values) == ([URLS["x"]], "result")
