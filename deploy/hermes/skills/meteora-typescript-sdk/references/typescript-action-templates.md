# TypeScript Action Templates

Use these snippets as starting points for ad-hoc scripts.
Reference signatures in `references/source/typescript-sdk/sdk-functions.md` before execution.

## Setup Template

```ts
import DLMM from "@meteora-ag/dlmm";
import BN from "bn.js";
import { Connection, PublicKey } from "@solana/web3.js";

const connection = new Connection(process.env.SOLANA_RPC_URL ?? "https://api.mainnet-beta.solana.com");
const pool = await DLMM.create(connection, new PublicKey("ARwi1S4DaiTG5DX7S4M4ZsrXqpMD1MrTmbu9ue2tpmEq"));
```

## Swap Quote (Read-Only)

```ts
const binArrays = await pool.getBinArrayForSwap(true, 5);
const quote = pool.swapQuote(
  new BN("1000000"),
  true,
  new BN("100"),
  binArrays,
  false,
  2,
);
console.log(JSON.stringify({ outAmount: quote.outAmount?.toString?.() }, null, 2));
```

## User Positions In Pool (Read-Only)

```ts
const user = new PublicKey("11111111111111111111111111111111");
const positions = await pool.getPositionsByUserAndLbPair(user);
console.log(JSON.stringify({ count: positions.userPositions.length }, null, 2));
```

## Build Swap Transaction (No Send)

```ts
const tokenXMint = pool.lbPair.tokenXMint;
const tokenYMint = pool.lbPair.tokenYMint;
const user = new PublicKey("REPLACE_WITH_USER");
const binArrays = await pool.getBinArrayForSwap(true, 5);
const quote = pool.swapQuote(new BN("1000000"), true, new BN("100"), binArrays, false, 2);

const swapTx = await pool.swap({
  inToken: tokenXMint,
  outToken: tokenYMint,
  inAmount: new BN("1000000"),
  minOutAmount: new BN(quote.minOutAmount.toString()),
  lbPair: pool.pubkey,
  user,
  binArraysPubkey: quote.binArraysPubkey,
});

console.log(JSON.stringify({ built: true, instructionCount: swapTx.instructions.length }, null, 2));
```

## Build Liquidity Transaction (No Send)

```ts
import { Keypair } from "@solana/web3.js";

const user = new PublicKey("REPLACE_WITH_USER");
const positionKeypair = new Keypair();

const tx = await pool.initializePositionAndAddLiquidityByStrategy({
  positionPubKey: positionKeypair.publicKey,
  totalXAmount: new BN("1000000"),
  totalYAmount: new BN("1000000"),
  strategy: {
    strategyType: 0,
    minBinId: pool.lbPair.activeId - 5,
    maxBinId: pool.lbPair.activeId + 5,
  },
  user,
  slippage: 1,
});

console.log(JSON.stringify({ built: true, instructionCount: tx.instructions.length }, null, 2));
```
