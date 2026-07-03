#!/usr/bin/env node
const DLMMmod = require('@meteora-ag/dlmm');
const DLMM = DLMMmod.default || DLMMmod;
const { Connection, PublicKey } = require('@solana/web3.js');

const rpcUrl = process.env.SOLANA_RPC_URL || 'https://api.mainnet-beta.solana.com';
const pool = process.argv[2];
const user = process.argv[3] || process.env.SOLANA_PUBLIC_KEY;

function ui(raw, decimals) {
  try { return Number(raw || 0) / 10 ** Number(decimals); } catch { return 0; }
}

(async () => {
  if (!pool || !user) {
    console.error(JSON.stringify({ ok: false, error: 'usage: compare_meteora_claimable_fees.cjs <pool> <user>' }));
    process.exit(2);
  }
  const connection = new Connection(rpcUrl, 'confirmed');
  const dlmm = await DLMM.create(connection, new PublicKey(pool));
  const tx = dlmm.lbPair.tokenXMint;
  const ty = dlmm.lbPair.tokenYMint;
  const txInfo = await connection.getParsedAccountInfo(tx, 'confirmed');
  const tyInfo = await connection.getParsedAccountInfo(ty, 'confirmed');
  const txDec = txInfo.value?.data?.parsed?.info?.decimals ?? 9;
  const tyDec = tyInfo.value?.data?.parsed?.info?.decimals ?? 6;
  const hypeMint = '98sMhvDwXj1RQi5c5Mndm3vPe9cBqPrbLaufMXFNMh5g';
  const hypePrice = Number(process.env.HYPE_PRICE_USD || 63.15);
  const val = (mint, amount) => (mint.toString() === hypeMint ? amount * hypePrice : amount);

  const res = await dlmm.getPositionsByUserAndLbPair(new PublicKey(user));
  const out = [];
  for (const p of res.userPositions || []) {
    const d = p.positionData || {};
    const storedX = ui(d.feeX?.toString?.(), txDec);
    const storedY = ui(d.feeY?.toString?.(), tyDec);
    let claimable = null;
    if (typeof dlmm.getClaimableSwapFee === 'function') {
      try {
        claimable = await dlmm.getClaimableSwapFee(p.publicKey);
      } catch (e) {
        claimable = { error: String(e.message || e) };
      }
    }
    let claimX = null;
    let claimY = null;
    if (claimable && claimable.feeX && claimable.feeY) {
      claimX = ui(claimable.feeX.toString(), txDec);
      claimY = ui(claimable.feeY.toString(), tyDec);
    }
    let binSumX = 0;
    let binSumY = 0;
    for (const b of d.positionBinData || []) {
      binSumX += ui(b.positionFeeXAmount || b.claimableFeeXAmount || 0, txDec);
      binSumY += ui(b.positionFeeYAmount || b.claimableFeeYAmount || 0, tyDec);
    }
    out.push({
      position: p.publicKey.toString(),
      stored_fee_x_ui: storedX,
      stored_fee_y_ui: storedY,
      stored_fee_usd: val(tx, storedX) + val(ty, storedY),
      claimable_swap_fee: claimable,
      claimable_fee_x_ui: claimX,
      claimable_fee_y_ui: claimY,
      claimable_fee_usd: claimX == null ? null : val(tx, claimX) + val(ty, claimY),
      bin_sum_fee_x_ui: binSumX,
      bin_sum_fee_y_ui: binSumY,
      bin_sum_fee_usd: val(tx, binSumX) + val(ty, binSumY),
      bin_count: (d.positionBinData || []).length,
    });
  }
  console.log(JSON.stringify({ ok: true, pool, user, positions: out }, null, 2));
})().catch((e) => {
  console.error(String(e.stack || e));
  process.exit(1);
});