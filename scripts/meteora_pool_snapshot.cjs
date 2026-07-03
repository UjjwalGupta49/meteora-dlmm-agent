#!/usr/bin/env node
const DLMMmod = require('@meteora-ag/dlmm');
const DLMM = DLMMmod.default || DLMMmod;
const { Connection, PublicKey } = require('@solana/web3.js');
const rpcUrl = process.env.SOLANA_RPC_URL || 'https://api.mainnet-beta.solana.com';
const pools = (process.argv[2] || '').split(',').filter(Boolean);
const user = process.argv[3] || process.env.SOLANA_PUBLIC_KEY || '';
function s(x){ try { return x && x.toString ? x.toString() : x } catch { return x } }
function bi(x){ try { return BigInt(s(x) || '0') } catch { return 0n } }
function hasPositionLiquidity(bin){
  if (!bin) return false;
  return bi(bin.positionLiquidity) > 0n || bi(bin.positionXAmount) > 0n || bi(bin.positionYAmount) > 0n;
}
async function mintInfo(connection, mint){
  const info = await connection.getParsedAccountInfo(mint, 'confirmed');
  const parsed = info.value && info.value.data && info.value.data.parsed;
  return { mint: mint.toString(), decimals: parsed?.info?.decimals ?? null, supply: parsed?.info?.supply ?? null };
}
async function tokenAmount(connection, pubkey){
  try { const b = await connection.getTokenAccountBalance(pubkey, 'confirmed'); return { raw: b.value.amount, ui: b.value.uiAmount, decimals: b.value.decimals }; }
  catch(e){ return { error: String(e.message || e) }; }
}
function posToJson(p, activeBinId){
  const d = p.positionData || {};
  const bins = Array.isArray(d.positionBinData) ? d.positionBinData : [];
  const activeId = Number(activeBinId);
  const ownedBins = bins.filter(hasPositionLiquidity);
  const activeBin = bins.find((bin) => Number(bin.binId) === activeId);
  const activeBinHasPositionLiquidity = hasPositionLiquidity(activeBin);
  return {
    publicKey: s(p.publicKey),
    lowerBinId: d.lowerBinId,
    upperBinId: d.upperBinId,
    totalXAmount: s(d.totalXAmount),
    totalYAmount: s(d.totalYAmount),
    feeX: s(d.feeX),
    feeY: s(d.feeY),
    rewardOne: s(d.rewardOne),
    rewardTwo: s(d.rewardTwo),
    lastUpdatedAt: s(d.lastUpdatedAt),
    positionBinCount: bins.length,
    nonzeroLiquidityLowerBinId: ownedBins.length ? Number(ownedBins[0].binId) : null,
    nonzeroLiquidityUpperBinId: ownedBins.length ? Number(ownedBins[ownedBins.length - 1].binId) : null,
    nonzeroLiquidityBinCount: ownedBins.length,
    activeBinHasPositionLiquidity,
    activeBinPositionLiquidity: activeBin ? s(activeBin.positionLiquidity) : null,
    activeBinPositionXAmount: activeBin ? s(activeBin.positionXAmount) : null,
    activeBinPositionYAmount: activeBin ? s(activeBin.positionYAmount) : null,
    activeBinPositionFeeXAmount: activeBin ? s(activeBin.positionFeeXAmount) : null,
    activeBinPositionFeeYAmount: activeBin ? s(activeBin.positionFeeYAmount) : null
  };
}
async function one(pool){
  const connection = new Connection(rpcUrl, 'confirmed');
  const dlmm = await DLMM.create(connection, new PublicKey(pool));
  const activeBin = await dlmm.getActiveBin();
  const tokenXMint = dlmm.lbPair.tokenXMint;
  const tokenYMint = dlmm.lbPair.tokenYMint;
  let feeInfo=null, dynamicFee=null, positions=[];
  try { feeInfo = dlmm.getFeeInfo ? dlmm.getFeeInfo() : null; } catch(e) { feeInfo={error:String(e.message||e)} }
  try { dynamicFee = dlmm.getDynamicFee ? dlmm.getDynamicFee() : null; } catch(e) { dynamicFee=null }
  if(user){
    try{
      const res = await dlmm.getPositionsByUserAndLbPair(new PublicKey(user));
      positions = (res.userPositions || []).map((position) => posToJson(position, activeBin.binId));
    } catch(e){ positions=[{error:String(e.message||e)}]; }
  }
  return {
    pool,
    tokenX: await mintInfo(connection, tokenXMint),
    tokenY: await mintInfo(connection, tokenYMint),
    binStep: dlmm.lbPair.binStep,
    activeBin:{binId:activeBin.binId, price:s(activeBin.pricePerToken || activeBin.price), xAmount:s(activeBin.xAmount), yAmount:s(activeBin.yAmount), supply:s(activeBin.supply)},
    reserves:{x: s(dlmm.lbPair.reserveX), y: s(dlmm.lbPair.reserveY), xAmount: await tokenAmount(connection, dlmm.lbPair.reserveX), yAmount: await tokenAmount(connection, dlmm.lbPair.reserveY)},
    feeInfo,
    dynamicFee: s(dynamicFee),
    positions,
    ts_ms: Date.now()
  };
}
(async()=>{
 const out=[];
 for (const p of pools) { try { out.push(await one(p)); } catch(e){ out.push({pool:p,error:String(e.message||e),ts_ms:Date.now()}); } }
 console.log(JSON.stringify({ok:true, data:out}));
})().catch(e=>{ console.error(String(e.stack||e)); process.exit(1); });
