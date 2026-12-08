# Rahhal booking and payment sandbox

See the [Arabic demo and defense walkthrough](../docs/payment_architecture_ar.md).

DEPI flight team local demonstration. Arabic/English UI at http://localhost:8090.
Python 3.12, PostgreSQL 14, Kafka and the pinned packages in requirements.txt are
provided by the existing Compose streaming image; no frontend build is needed.

## Setup and run

From the repository root, generate local secrets once (existing files are never overwritten):

```powershell
.\.venv\Scripts\python.exe depi_flight_pipeline/booking_portal/setup_sandbox.py
```

The ignored `booking_portal/.env` contains a random `PORTAL_CASHIER_KEY` and
`PAYMENT_WEBHOOK_SECRET`. Open it locally for the cashier key; never commit or
share it. Environment settings override that file. Missing secrets disable
cashier login/card simulation. From `depi_flight_pipeline/airflow` on an existing stack:

```powershell
docker compose up -d --no-build --no-deps booking-portal
docker compose restart booking-portal
```

The existing container mounts this code read-only and publishes only localhost.
For an HTTPS reverse proxy, set `PORTAL_PUBLIC_HOST` to its exact public Host
header (hostname, plus port only if nonstandard) and `PORTAL_COOKIE_SECURE=1`.
The default continues to allow only the loopback hosts; arbitrary hostnames and
suffix matches are rejected. The [Azure demo override](../deployment/azure/README.md)
sets this value from the explicitly configured VM DNS name.
For a fresh full stack use [the component setup](../README.md) and
[Talend setup](../talend/README.md). To open the UI use
`scripts/open_booking_portal.ps1` from the component root.

## Payment demo

1. Select a synthetic flight, passenger and Economy (1500 EGP) or Business (3200 EGP).
2. Card opens a **custom sandbox checkout**, without card number/CVV fields.
   Simulate success or failure; no Visa/Mastercard network, real provider account,
   bank authorization, settlement or money movement is connected.
3. Cash reserves a Pending booking. Open Cashier, sign in with the local key,
   choose the booking and enter an 8–64 character unique demo receipt reference
   (letters, digits, `_`, `-`). Only a cashier can mark cash collected.
4. Reservations expire after 15 minutes. A failed card attempt can be retried
   before the deadline. Confirmation requires matching server-priced payment.
5. Cancel a paid booking: it becomes Cancelled / RefundPending. Cashier can mark
   the refund complete in this simulation. This never initiates a bank refund.

Bookings are scoped to an eight-hour guest session. Losing/clearing the cookie
or session expiry loses access to that guest's bookings; there is no account
recovery. Legacy bookings are retained but have no guest owner and are hidden
from guest lists. Cashier credentials are shared for this local demo, with a
one-hour cashier role; production needs individual identities and permissions.

## Transaction and security design

- PostgreSQL transactions save booking, payment state, audit and outbox together.
  Inventory row locks prevent concurrent overselling (100 active bookings/flight).
- Booking request UUID + normalized selections are idempotent. Client fares,
  card fields and unexpected JSON fields are rejected. Amounts come from the
  saved fare and use integer EGP piastres (`150000` = 1500 EGP).
- Payment notifications use our sandbox HMAC-SHA256 protocol over
  `timestamp + '.' + raw_body`, a five-minute freshness window and constant-time
  comparison. Event UUID receipts and row/advisory locks prevent replay from
  repeating state changes. Same UUID with changed payload is rejected.
- Cookies are HttpOnly/SameSite=Strict; database stores the cookie token hash.
  Mutations require a session, CSRF token, JSON/custom header and matching Origin
  when present. Guest ownership and cashier permissions are enforced server-side.
  Credential/CSRF rotation occurs on cashier login/logout.
- SQL parameters, Host allowlist, CSP, frame protection, request-size/time limits
  and bounded per-process rate limits apply. No PAN/CVV, session token or cashier
  secret is emitted to Kafka. Secrets stay out of client JavaScript.
- Late success never resurrects a cancelled/expired reservation; it enters
  RefundPending for reconciliation. Audit records are append-only in application
  logic, not tamper-proof against a database administrator.
- Outbox ACK failure is retried. Crash after ACK can replay an event: delivery is
  at least once. Analytics reduces latest booking state; no global exactly-once
  or production security/PCI compliance claim is made.

