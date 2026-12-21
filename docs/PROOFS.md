# Kernel contract for the HBR simulation

**Python reference · Rattle unchecked**. Phase 1 runs Python only. No Rattle source, compiler, proof, comparison or mutation run is claimed. Each target below is unchecked.

Orders use whole shares and prices in integer cents. The gateway supplies positive quantities and limits, distinct counterparties, an eligible pair of opposite sides and funded reservations. For a bounded implementation, all inputs, products, updated balances and remainders must fit its declared integer domains. Defining and enforcing those bounds remains open.

## P1 · One fill

Given positive resting and incoming quantities r and i, return f = min(r, i). The new quantities r − f and i − f are nonnegative. At least one is zero. Adding f back to each remainder restores its respective input. In command c3 the seller has 3 left and B requests 7, so f = 3.

## P2 · One settlement

The execution price p is the resting limit, no higher than the buyer's limit L and no lower than the seller's limit. The buyer holds at least f × L cents. The seller holds at least f shares. Return these signed changes, leaving all other fields unchanged.

| Party | Free cash | Held cash | Free shares | Held shares |
| --- | ---: | ---: | ---: | ---: |
| Buyer | +f × (L − p) | −f × L | +f | 0 |
| Seller | +f × p | 0 | 0 | −f |

The resulting balances must be nonnegative. Cash changes sum to zero, as do share changes. For c3, B reserves 70,700 cents before the fill, spends 30,000 cents, recovers 300 cents in price improvement and keeps 40,400 cents held. B receives exactly three shares.

## P3 · Priority and P4 · Release

For two eligible offers to a buyer, choose the lower price. For two eligible bids to a seller, choose the higher price. Break ties by earlier arrival. For an authorised cancellation of an open quantity q, move q × L cents for a bid or q shares for an ask from held to free and zero the remainder. A closed order releases nothing.

## Evidence boundary

Only P1 and P2 have methods in the current injected Python kernel. Python book code handles eligibility, priority and cancellation. The golden API test exercises the two fills and release. A generated test checks the two settlement rows. Runtime reconciliation checks aggregate cash, aggregate shares and nonnegative accounts before committing. These checks leave general correctness, overflow safety, event delivery and UI correctness unproved.
