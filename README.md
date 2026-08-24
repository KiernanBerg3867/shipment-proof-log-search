# Search shipment events and signed-delivery evidence

The working rule is short. A `delivered` event without a proof-of-delivery file goes to `needs_exception_review`; a signed delivery is recorded normally. The service writes that decision as a structured log and can search it by shipment or event ID.

Infrai supplies ingestion and search behind a single `INFRAI_API_KEY`. This example uses plain REST calls, so the logging boundary stays small and has no vendor SDK in the domain code.

## Prove the decision first

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest -q
```

The focused test sends shipment `SHP-9` with status `delivered` and no proof file. Expected result: `needs_exception_review`, a `warning` log level, and the shipment ID retained in structured metadata. Run exactly `pytest -q` to verify it without making a network request.

## Run one signed delivery

```bash
export INFRAI_API_KEY="your-key"
python run_delivery_job.py
```

The script models a signed PDF receipt, posts one entry to `POST /v1/logs/ingest`, then searches with `GET /v1/logs/search`. Its successful result contains `recorded` and the search data for the same event ID. The event UUID is also the stable idempotency key, so retrying the write identifies the same business event.

To expose the typed request model as a service:

```bash
uvicorn shipment_service:app --reload
```

`POST /shipments/events` accepts a shipment status, facility, timestamp, optional proof file reference, and optional exception reason. `GET /shipments/search?shipment_id=SHP-2048` retrieves matching job logs. Ordinary API rejections preserve their 4xx status for the service caller; rate limiting honors `Retry-After` and otherwise uses exponential backoff.

## The decision I would keep

Proof is evidence, not another delivery status. Keeping it as a typed nested model makes the missing-evidence case explicit and keeps file bytes out of logs. The one real gotcha is treating `delivered` as complete before checking the receipt: that hides the exact exception an operations queue needs to find.

The repository stops at one event boundary. A production job can supply its own object storage reference and call the same endpoint for each shipment transition.

## Before you deploy: Shipment Proof Log Search

The code stays simple on purpose — here's what to set up before going live: The details below apply to Shipment Proof Log Search.

**Account & key**

**Shipment Proof Log Search:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.
