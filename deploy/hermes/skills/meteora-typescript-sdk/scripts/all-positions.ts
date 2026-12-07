import DLMM from "@meteora-ag/dlmm";
import { Connection, PublicKey } from "@solana/web3.js";

const rpc = process.env.SOLANA_RPC_URL || "https://api.mainnet-beta.solana.com";
// Wallet to inspect: first CLI argument, or SOLANA_PUBLIC_KEY. There is no default.
const user = process.argv[2] || process.env.SOLANA_PUBLIC_KEY || "";

async function main() {
  if (!user) {
    throw new Error("wallet required: pass it as the first argument or set SOLANA_PUBLIC_KEY");
  }
  const connection = new Connection(rpc, { commitment: "confirmed" });
  const map = await DLMM.getAllLbPairPositionsByUser(connection, new PublicKey(user));

  const normalizePositions = (value: any): any[] => {
    if (Array.isArray(value)) return value;
    if (Array.isArray(value?.lbPairPositionsData)) return value.lbPairPositionsData;
    if (Array.isArray(value?.userPositions)) return value.userPositions;
    return [];
  };

  const entries = Array.from(map.entries()).map(([pool, rawValue]: [string, any]) => {
    const positions = normalizePositions(rawValue);
    return {
      pool,
      count: positions.length,
      positions: positions.map((p: any) => ({
        publicKey: p.publicKey?.toBase58?.() ?? null,
        lowerBinId: p.positionData?.lowerBinId ?? null,
        upperBinId: p.positionData?.upperBinId ?? null,
        totalXAmount: p.positionData?.totalXAmount?.toString?.() ?? null,
        totalYAmount: p.positionData?.totalYAmount?.toString?.() ?? null,
        feeX: p.positionData?.feeX?.toString?.() ?? null,
        feeY: p.positionData?.feeY?.toString?.() ?? null,
        lastUpdatedAt: p.positionData?.lastUpdatedAt?.toString?.() ?? null
      }))
    };
  });

  console.log(JSON.stringify({ ok: true, wallet: user, poolCount: entries.length, entries }, null, 2));
}

main().catch((err) => {
  console.error(JSON.stringify({ ok: false, error: err?.message || String(err) }, null, 2));
  process.exit(1);
});
