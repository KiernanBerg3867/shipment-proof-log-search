from datetime import datetime, timezone

from shipment_service import EventDecision, ShipmentEventRequest, ShipmentStatus, decide_event, structured_entry


def test_delivered_shipment_without_proof_enters_exception_review() -> None:
    event = ShipmentEventRequest(
        shipment_id="SHP-9",
        status=ShipmentStatus.delivered,
        occurred_at=datetime(2026, 8, 18, 8, 0, tzinfo=timezone.utc),
        facility_code="SHA-02",
    )

    decision = decide_event(event)
    entry = structured_entry(event, decision)

    assert decision is EventDecision.needs_exception_review
    assert entry["level"] == "warning"
    assert entry["metadata"]["shipment_id"] == "SHP-9"
    assert entry["metadata"]["proof_object_key"] is None
