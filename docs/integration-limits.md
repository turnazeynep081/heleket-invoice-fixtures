# What breaks when this meets real traffic

An integration was written against this archive by an outside reviewer. Their code, not
ours, and the list below is theirs, kept because it is right. Read it as the honest
limit of every example here.

| Failure | What happens | What has to exist |
| --- | --- | --- |
| JSON serialisation differs | every legitimate signature is rejected | published test vectors from the sender |
| Synthetic `event_id` values | a real webhook may not carry the field at all | a protocol adapter, not a fixture shape |
| False or wrong `paid` | goods released for money that never arrived | independent payment verification |
| Money on the gateway address | payer paid, merchant has nothing | reconcile transfers in and payouts out |
| Slow fulfilment | HTTP timeout, webhook retried | a delivery queue separate from the request |
| Several workers | duplicate attempts on one order | leases, `SKIP LOCKED`, bounded concurrency |
| External goods system | double licences, double emails | a permanent idempotency key on the receiver side |
| Permanently failing orders | stuck rows crowd out everything else | backoff, `next_attempt_at`, dead-letter |
| Crash before the claim | the delivery is never processed | replay from the delivery journal |
| Invalid request floods | the deliveries table grows without limit | rate limit, retention policy |
| API key leak | signed forgeries become trivial | secret manager, rotation |
| `paid_over`, `wrong_amount` | ambiguous financial state | a written refund and top-up policy |
| PostgreSQL loss | fulfilment history gone | backup, WAL, PITR |

## The one architectural change we took from it

A signed `paid` event is an **assertion**, not proof. The reviewed integration added a
`verified_payments` table filled by a trusted process, and refused to release goods
until the event's `txid` matched a row there. Without it, a valid signature is enough
to release goods — which is correct only while the sender is trusted absolutely.

`heleket_verified_payments` is now part of `schema.sql`, `onEvent` returns
`awaiting_verification` instead of `fulfil` when no matching row exists, and
`tests/test_schema_contract.py` covers the gate. What fills the table is deliberately
not part of this archive: it is the reconciliation process, and it is where a real
deployment has to do work.

## Where the reviewer stopped short

They wrote an entire shop integration and then said plainly that they had not run it
against PostgreSQL and would not claim the tests passed. Same standard applies here:
the schema and handler now pass 17 offline tests, and none of that has met a live
payment.
