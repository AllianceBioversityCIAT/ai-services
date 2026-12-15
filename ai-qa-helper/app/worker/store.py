"""Writes suggestions and run counters in the ElectroDB-compatible format.

One transaction per job: put the suggestion only if its key does not exist, and ADD 1 to the run
counter. A duplicate delivery fails the condition, so nothing is written and nothing is counted
twice: the counters stay exact under SQS at-least-once delivery.

A stored ``unavailable/failed`` or ``unavailable/no_readable_evidence`` item can be replaced:
re-enqueuing the job overwrites it. The replace is conditional on the reason and the ``runId``
that were read, and it is counted on the run that owns the item (its stored ``runId``, which the
item keeps): the old outcome's counter goes down by 1 and the new one up by 1 in the same
transaction, so the owning run's total does not change. When both outcomes share a counter,
nothing moves. A write is always exactly two transaction items (the Put, then one Update), and one
update expression never names a path twice: DynamoDB rejects both at runtime.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Literal, Protocol

from boto3.dynamodb.types import TypeSerializer

from app.contract.items import (
    ELECTRODB_ENTITY_RUN,
    ELECTRODB_VERSION,
    RUN_SK,
    AiSuggestionItem,
    run_pk,
)

Counter = Literal["produced", "unavailable", "failed"]

_ser = TypeSerializer()


@dataclass(frozen=True)
class StoredState:
    """What is stored for a job: its ``unavailableReason`` (None when ``available``) and the run that owns it."""

    reason: str | None
    run_id: str


class SuggestionStore(Protocol):
    def lookup(self, pk: str, sk: str) -> StoredState | None:
        """None when nothing is stored for the job."""
        ...

    def write(self, item: AiSuggestionItem, counter: Counter, replaces: StoredState | None = None) -> bool:
        """False when the condition fails (duplicate delivery or a concurrent writer): nothing written."""
        ...


def _dynamo_safe(v: Any) -> Any:
    """DynamoDB numbers are Decimal: floats (use numbers, e.g. hectares) are converted exactly as printed."""
    if isinstance(v, float):
        return Decimal(repr(v))
    if isinstance(v, dict):
        return {k: _dynamo_safe(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_dynamo_safe(x) for x in v]
    return v


def _av(doc: dict[str, Any]) -> dict[str, Any]:
    return {k: _ser.serialize(_dynamo_safe(v)) for k, v in doc.items()}


class DynamoSuggestionStore:
    def __init__(self, table: str, client: Any):
        self._table = table
        self._client = client

    def lookup(self, pk: str, sk: str) -> StoredState | None:
        # `status` is a DynamoDB reserved word: it must not be projected raw.
        resp = self._client.get_item(
            TableName=self._table,
            Key={"pk": {"S": pk}, "sk": {"S": sk}},
            ProjectionExpression="unavailableReason, runId",
            ConsistentRead=True,
        )
        item = resp.get("Item")
        if not item:
            return None
        return StoredState(item.get("unavailableReason", {}).get("S"), item["runId"]["S"])

    def write(self, item: AiSuggestionItem, counter: Counter, replaces: StoredState | None = None) -> bool:
        names = {"#e": "__edb_e__", "#v": "__edb_v__", "#r": "runId"}
        values: dict[str, Any] = {":e": ELECTRODB_ENTITY_RUN, ":v": ELECTRODB_VERSION}
        adds = "ADD #c :one"
        if replaces is None:
            put: dict[str, Any] = {"ConditionExpression": "attribute_not_exists(pk)"}
            names["#c"] = counter
            values[":one"] = 1
        else:
            item = item.model_copy(update={"runId": replaces.run_id})  # the item keeps its owning run
            put = {
                "ConditionExpression": "unavailableReason = :oldReason AND runId = :oldRun",
                "ExpressionAttributeValues": _av({":oldReason": replaces.reason, ":oldRun": replaces.run_id}),
            }
            old: Counter = "failed" if replaces.reason == "failed" else "unavailable"
            if old != counter:
                adds = "ADD #c :one, #o :minus"
                names |= {"#c": counter, "#o": old}
                values |= {":one": 1, ":minus": -1}
            else:
                adds = ""  # same counter: no ADD (two actions on one path are rejected, and ADD 0 is pointless)
        values[":r"] = item.runId
        identity = "SET #e = if_not_exists(#e, :e), #v = if_not_exists(#v, :v), #r = if_not_exists(#r, :r)"
        put |= {"TableName": self._table, "Item": _av(item.model_dump(by_alias=True, exclude_none=True))}
        try:
            self._client.transact_write_items(
                TransactItems=[
                    {"Put": put},
                    {
                        "Update": {
                            "TableName": self._table,
                            "Key": _av({"pk": run_pk(item.runId), "sk": RUN_SK}),
                            "UpdateExpression": f"{adds} {identity}".strip(),
                            "ExpressionAttributeNames": names,
                            "ExpressionAttributeValues": _av(values),
                        }
                    },
                ]
            )
        except self._client.exceptions.TransactionCanceledException as err:
            reasons = err.response.get("CancellationReasons") or []
            if reasons and reasons[0].get("Code") == "ConditionalCheckFailed":
                return False
            raise
        return True
