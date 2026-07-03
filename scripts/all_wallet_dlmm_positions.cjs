#!/usr/bin/env node
const DLMMmod = require('@meteora-ag/dlmm');
const DLMM = DLMMmod.default || DLMMmod;
const { Connection, PublicKey } = require('@solana/web3.js');

const rpcUrl = process.env.SOLANA_RPC_URL || 'https://api.mainnet-beta.solana.com';
const user = process.argv[2] || process.env.SOLANA_PUBLIC_KEY;
const hypeMint = '98sMhvDwXj1RQi5c5Mndm3vPe9cBqPrbLaufMXFNMh5g';
const hypePrice = Number(process.env.HYPE_PRICE_USD || 63.15);

function ui(raw, decimals) {
  try { return Number(raw || 0) / 10 ** Number(decimals); } catch { return 0; }
}

(async () => {
  if (!user) throw new Error('missing user');
  const connection = new Connection(rpcUrl, 'confirmed');
  const map = await DLMM.getAllLbPairPositionsByUser(connection, new PublicKey(user));
  let total = 0;
  let count = 0;
  for (const [pool, info] of map.entries()) {
    const rows = info.lbPairPositionsData || info.userPositions || [];
    for (const p of rows) {
      const d = p.positionData || p;
      const pos = (p.publicKey || p.position || '').toString();
      const txDec = 9;
      const tyDec = 6;
      const fx = ui(d.feeX?.toString?.(), txDec);
      const fy = ui(d.feeY?.toString?.(), tyDec);
      const usd = fx * hypePrice + fy;
      total += usd;
      count += 1;
      console.log(JSON.stringify({ pool, position: pos, fee_x_ui: fx, fee_y_ui: fy, claimable_fee_usd_est: usd }));
    }
  }
  console.log(JSON.stringify({ summary: { positions: count, total_claimable_fee_usd_est: total } }));
})().catch((e) => {
  console.error(String(e.stack || e));
  process.exit(1);
});