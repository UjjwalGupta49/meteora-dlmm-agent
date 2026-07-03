---
name: jupiter-swap
description: Jupiter Ultra Swap execution skill for Solana swap operations, including swaps needed for Meteora LP entry, rebalance, and exit flows. Use when users ask to get swap orders/quotes, sign Jupiter-provided transactions, execute orders through `/ultra/v1/execute`, poll transaction status safely, or troubleshoot order/execute failures.
---

# Jupiter Swap

Use this skill to run a reliable Jupiter Ultra Swap flow: `order -> sign -> execute -> verify`.
Treat this as the swap execution layer used by higher-level LP strategy tasks.

## Core Execution Contract

1. Request an order from `GET /ultra/v1/order`.
2. Validate that the response includes both `transaction` and `requestId`.
3. Deserialize and sign the returned transaction with the taker wallet.
4. Execute through `POST /ultra/v1/execute` with the signed transaction and request ID.
5. Verify status and transaction signature; retry polling safely when needed.

Never skip validation between steps.

## Mandatory Workflow

### 1) Preflight

1. Confirm token mints (`inputMint`, `outputMint`) and exact raw amount units.
2. Confirm the user wallet (`taker`) is available for signing.
3. Confirm API key availability for authenticated Jupiter requests.

### 2) Get Order

1. Read [references/get-order.md](references/get-order.md) before building the request.
2. Send order request with required parameters:
   - `inputMint`
   - `outputMint`
   - `amount` (native units, before decimals)
   - `taker` (required for signable transaction output)
3. Include optional referral fields only when explicitly needed:
   - `referralAccount`
   - `referralFee`
4. Validate response:
   - `transaction` exists and is non-empty.
   - `requestId` exists and is non-empty.

If `transaction` is missing, re-check `taker` first.

### 3) Sign Transaction

1. Read [references/execute-order.md](references/execute-order.md) signing section.
2. Use Solana `web3.js@1` transaction flow:
   - base64 decode `orderResponse.transaction`
   - deserialize as `VersionedTransaction`
   - sign with taker keypair
   - re-serialize and base64 encode as `signedTransaction`
3. Keep `requestId` bound to the same signed transaction from the same order response.

Do not mix `requestId` values across separate quote/order responses.

### 4) Execute Order

1. POST to `https://api.jup.ag/ultra/v1/execute`.
2. Send JSON body:
   - `signedTransaction`
   - `requestId`
3. Capture response fields for decisioning:
   - `status`
   - `signature`

### 5) Verify and Poll

1. If `status` is success, return final result and explorer link (`solscan`) using `signature`.
2. If pending/uncertain/error with potential submission ambiguity, poll by re-submitting the exact same:
   - `signedTransaction`
   - `requestId`
3. Continue polling for up to 2 minutes as documented.
4. If still unresolved after polling window, treat as expired/failed and restart from a fresh order.

The same payload is idempotent for status polling and should not double execute.

## Safety and Reliability Rules

1. Never expose private keys in logs or output.
2. Prefer CLI or secure key management over plain `.env` secrets in production.
3. Fail closed on missing `transaction` or `requestId`.
4. Do not mutate transaction bytes between sign and execute.
5. Do not re-sign with a different wallet for the same request ID.
6. Return explicit failure reason and next action when execution fails.

## Output Contract

Return these sections in operational answers:

1. Inputs used (`inputMint`, `outputMint`, `amount`, `taker` presence).
2. Order result check (`transaction`, `requestId` validation).
3. Execution status (`status`, `signature`).
4. Retry/poll decision (and whether idempotent resend was used).
5. Next action (`complete`, `re-poll`, or `re-quote`).

## Reference Loading Strategy

Load only what is needed:

1. Open [references/get-order.md](references/get-order.md) for request fields and order response semantics.
2. Open [references/execute-order.md](references/execute-order.md) for signing, execute payload, and polling behavior.
3. Avoid external docs unless the task explicitly requires additional Jupiter endpoints.

## Reference Index

- [references/get-order.md](references/get-order.md): Ultra Swap order creation, required params, response essentials (`transaction`, `requestId`), and order preconditions.
- [references/execute-order.md](references/execute-order.md): Transaction signing workflow, execute request contract, status polling/retry behavior, and response handling.
