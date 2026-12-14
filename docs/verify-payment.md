# Verifying a payment on an archived invoice

`Paid` on the card is a claim. A transaction in the chain is proof. On this build the two are separated by one hop: the payer's money goes to the settlement address, and the merchant's own wallet only sees the release from there. So there are two hashes, not one — the payer's transfer and the payout.

## What to check on the payer's hash

Ask for the transaction hash, open it yourself (not through a link the page gives), and read the **Token Transfers** section, not the contract call header:

| Field | Expected |
| --- | --- |
| Transaction status | `SUCCESS` |
| Confirmations | confirmed, not pending |
| Token contract | `TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t` |
| Network | TRON (TRC-20) |
| To (in Token Transfers) | the settlement address printed on the card |
| Amount | the invoice amount |

Reading `To` in the contract call header is a classic mistake: on an `approve` that header shows the USDT contract, which is not the recipient.

## What the four outcomes mean

| What you see | Reading |
| --- | --- |
| `To` is the settlement address, amount matches, balance moved | payer's side done |
| Only an `approve` exists | permission granted, **nothing has moved yet** |
| Card says paid, no confirmed transfer | not proven |
| Transfer to an address you do not control | money reached a third party, not you |

## The second hash — the payout

The settlement address is the gateway's, so the payer's transfer does not land in the merchant's wallet. A payout from the settlement address to the merchant's address is the step that completes the operation, and it has its own hash:

- check it the same way, with `From` = settlement address and `To` = the merchant's own address;
- record both hashes against the order reference — the payer's hash proves the client paid, the payout hash proves the merchant was paid;
- a finished order has both. One hash alone means the operation is half done.

## Approve, in one line

An allowance is a standing permission with a cap, not a payment. On this build it exists because the archived gateway has no server-side transfer call — it pulls from the payer instead. A payer who does not want any permission can ignore the card's button entirely and send a plain transfer to the same address.

## Clearing a leftover allowance

If the pulled amount was below the cap, the remainder stays. Open the payer's address → **Approvals** in TRONSCAN and set the USDT allowance to 0. One transaction, small fee, no involvement of this site. Disconnecting the wallet beforehand does not do it.
