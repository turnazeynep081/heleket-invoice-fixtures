# Invoice lifecycle dataset — v1.0.0

Synthetic fixtures describing one order's path through an invoice flow. **Nothing
here is on-chain evidence**: identifiers, addresses, hashes and timestamps are
invented to exercise states, not to document real payments.

Cite a record like this:

> Heleket Invoice Archive. USDT invoice lifecycle, v1.0.0, synthetic fixtures,
> case S05 (replay of S02). https://github.com/turnazeynep081/heleket-invoice-fixtures

## What this dataset is

- Twelve records across six states, ten unique orders — two are deliberate
  replays of an earlier record with the same reference and incoming hash.
- Fields: `id`, `state`, `amount_usdt`, `reference`, `created`, `expires`,
  `incoming_txid`, `sender`, `payout_txid`, `decision`, `note`.
- Validation: `schema.json` (JSON Schema Draft 2020-12). The dataset validates
  against it.

## What this dataset is not

- Not a price list: amounts are a variation set.
- Not on-chain proof: hashes are synthetic, `0x`-padded 32-byte strings.
- Not a payment guarantee: no confirmed incoming+payout pair exists for the
  archive itself yet.

## State map

| State | Records | Expected decision |
|---|---|---|
| created | S01, S07 | waiting |
| paid | S02, S08 | credited |
| expired | S03, S09 | closed_unpaid |
| underpaid | S04, S10 | partially_credited |
| duplicate-credit | S05, S11 | rejected |
| paid-no-payout | S06, S12 | unresolved |

## The two traps, encoded

- **S05 / S11 — double credit.** The same `incoming_txid` re-presented against
  another order. A consumer that credits on amount+address alone accepts it;
  one that keeps txid uniqueness rejects it. That is the point of the pair.
- **S06 / S12 — confirmed but not paid out.** Incoming is clean, `payout_txid`
  is null. Any reconciliation that only sums totals passes; one that matches
  keys flags it.
