# Amount edges

> Scope note: the fee rows in the fixtures are variance for the ledger maths - differences between exports - not a published tariff, and the fixture expiry window is shorter than the live build's. Synthetic data throughout; see `operator-answers.md`., late transfers, and a dead site

The card is a view. The invoice is a record. Every case below is about the record, and every one of them is resolved from the chain plus the order reference — never from the card's state.

## A payer withdrawing from an exchange

Two things change and one stays. The approve disappears — an exchange sends from its own hot wallet, so nothing of the payer's is ever delegated. The order reference stops travelling on its own, because exchange withdrawal forms carry only address, amount and network — and a memo field, when the network has one (TRON does not).

What stays is the matching problem: this build has a single settlement address, so an incoming transfer is identified by amount and time, not by a per-invoice address. That is fine for one open invoice and gets thin with several open at once.

Practical consequences:

- exchange fee may be taken from the amount — 1999 arriving on a 2000 invoice is 0.05 %, comfortably inside the band, and settles short; only a fee above 40 USDT on a 2000 invoice reaches `wrong_amount_waiting`;
- the timestamp of the withdrawal request is worth keeping, not just the hash;
- with two invoices open at similar amounts the match is genuinely ambiguous — stagger the amounts or close one first.

## Underpayment

Amounts as measured on 14 Dec 2026: minimum 1 USDT, maximum 50 000. The tolerance is 2 % of the invoice amount and it runs one way. Inside the band the invoice settles at the amount received; below it the invoice stays open as `wrong_amount_waiting` and the same address keeps accepting the remainder.

So: read the hash, count what arrived, and decide.

- inside the band — settle, note the difference, do not ask for it;
- below the band — the remainder goes to the **same** address with the same order reference, and the two transfers are summed by the invoice;
- never open a second invoice for the difference: that produces a second record for one order.

## Overpayment

Credited in full, and the build does not send anything back by itself — there is no refund path in an invoice. The excess sits on the settlement address and needs a manual transfer from whoever controls it.

So: settle the order, then agree the excess with the payer in writing before it is returned. Do not return it out of your own pocket before the incoming transfer is confirmed.

## A transfer after the four-hour mark

The countdown closes the card, not the address. A TRC-20 address has no notion of an invoice and keeps receiving.

Late money is not lost, but it is also not credited automatically: the match against the invoice record is manual. So: keep the hash, compare the sending address with the payer's address from the earlier part of the conversation, and settle once the transfer is identified. Do not ask for a second payment before the first is traced.

## The site is down at 03:00 and the payer already sent

The chain is unaffected; only the view is gone.

| What still works | What is gone |
| --- | --- |
| The address the payer used | The card, the countdown, the status |
| The transfer, fully confirmed | Any auto-match to the invoice |
| The order reference in your own records | — |

To close such a case: find the transfer by the settlement address on a block explorer, match the payer's address and amount against the order, keep both hashes. Nothing about the invoice needs to work for that.

## What the payout step means

Tokens arrive on the settlement address, not on the merchant's wallet, because the gateway holds the settlement side. The release to the merchant's own address is a separate transfer with its own hash. A finished order has two hashes — the payer's and the payout's — and the second is the one that proves the merchant was paid.

That is the single largest structural difference from a plain transfer to your own wallet, and it is worth saying out loud: **the payer's hash proves the client paid, only the payout hash proves you were paid.**

## Two facts the archive does not settle, said plainly

**The expiry length in the exported data is three hours, not four.** Every fixture
invoice runs `created_at` → `expired_at` at exactly 3 h, while the live card counts
down from 4 h. The countdown is a client-side value; store `expired_at` from the
record instead of computing `created_at + 4h`.

**`merchant_amount` is not a constant percentage.** Across the fixtures the deduction
is 2.00 %, 2.00 %, 3.00 % and 3.22 % — so read the recorded value, do not recompute a
rate. On the payer side the invoice carries 0 %, and the archive does not say what the
exporter's commission actually was; both statements are true and neither predicts the
other.
