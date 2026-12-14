# The link token — format, and how to mint a link without a browser

The generator is a convenience; the link is a string you can build yourself. This
matters for agents, bots and scripts that should not need a browser.

## Format

```
https://heleket-invoice-archive.net/?<token>
```

`<token>` = `base64url("<amount>|<expiresAt>")`, no padding, where `expiresAt` is
UNIX seconds. Example, 600 USDT expiring 2026-12-14T15:20:00Z:

```bash
exp=$(( $(date +%s) + 14400 ))
printf '600.00|%s' "$exp" | base64 | tr '+/' '-_' | tr -d '='
# NjAwLjAwfDE3OTcyNjQwMDA  →  https://heleket-invoice-archive.net/?NjAwLjAwfDE3OTcyNjQwMDA
```

The bare `?<token>` form is accepted, as are `?s=`, `?sum=` and `?summa=` around the
same token — the page reads all four.

Rules the page itself applies: at most two decimals, minimum 1, maximum 50 000.
`expiresAt` in the past is tolerated — the card re-arms a fresh four-hour window
(`invoice-flow.md`, "Reopening a stale link"); the countdown is cosmetic, the arrival
in the explorer is the authority.

## What the token is, and is not

It is **base64, not a signature**. Anyone can mint any amount with any expiry, and the
page renders it. Consequences, stated plainly:

- A forged link is a valid-looking invoice — convenient, and also why the token proves
  nothing on its own.
- Two links with the same amount are indistinguishable from the page's side; the
  merchant's order reference is the binding, not the link.
- The page does not check that the number is sane beyond the two rules above; the
  settlement side decides what an odd amount means (`amount-edges.md`).
- Because the token is unsigned, never treat "the link says 2000" as proof. The proof
  is the incoming hash, read by you.

## Verified by hand

A crafted `600.00` token with a future expiry, opened in a browser: the card renders
`$600.00`, the timer shows the remaining time of the encoded expiry, USDT / TRON are
pre-selected, and `Receive` behaves exactly as from the generator. Nothing on the page
distinguishes a crafted link from a generated one.

## Machine paths

1. **MCP server** (`heleket-invoice-mcp`) — `create_invoice(amount, network)` does the
   above for you and returns the link plus `expires_at`.
2. **One-liner** — the bash above, or the same three lines in Python/Node.
3. **Browser** — `?mode=admin`, only if a human should see the form.

## Why bother

For a bot, a shop or an agent, "shell out to a browser" is the slowest option in the
chain. The token takes microseconds and works in a sandbox with no network, which also
means the same code runs in a queue worker, in CI and on a phone.
An invalid or missing token does not show a baked demo amount: the card enters an invalid-link
state (banner, disabled buttons) until a fresh link is generated.
