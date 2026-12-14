# Invoice replay fixtures — offline tests for payment logic

![Data](https://img.shields.io/badge/data-synthetic-blue) ![Mode](https://img.shields.io/badge/mode-offline-informational) ![Purpose](https://img.shields.io/badge/purpose-testing-lightgrey)

Test invoice lifecycle, duplicate webhook delivery and payout reconciliation
**without a wallet, a network call or a real payment**. Everything here is
synthetic: identifiers, amounts, transaction hashes, addresses, ledger rows.

Extracted from a retired integration archive
([heleket-invoice-archive](https://github.com/turnazeynep081/heleket-invoice-archive));
this repository carries the parts that make sense on their own.

## Scope first

- **Offline only.** No signing, no wallet connection, no live links, no fund
  movement. If a script here needs the internet, that is a bug.
- **Fixtures are synthetic.** They describe shapes and edge cases, not real
  transactions. Do not quote them as on-chain proof.
- **Not a reference implementation.** The archive documents one integration's
  behaviour; treat it as a test subject, not as a spec to copy.

## What is inside

| Path | What it gives you |
|---|---|
| `fixtures/invoices.json` | invoice records across the amount edges and expiry states |
| `fixtures/webhook-events.ndjson` | deliveries including exact duplicates and reserialised bodies |
| `fixtures/ledger.csv` | sample ledger with intentional discrepancies |
| `examples/replay-events.py` | string-aware NDJSON reader, emits `(event, raw)` pairs |
| `examples/reconcile-payouts.py` | ledger vs payouts, prints mismatches, exits non-zero |
| `examples/handler.ts` | idempotent handler sketch: claim, process, done, resume |
| `docs/schema.sql` | worker schema with attempts and last_error, for crash tests |
| `dataset/` | machine-readable lifecycle: 12 cases, schema, acceptance rubric |
| `tests/` | 17 stdlib tests: replay determinism, guards, schema contract |

## Run it

```bash
python -m unittest discover -s tests -q
python examples/replay-events.py fixtures/webhook-events.ndjson
python examples/reconcile-payouts.py fixtures/ledger.csv payouts/payout-list.json
```

The tests and both scripts are standard library only. Nothing to install.

## The three scenarios worth stealing

1. **Duplicate delivery.** The same event arrives twice — once escaped, once
   reserialised. Hash the raw body, dedupe on it, and prove the handler is
   idempotent rather than hoping.
2. **Confirmed payment, missing payout.** The incoming side is `paid`, the
   payout side has no row. A reconciliation that only sums totals passes;
   one that matches keys does not.
3. **Crash between claim and done.** `attempts` and `last_error` exist so a
   resumed worker can tell "never seen" from "seen twice".

## Limits, stated

- Amount edges in the fixtures are a *variation set*, not a price list.
- Fixture expiries are shorter than a live invoice so the states are reachable
  in a test run.
- The sample ledger is small on purpose; it demonstrates the check, not load.

## Licence

MIT, see `LICENSE`.