This remains a localhost HTTP demonstration. Production requires a real hosted
provider checkout/tokenization, the provider's verified SDK/webhook protocol,
HTTPS (`PORTAL_COOKIE_SECURE=1` only behind working HTTPS), individual staff auth,
least-privilege DB roles, managed secrets, distributed limits, monitoring and
operational reconciliation. The current HMAC format is not a Stripe integration.
Design references: [OWASP payment integration](https://cheatsheetseries.owasp.org/cheatsheets/Third_Party_Payment_Gateway_Integration_Cheat_Sheet.html),
[OWASP webhooks](https://cheatsheetseries.owasp.org/cheatsheets/Webhook_Security_Cheat_Sheet.html),
[Stripe webhook verification](https://docs.stripe.com/webhooks).

## API contract

GET `/api/session` creates/returns the guest session cookie and `csrf_token`.
GET `/api/catalog` returns synthetic references (Card=1, Cash=2).
POST mutations require `Content-Type: application/json`, `X-Portal-Request: 1`,
`X-CSRF-Token` from that session and its cookie. Book/collect also require a UUID
`Idempotency-Key`. Booking IDs are JSON strings to preserve bigint precision.

```json
{"flight_id":1001,"passenger_id":5001,"ticket_id":9001,"payment_id":1}
```

| Route | Body / result |
|---|---|
| POST `/api/bookings` | Example above; 201 new / 200 retry, Pending booking |
| GET `/api/bookings`, `/api/summary` | Current guest, latest 200 list / all guest summary |
| POST `/api/bookings/{id}/checkout` | `{}`; saved amount, payment UUID, local checkout URL |
| GET `/api/payments/{uuid}` | Owned payment state |
| POST `/api/payments/{uuid}/simulate` | `{"outcome":"Paid"}` or `Failed`; sandbox only |
| POST `/api/bookings/{id}/cancel` | `{}`; cancellation and refund state |
| POST `/api/cashier/login` | `{"key":"local secret"}`; rotates cookie and CSRF |
| POST `/api/cashier/logout` | `{}`; rotates cookie and CSRF |
| GET `/api/cashier/bookings` | Cash collections and pending refunds, at most 200 |
| POST `/api/cashier/bookings/{id}/collect` | `{"receipt_reference":"DEMO_0001","amount_minor":150000}` |
| POST `/api/cashier/payments/{uuid}/refund` | `{}`; simulated refund completion |
| GET `/api/health` | Database and Kafka connection readiness |

POST `/api/payments/webhook` is the signed server-to-server sandbox exception to
browser CSRF. Headers: `X-Payment-Timestamp` (Unix seconds),
`X-Payment-Signature` (hex HMAC). Exact JSON fields: `event_id`, `payment_id`
(UUIDs), `amount_minor` (integer), `currency` (`EGP`), `outcome` (`Paid`/`Failed`).
Never expose the signing secret to browsers. `simulate` exists solely for the
explicit local demo and is not proof of a genuine payment authorization.

## Big Data and analytics

```mermaid
flowchart LR
    UI[Guest / Cashier] --> API[Booking + Payment API]
    API --> PG[PostgreSQL transaction + outbox]
    PG --> Kafka[Kafka ACK and retry]
    Kafka --> Stream[Spark Structured Streaming]
    Stream --> Lake[HDFS Parquet / Hive]
    Lake --> Mart[Spark latest booking + payment state]
    Mart --> Serve[PostgreSQL analytics / bounded CSV]
    Serve --> BI[Power BI refresh]
    Scale[Spark synthetic payment lifecycle generator] --> Bronze[HDFS Bronze]
    Bronze --> Silver[Latest state / Silver]
    Silver --> Gold[Daily payment aggregates / Gold]
    Gold --> CSV[Bounded payment_gold.csv for Power BI]
```

Events retain contract_version=2 and add `payment_state`, `payment_method`,
`payment_mode` to raw payload, preserving the streaming checkpoint schema.
The mart exposes payment state/method/mode and counts collected fares only for
Confirmed/Paid transactions. Old events without payment fields retain legacy
Card semantics; the seed reconciliation remains 4700 EGP. Cash Paid now counts.
Amounts are **simulated**, including the existing collected-amount BI measure.
Static dim_payment is a reference-method dimension; transaction payment_state
in fact_booking is the authoritative state for new transactions.

Kafka Published is not a refreshed dashboard. Run
`scripts/refresh_flight_analytics.ps1`, wait for PASS, then Refresh Power BI.
For payment scale commands/evidence/BI import see
[Payment Big Data](../docs/payment_big_data.md). The million-row benchmark is
separate from local inventory and does not flood the booking API or Kafka.

## Validation

From `airflow/`:

```powershell
docker compose exec -T booking-portal python /opt/portal/test_portal.py
```

13 integration tests create/drop an isolated `portal_test_<UUID>` database.
They cover atomic rollback, concurrent capacity, duplicate payment delivery,
HMAC/freshness/amount/currency tampering, cross-owner access, CSRF/cashier roles,
HTTP checkout, cash receipts, expiry, failure/retry, cancellation/refund and
Kafka failure/retry (mocked broker). They never truncate user bookings.

A separate live local smoke creates two synthetic bookings and uses real Kafka
ACKs (run deliberately; it leaves demo records for analytics):

```powershell
docker compose exec -T booking-portal python /opt/portal/smoke_payments.py
```

After mart refresh, use its printed IDs with `validate_analytics.py --confirmed
<card_id> --cancelled <cash_id>`. This validates persisted fare and collected
metrics independently; it does not verify a Power BI Desktop refresh or a bank.

## International catalog

The portal merges [synthetic global references](../docs/global_bookings.md): 108 route patterns, origin-local clocks, distance-band server-owned EGP fares and departure/country/destination filters.
