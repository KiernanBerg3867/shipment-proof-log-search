"""Typed HTTP service for shipment events and proof-of-delivery decisions."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from infrai_logs import InfraiError, InfraiLogs


class ShipmentStatus(str, Enum):
    picked_up = "picked_up"
    in_transit = "in_transit"
    delivered = "delivered"
    delivery_exception = "delivery_exception"


class ProofOfDelivery(BaseModel):
    object_key: str = Field(min_length=1)
    checksum_sha256: str = Field(min_length=64, max_length=64)
    signed_by: str = Field(min_length=1)


class ShipmentEventRequest(BaseModel):
    shipment_id: str = Field(min_length=1)
    event_id: UUID = Field(default_factory=uuid4)
    status: ShipmentStatus
    occurred_at: datetime
    facility_code: str = Field(min_length=1)
    proof: ProofOfDelivery | None = None
    exception_reason: str | None = None


class EventDecision(str, Enum):
    recorded = "recorded"
    needs_exception_review = "needs_exception_review"


class ShipmentEventResult(BaseModel):
    shipment_id: str
    event_id: UUID
    decision: EventDecision


def decide_event(event: ShipmentEventRequest) -> EventDecision:
    if event.status is ShipmentStatus.delivered and event.proof is None:
        return EventDecision.needs_exception_review
    if event.status is ShipmentStatus.delivery_exception and not event.exception_reason:
        return EventDecision.needs_exception_review
    return EventDecision.recorded


def structured_entry(event: ShipmentEventRequest, decision: EventDecision) -> dict[str, Any]:
    metadata: dict[str, Any] = {
        "shipment_id": event.shipment_id,
        "event_id": str(event.event_id),
        "shipment_status": event.status.value,
        "facility_code": event.facility_code,
        "decision": decision.value,
        "proof_object_key": event.proof.object_key if event.proof else None,
        "exception_reason": event.exception_reason,
    }
    return {
        "message": f"shipment {event.status.value}",
        "level": "warning" if decision is EventDecision.needs_exception_review else "info",
        "timestamp": event.occurred_at.astimezone(timezone.utc).isoformat(),
        "service": "shipment-job",
        "environment": os_environment(),
        "trace_id": str(event.event_id),
        "metadata": metadata,
    }


def os_environment() -> str:
    import os

    return os.environ.get("APP_ENV", "development")


app = FastAPI(title="Shipment event logger")


@app.post("/shipments/events", response_model=ShipmentEventResult)
def record_shipment_event(event: ShipmentEventRequest) -> ShipmentEventResult:
    decision = decide_event(event)
    try:
        InfraiLogs().ingest(
            [structured_entry(event, decision)],
            idempotency_key=f"shipment-event:{event.event_id}",
        )
    except InfraiError as exc:
        status = exc.status_code if 400 <= exc.status_code < 500 else 502
        raise HTTPException(status_code=status, detail={"code": exc.code, **exc.detail}) from exc
    return ShipmentEventResult(
        shipment_id=event.shipment_id,
        event_id=event.event_id,
        decision=decision,
    )


@app.get("/shipments/search")
def search_shipment_events(
    shipment_id: str = Query(min_length=1),
    event_id: UUID | None = None,
) -> dict[str, Any]:
    try:
        return InfraiLogs().search(
            shipment_id,
            service="shipment-job",
            trace_id=str(event_id) if event_id else None,
        )
    except InfraiError as exc:
        status = exc.status_code if 400 <= exc.status_code < 500 else 502
        raise HTTPException(status_code=status, detail={"code": exc.code, **exc.detail}) from exc
