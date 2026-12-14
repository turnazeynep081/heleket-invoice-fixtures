# Duplicate webhook walkthrough

An event-by-event breakdown of the duplicate delivery recorded in the
dataset for `ORD-2411-0317`: what the staging flow received, what the
worker did with each delivery, and why the order ended up fulfilled
more than once under the 2024 dedupe. Everything below is reproduced
offline by `python examples/replay-events.py` against
`fixtures/webhook-events.ndjson`.

## The five deliveries for ORD-2411-0317

`fixtures/webhook-events.ndjson` carries five deliveries for this
order, listed in delivery order. The replay verdicts are the lines the
script prints for them:

| # | `event_id` | Delivered at | `payment_status` | `is_final` | Replay verdict |
| --- | --- | --- | --- | --- | --- |
| 1 | `whe-2411-0317-a1` | 2024-11-17T10:04:11Z | `process` | false | recorded, no fulfilment |
| 2 | `whe-2411-0317-b2` | 2024-11-17T10:05:02Z | `check` | false | recorded, no fulfilment |
| 3 | `whe-2411-0317-c3` | 2024-11-17T10:06:47Z | `paid` | true | fulfilled |
| 4 | `whe-2411-0317-c3` | 2024-11-17T10:07:03Z | `paid` | true | skipped: same `event_id`, resend |
| 5 | `whe-2411-0317-d4` | 2024-11-17T10:07:41Z | `paid` | true | skipped: order already fulfilled |

- **#1 (`process`, `is_final: false`).** The invoice moved to
  `process`; the payload has no `txid` yet and nothing to fulfil. The
  worker recorded the delivery.
- **#2 (`check`, `is_final: false`).** The payment is being confirmed
  on-chain; a `txid` is already present in the payload, but `check`
  carries `is_final: false`, so per the status semantics in
  [invoice-flow.md](invoice-flow.md) no fulfilment happens on it.
- **#3 (first `paid`, `is_final: true`).** Success condition met
  (`payment_status == "paid"` and `is_final: true`): the worker
  fulfilled the order and appended the ledger row with `txid` and
  `merchant_amount` (`14.55 USDT`).
- **#4 (resend of #3).** Same `event_id`, delivered 16 seconds later
  after a missing ack. This is the plain-resend case the event-id
  dedupe was built for: the `event_id` was already seen, delivery
  skipped.
- **#5 (concurrent duplicate).** Same final state, same `txid`, but a
  **fresh `event_id`** (`whe-2411-0317-d4`), delivered 54 seconds
  after #3. The handler had crashed between the claim step and
  fulfilment on the earlier attempt, so the resend machinery emitted a
  new event instead of replaying the old one. Event-id-only dedupe
  passed it, and the digital item was delivered a second time.

## Event-only dedupe vs order-level dedupe

The 2024 worker deduplicated by `event_id` only. That survives #4 but
not #5: a second event with the same final state and a fresh
`event_id` passes the check. `examples/replay-events.py` prints both
outcomes for the same input:

- event-id-only dedupe would fulfil `ORD-2411-0317` 3 times;
- order-level dedupe fulfils it once and skips #4 and #5.

Since version 0.4.0 the fulfilment key is the order level: fulfil on
the first `payment_status == "paid"` with `is_final: true` per
`order_id`, and ignore later deliveries of that state regardless of
their `event_id` (see [webhook-events.md](webhook-events.md),
§ Idempotency, and `examples/handler.ts`).

## Reconciling against the ledger

After processing the deliveries, the replay compares the fulfilment
ledger it computes with `fixtures/ledger.csv` and prints a PASS/FAIL
verdict. On this dataset the order-level outcome is the one recorded
in the ledger — two rows, one per paid order — and the run ends with
`Result: PASS`. Processing the whole dataset from scratch always
reconstructs the same ledger, so losing the in-memory state after a
crash is safe as long as the source events are kept.

See [webhook-events.md](webhook-events.md) for the delivery model and
signature details, [invoice-flow.md](invoice-flow.md) for status
semantics, and [../SCOPE.md](../SCOPE.md) for the status of this
repository.
