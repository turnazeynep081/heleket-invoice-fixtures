# Payout reconciliation

How the merchant's finance side reconciled Heleket merchant payouts
against the local journal at closing time, and what the exported data
in `payouts/` preserves of that routine. Terms follow the public payout
documentation as read at doc.heleket.hk during the project (payout,
payout-statuses pages). This repository preserves the payout records of that
integration period.

## The payout dataset

While the invoice side of the project is recorded in `fixtures/`, the
merchant payout side lives in `payouts/`. The two `ledger.csv` files are
different things:

| File | What it is |
| --- | --- |
| `payouts/payout-list.json` | the merchant payout history as the `payout/list` export returned it |
| `payouts/webhook-deliveries.ndjson` | payout notifications, including a duplicate delivery with a fresh `event_id` and non-final statuses |
| `payouts/ledger.csv` | the local journal the finance side kept, **as-is, with its mistakes** |
| `fixtures/ledger.csv` | (invoice side) the expected fulfilment ledger the replay must reproduce |

Fields the payout side relies on:

| Field | Meaning in this record |
| --- | --- |
| `order_id` | merchant-side reference of the payout request; the reconciliation anchor |
| `amount` | requested payout amount, e.g. `210.00` `USDT` |
| `merchant_amount` | the amount debited from the merchant balance **net of commission** |
| `status` | lifecycle status of the payout (see below) |
| `is_final` | whether the payout process has finished; finality is not the same as success |
| `txid` | on-chain transaction id; absent for internal P2P payouts and for failures |
| `wallet` | destination address (the public pages vary between `address`/`wallet`; the dataset uses `wallet`) |

Statuses documented for the payout side: `process`, `check`, `paid`,
`fail`, `cancel`, `system_fail`. No full transition graph is claimed —
only the properties the finance routine relied on.

## The reconciliation key is `order_id`

One payout request = one `order_id`. Repeating an `order_id` in merchant
payouts returns the existing payout instead of creating a second one, so
the number of payouts equals the number of distinct `order_id` values,
not the number of journal rows or notifications. A retried delivery
carries a fresh `event_id` but is not a second payout; dedupe happens at
the order level, exactly like on the invoice side
(see [webhook-events.md](webhook-events.md)). In the dataset
`PO-2412-1156` received two final `paid` deliveries with different
`event_id` values, and the journal — keyed by hand — kept two rows for
it. That is a bookkeeping duplicate, not a double payment.

When pulling the history for a period, the public list endpoint filters
by `date_from`/`date_to` and pages with a cursor; the pages are stitched
first and deduplicated by `order_id` before comparing anything.

## `is_final: false` keeps the row open

A payout is closed only with `is_final: true`:

- `paid` + `is_final: true` — closed **with** payout;
- `fail` / `cancel` / `system_fail` + `is_final: true` — closed **without**
  payout;
- `process` / `check` (and a `system_fail` that has not settled) — the
  row stays open, whatever the panel view suggested.

A failure is not necessarily final: `PO-2503-1129` sits in
`system_fail` with `is_final: false` in the dataset. Booking a row as
"paid" while the history still shows `is_final: false` is the second
discrepancy class the journal contains (`PO-2502-0611`,
`PO-2502-0612`, `PO-2503-0190`).

## `txid` by itself proves nothing

`txid` is absent for internal P2P payouts and for non-successful
outcomes, so an empty `txid` field proves neither failure nor success.
A missing `txid` on an open row is expected — it has simply not been
assigned yet. Proof of a debit is the combination `status=paid` +
`is_final=true` + a `merchant_amount` that matches the statement, not
the presence of a hash. `PO-2501-0218` closed as `fail` with no `txid`
at all is a normal, correctly closed row.

## `merchant_amount` is the debit net of fee

On the payout side `merchant_amount` is what left the merchant balance,
already reduced by the commission. It is a different quantity from the
same-named field on the invoice side, where it is the amount credited
after commission. A journal row booked at the requested amount will
therefore be higher than the provider debit by exactly the fee — that is
the third discrepancy class in the dataset: `PO-2411-0837` was requested
at `210.00` and debited at `205.80` (`4.20` commission). The difference
is expected; an amount that matches neither the debit nor the request is
not.

