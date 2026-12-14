# What the wallet is asked to sign, byte for byte

A wallet confirmation screen is not a description, it is a contract call. The first four bytes of the call data are the function selector, and they say what the operation is regardless of what any page writes above it.

| Bytes | Operation | What it does |
| --- | --- | --- |
| `a9059cbb` | `transfer(address,uint256)` | one transfer of that amount, no standing permission |
| `095ea7b3` | `approve(address,uint256)` | grants `spender` the right to pull up to the amount |
| `23b872dd` | `transferFrom(address,address,uint256)` | pulls tokens, used by whoever holds the permission |

On this build the card asks for `095ea7b3` (approve) with `spender` = settlement collector and the amount = invoice amount. The connection step before it is a message signature (`tron_signMessage` / `personal_sign`): no gas, no movement.

## Reading the screen

Before confirming, three values decide the parameters — they validate the approval, not the legitimacy or solvency of the gateway behind it:

1. **Contract** — must be `TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t` (USDT). A different contract with the same symbol is not USDT.
2. **Spender** (called `address` or "approved address" in most wallets) — must equal the settlement address, and that address should be taken from a channel **known before the page was opened**: a page that is itself compromised will happily print the same wrong address in both places.
3. **Amount** — must be the invoice amount, and the screen should not say "unlimited".

## Unlimited against a cap

A cap does not expire by itself: a partially used allowance keeps the remainder until it is fully consumed or revoked.

An unlimited approval is `095ea7b3` with the amount field set to the maximum, so it looks like the same operation with a bigger number — which is why it is easy to wave through. The consequence is not visible on the screen: a cap expires with use, an unlimited approval keeps reaching every USDT the wallet ever receives afterwards.

## What is not on this list

`AccountPermissionUpdateContract` (owner/active key changes) is not part of the documented flow, and the assembled request comes from the server, so it cannot be ruled out from the page alone. Treat it as: not expected, reject it if it appears.

## Verifying after the fact

TRONSCAN → the address → **Approvals** lists every live allowance with spender, token and amount. Setting one back to 0 revokes it in one transaction, and works even when the original page is long gone.
## What the approve does not fix

`approve` binds a spender and a ceiling — it does **not** name the final recipient.
The spender chooses the destination inside the later `transferFrom`, so a capped approval
still leaves one degree of freedom: the pull can go anywhere the spender wants. Three things
close the gap in practice: the spender field is the address printed on the card, the ceiling
equals the invoice amount, and the resulting `transferFrom` is read in the explorer afterwards
with the `To` field checked. Also: the four-hour invoice expiry does not revoke a granted
allowance — it persists until used or reset.
## What the frontend does not check

The approve request itself is built server-side: the frontend hands the wallet a command
payload and does not re-verify the contract, the method selector, the spender or the
allowance amount against the card before asking for the signature. Two checks close that
gap in practice: the wallet screen at signing time (read contract, spender, cap there —
the wallet is the authority), and the resulting Approval transaction read afterwards in
the explorer. A reviewer who wants more than that needs the server transcript, which is
not published.
