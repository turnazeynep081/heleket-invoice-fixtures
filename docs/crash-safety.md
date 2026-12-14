# What survives a crash, and what does not

The honest answer for this handler is narrow: the *delivery history* survives, the *claim* survives, and the goods still have to be re-driven by a worker. An earlier version of this page said a crash after the event write was recoverable without saying what did the recovery — that was an overclaim, and this page replaces it.

## The order of writes

1. `heleket_webhook_events` row — every delivery that parses and carries a valid signature, written before any fulfilment decision. A delivery with a bad signature is skipped before the write, so it leaves no row; it is the sender's job to retry it.
2. `heleket_fulfilment` row in state `claimed` — the order-level claim, `on conflict do nothing`.
3. goods out.
4. `heleket_fulfilment.state = 'done'`, `fulfilled_at` set.

A crash between 1 and 2 loses nothing: the next delivery re-enters with the same order and claims it.

A crash between 2 and 4 is the interesting case. The claim already exists, so a redelivered event finds `on conflict do nothing` and returns `skip` — without the worker resuming, the order sits claimed and undelivered forever. That is precisely the failure the unmodified handler had.

## The resume path

```sql
select order_id, claimed_at from heleket_fulfilment
where state = 'claimed' and claimed_at < ?;
```

`stuckFulfilments()` in `examples/handler.ts` runs that query. A worker calls it on start with a wall-clock cutoff, gets the orders claimed before the crash, and re-drives each one from its `heleket_webhook_events` row before it accepts new traffic. `markDelivered()` closes them.

This is a resume list, not an outbox: the payload for the re-drive comes from the delivery history, and the goods path has to be idempotent on its own side as well. A real outbox table would carry the payload and a retry counter — that is what a production build adds and what this archive does not have.

## Why a deterministic replay is not crash safety

`examples/replay-events.py` rebuilds the ledger from the fixtures in a fixed order in one process. It proves the decision function and the ledger shape. It cannot prove what happens when the process dies at step 3 — nothing in a single-process replay ever dies.

## Reading the states

| State | Meaning | Action |
| --- | --- | --- |
| no row | never claimed | deliver on the next final paid event |
| `claimed` | claimed, outcome unknown | resume: deliver, then mark done |
| `done` | delivered | skip further deliveries for the order |

A `claimed` row older than the cutoff on a healthy worker is a warning sign in itself: it means a worker died mid-delivery, or the goods path hung.
