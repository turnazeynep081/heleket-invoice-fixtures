# Operator answers — the six questions worth asking

Written to be answered in writing rather than in assurances. Answers describe the
instance as it behaves today; where something is not established, that is what the
answer says.

Questions come from an external reviewer, reproduced in order.

## 1. Can a payer send from a centralised exchange, without connecting a wallet, and how is that payment tied to the invoice?

Yes — the address printed on the card is an ordinary TRC-20 address, an exchange
withdrawal to it settles the invoice like any other transfer. No wallet connection
and no message signature are needed for that path.

Tying it to the invoice is the weak half and worth stating plainly: the address is
one per gateway, not one per invoice, so an incoming transfer is matched by amount,
time and the order reference the merchant keeps. With one open invoice that is
unambiguous. With several open at similar amounts it is not, and the practical fix
is staggering the amounts or keeping one invoice open at a time.

## 2. Which calls does a wallet connection actually produce?

Two, in order, and the second one only if the payer uses the card's button:

1. a message signature — `tron_signMessage` (TRON) or `personal_sign` (EVM). No gas, nothing moves, it proves address ownership.
2. `approve` on the USDT contract — selector `095ea7b3`, `spender` = the settlement address, amount = the invoice amount. Capped, not unlimited.

No `AccountPermissionUpdateContract`, no `transfer` from the page, no seed phrase.
`transferFrom` is executed by the gateway afterwards, within the cap. Selectors and
reading instructions: [transaction-methods.md](transaction-methods.md).

The unsigned request itself is assembled server-side at connect time and shown by
the wallet, not baked into the page — so the page cannot be diffed for it, and the
wallet screen, not the site, is the authority on what is being signed.

## 3. What actually arrives on the merchant's wallet from a 2000 USDT invoice?

In USDT the received amount is 2000.00. Network fees are separate: TRON charges them in TRX, paid by the sending side, so they do not shrink the USDT amount. The invoice carries no gateway fee on the paying side. TRC-20 network fee on a plain transfer is
in the region of 1–3 TRX equivalent, taken by the chain, not by the gateway.

Then the payout: the merchant states an address, the release is a second transfer
from the settlement address, and its TRX fee is on the settlement side. So the short
answer is 2000 USDT in, 2000 USDT out, two hashes and two TRX fees — unless the
sender's exchange deducts its own withdrawal fee from the amount, which is a separate
matter and is the most common source of underpayment. The release therefore matches what *arrived*, not the number printed on the invoice: 2000 in, 2000 out holds only while the exchange does not shave the sum.

Edges: minimum 1, maximum 50 000, tolerance 2 % one way, expiry fixed 4 hours,
underpayment stays open as `wrong_amount_waiting` and can be topped up on the same
invoice, overpayment is credited in full and the excess needs a manual return.
[docs/amount-edges.md](amount-edges.md), [amounts](docs/amount-edges.md).

## 4. Who holds the keys, and when can funds be frozen or documents requested?

The settlement address is the gateway's; its key is held by the operator, single
key, not a multisig — so the answer to "who controls the funds" is one person, not
a custody provider. Nothing about that is verifiable from outside except by the
transfers themselves.

Freezes: two places, neither of them the invoice. An exchange withdrawal can be held
by the sending exchange. A settlement can be held for a source-of-funds check before
the payout, since that is where the money actually sits. For a 2000 USDT single
payment from an exchange, in practice the exchange is the part that asks for
documents; the invoice flow itself never does — there is no account behind it.

## 5. Where are the real hashes, and which of the published code runs live?

Honest state as of 14 December 2026: the fixtures are synthetic, and no real
transaction has been published yet.

What is verifiable today is narrower but exact: the **served document is published
verbatim** in `heleket-invoice-archive-frontend`, and a `sha256` of the file answers
whether the live page is that file — `curl -sS https://heleket-invoice-archive.net/ | sha256sum`.
That fixes the claim "the published code is the running code" for the only part that
touches the payer's wallet.

The split, said out loud:

| Published here | Runs live |
| --- | --- |
| `deploy/index.html` (frontend repo), hash-pinned | yes, byte for byte |
| `examples/replay-events.py`, `reconcile-payouts.py` | no — offline reference over the exported dataset |
| `examples/handler.ts`, `docs/schema.sql` | no — the server-side shape, not the deployed server |


A note on tense, because a careful reader will catch it: the README says the processing
history reaches back to 2024, and this file speaks about the first published pair in
the future tense. Both are true and they are not the same claim — the history predates
the publication of this repository, and what is pending is the publication standard,
not the activity. The pair that will be published is the incoming hash and the payout
hash, tied to the order reference: exactly the two rows a reviewer's table marks as
absent today.

## 6. Why is it free — who pays for the infrastructure?

No billing path exists in this build: there is no plan, no fee configuration and no
account to bill. The instance is kept because it is the reference environment for the
integration work in this repository, and the infrastructure cost is the operator's.

Two consequences worth saying out loud: there is no commercial SLA behind the pages,
and there is no sales funnel — the contact surface is the issue tracker, not a form.
If the build ever carries a fee, this file will say so before the payer meets it.

## Who answers, and where

The issue tracker: <https://github.com/turnazeynep081/heleket-invoice-archive/issues>.
One operator, no company. A dispute is addressed to a person, with the hash and the
reference — not to a legal entity.
