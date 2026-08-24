"""Record one signed delivery, then find it by shipment id."""

from datetime import datetime, timezone

from infrai_logs import InfraiLogs
from shipment_service import ProofOfDelivery, ShipmentEventRequest, ShipmentStatus, decide_event, structured_entry


def main() -> None:
    event = ShipmentEventRequest(
        shipment_id="SHP-2048",
        status=ShipmentStatus.delivered,
        occurred_at=datetime.now(timezone.utc),
        facility_code="PVG-04",
        proof=ProofOfDelivery(
            object_key="pod/SHP-2048/signed-receipt.pdf",
            checksum_sha256="a" * 64,
            signed_by="receiving-desk",
        ),
    )
    decision = decide_event(event)
    logs = InfraiLogs()
    logs.ingest([structured_entry(event, decision)], f"shipment-event:{event.event_id}")
    result = logs.search(event.shipment_id, service="shipment-job", trace_id=str(event.event_id))
    print({"decision": decision.value, "search": result})


if __name__ == "__main__":
    main()