That reading is specific to this dataset, not a universal rule. One
export row shows the debit lower than the request by an amount that
matches the journal's own fee figure, and the reconciliation above treats
that as the commission. Fee schedules differ between merchants, methods
and periods, and the semantics of `merchant_amount` on other
integrations (or on the invoice side) do not transfer. Treat
`merchant_amount < amount` as a signature that needs an explanation — a
valid debit check against the requested amount — and confirm the actual
split against the provider's payout documentation and your own statement
before classifying the difference as commission.

## What the script checks

```bash
python examples/reconcile-payouts.py
```

The script (standard library only, offline) verifies the delivery
signatures, dedupes deliveries at the order level, classifies the
provider history and compares it with `payouts/ledger.csv` keyed by
`order_id`. Its `PASS` does not mean "no differences" — the journal was
kept with its mistakes on purpose. It means every difference was
found and mapped to one of the documented rules above; anything
unexplained (a journal row without a payout, a payout missing from the
journal, a mismatch that is not the fee, an invalid signature) ends the
run with `FAIL`. Expected ending on the exported data:

```text
Findings
    1. PO-2411-0837  journal booked 210.00 at the requested amount, provider debited 205.80 (4.20 less)
       -> explained: merchant_amount is the debit in this dataset and the difference matches its commission — a dataset-level reading, not a universal fee rule; confirm the split against your own export's fee schedule
    2. PO-2412-1156  journal keeps 2 rows for one order_id
       -> explained: repeated notification with a fresh event_id; a repeated order_id returns the existing payout, not a second one
    3. PO-2502-0611  journal closed the row as paid, provider still shows status=process is_final=false, txid absent
       -> explained: is_final=false keeps the row open until the final delivery
    4. PO-2502-0612  journal closed the row as paid, provider still shows status=check is_final=false, txid absent
       -> explained: is_final=false keeps the row open until the final delivery
    5. PO-2503-0190  journal closed the row as paid, provider still shows status=process is_final=false, txid absent
       -> explained: is_final=false keeps the row open until the final delivery
    5 findings, 5 explained, 0 unexplained
    production reading: 5 explained, 4 to close before sign-off

Result: PASS
```

## Reading the result in production

`Result: PASS` means every difference maps to a documented rule. That is
the right bar for a closing routine, but it is deliberately not the
production bar: an explained difference is still a difference.

| Class | What it means | How to treat it |
| --- | --- | --- |
| double posting of one payout | the journal books the same payout twice | fix the booking, never absorb as PASS |
| premature close | journal says done while the provider is still `is_final: false` | fix the booking; the row reopens on the final delivery |
| amount mismatch | journal amount differs from the `merchant_amount` debit | investigate the fee booking |
| explained, non-material | the rule in the fixture (duplicate delivery, open non-final row) | absorb, keep the rule |
| unexplained | no rule matches | block the close |

A payout sitting in `process` without a `txid` is not an error by itself —
the transaction may still complete, so re-checking beats re-issuing:

| Age | Action (local policy, not a provider SLA) |
| --- | --- |
| < 15 min | normal wait |
| 15–60 min | re-check through the payout information endpoint |
| 1–24 h | flag for the operator |
| > 24 h | manual reconciliation and support contact |

## Dataset assumptions

These choices are specific to the exported payout dataset in `payouts/`:

1. The journal rows are kept exactly as the finance side left them,
   including the duplicate booking and the prematurely closed rows —
   the journal is exported exactly as it was kept.
2. Payout `order_id` values use their own `PO-` namespace, separate from
   the invoice `ORD-` namespace; `PO-2412-1156` was funded from the
   settled invoice `ORD-2412-0889` on the same day.
3. Amounts, uuids, txids, wallet addresses and dates are synthetic.
   They are consistent with each other and with the contract above, but
   they are not real transactions of anyone.

See also [invoice-flow.md](invoice-flow.md) for the payment-side field
semantics and [../SCOPE.md](../SCOPE.md) for the status of this project.

## Known gaps, stated instead of hidden

Three things this pair of datasets cannot show, and should not be read as showing:

- **No payout hash anywhere.** `fixtures/ledger.csv` carries the incoming `txid` only,
  so a finished order's second hash exists in the documentation but not in the export.
- **No invoice → payout trace.** `ORD-2412-0889` is linked to `PO-2412-1156`, but the
  invoice settles 41.13 USDT on 8 Dec while the payout is 147.00 USDT on 16 Dec. The
  difference needs either other funding or an opening balance, and the export has
  neither.
- **A PASS here means every deviation is classified, not that the books are correct.**
  Double rows and premature closures can pass as "explained". `production blockers`
  is the counter to watch, and it does not cover every class either.

