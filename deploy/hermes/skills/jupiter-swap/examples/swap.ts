/// <reference types="node" />

import axios, { AxiosInstance } from "axios";
import bs58 from "bs58";
import { Keypair, VersionedTransaction } from "@solana/web3.js";
import dotenv from "dotenv";

// Load environment variables from .env (if present).
dotenv.config();

/**
 * Minimal shape of Jupiter Ultra Swap /order response fields we depend on.
 * The API may return additional fields; we keep this type intentionally open.
 */
type OrderResponse = {
  transaction?: string;
  requestId?: string;
  [key: string]: unknown;
};

/**
 * Minimal shape of Jupiter Ultra Swap /execute response fields we depend on.
 */
type ExecuteResponse = {
  status?: string;
  signature?: string;
  [key: string]: unknown;
};

/**
 * Force required env var presence with a clear error message.
 */
function requireEnv(name: string): string {
  const value = process.env[name]?.trim();
  if (!value) {
    throw new Error(`Missing required environment variable: ${name}`);
  }
  return value;
}

/**
 * Parse a Solana private key from either:
 * 1) base58-encoded secret key string, or
 * 2) JSON array string (e.g. "[12,34,...]").
 */
function parseKeypair(privateKey: string): Keypair {
  // Try base58 first (common for app-level .env usage).
  try {
    const decoded = bs58.decode(privateKey);
    return Keypair.fromSecretKey(decoded);
  } catch {
    // Fall through to JSON-array parsing.
  }

  // Try JSON array format (common from solana CLI id.json exports).
  try {
    const parsed = JSON.parse(privateKey) as number[];
    return Keypair.fromSecretKey(Uint8Array.from(parsed));
  } catch {
    throw new Error(
      "PRIVATE_KEY must be a base58 string or a JSON array of bytes (64-byte secret key)."
    );
  }
}

/**
 * Sleep helper used between execute polling attempts.
 */
function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

/**
 * Submit signed transaction to /execute and keep polling with the exact same
 * payload, which Jupiter documents as safe/idempotent for up to ~2 minutes.
 */
async function executeWithPolling(params: {
  client: AxiosInstance;
  signedTransaction: string;
  requestId: string;
  maxPollMs?: number;
  pollIntervalMs?: number;
}): Promise<ExecuteResponse> {
  const {
    client,
    signedTransaction,
    requestId,
    maxPollMs = 120_000,
    pollIntervalMs = 2_500,
  } = params;

  const startedAt = Date.now();
  let attempt = 0;
  let lastResponse: ExecuteResponse | undefined;

  while (Date.now() - startedAt <= maxPollMs) {
    attempt += 1;

    const { data } = await client.post<ExecuteResponse>(
      "/execute",
      {
        signedTransaction,
        requestId,
      },
      {
        headers: { "Content-Type": "application/json" },
      }
    );

    lastResponse = data;
    const status = (data.status ?? "Unknown").toString();
    const lower = status.toLowerCase();

    console.log(
      `[execute attempt ${attempt}] status=${status} signature=${
        data.signature ?? "n/a"
      }`
    );

    // Success is terminal.
    if (lower === "success") {
      return data;
    }

    // Common terminal failure labels; keep as terminal to avoid unnecessary spam.
    if (lower === "failed" || lower === "error") {
      return data;
    }

    // Non-terminal state (e.g., pending): wait and ask again with same payload.
    await sleep(pollIntervalMs);
  }

  throw new Error(
    `Timed out waiting for execute status after ${maxPollMs}ms. Last response: ${JSON.stringify(
      lastResponse
    )}`
  );
}

async function main(): Promise<void> {
  /**
   * Required environment variables:
   * - JUPITER_API_KEY: API key for https://api.jup.ag
   * - INPUT_MINT: input token mint address
   * - OUTPUT_MINT: output token mint address
   * - AMOUNT_RAW: input amount in raw/native units (before decimals)
   * - PRIVATE_KEY: taker private key (base58 or JSON array)
   *
   * Optional:
   * - TAKER_ADDRESS: if omitted, uses PUBLIC KEY derived from PRIVATE_KEY
   */
  const apiKey = requireEnv("JUPITER_API_KEY");
  const inputMint = requireEnv("INPUT_MINT");
  const outputMint = requireEnv("OUTPUT_MINT");
  const amountRaw = requireEnv("AMOUNT_RAW");
  const privateKey = requireEnv("PRIVATE_KEY");

  // Build signer wallet and default taker.
  const wallet = parseKeypair(privateKey);
  const taker = process.env.TAKER_ADDRESS?.trim() || wallet.publicKey.toBase58();

  // Single axios instance for both /order and /execute calls.
  const client = axios.create({
    baseURL: "https://api.jup.ag/ultra/v1",
    timeout: 15_000,
    headers: {
      "x-api-key": apiKey,
    },
  });

  console.log("Requesting order quote/transaction from Jupiter Ultra...");

  // 1) Request quote/order (includes unsigned transaction + requestId).
  const { data: order } = await client.get<OrderResponse>("/order", {
    params: {
      inputMint,
      outputMint,
      amount: amountRaw,
      taker,
    },
  });

  // Hard validation: we cannot proceed without both fields.
  if (!order.transaction) {
    throw new Error(
      "Order response missing 'transaction'. Ensure taker is valid and request parameters are correct."
    );
  }
  if (!order.requestId) {
    throw new Error("Order response missing 'requestId'. Cannot execute swap.");
  }

  console.log("Order received. Signing returned transaction...");

  // 2) Sign the returned base64 transaction with the taker wallet.
  const unsignedTxBytes = Buffer.from(order.transaction, "base64");
  const versionedTx = VersionedTransaction.deserialize(unsignedTxBytes);
  versionedTx.sign([wallet]);
  const signedTransaction = Buffer.from(versionedTx.serialize()).toString("base64");

  console.log("Signed transaction ready. Executing swap and polling status...");

  // 3) Execute and poll with the SAME signedTransaction + requestId (idempotent).
  const execute = await executeWithPolling({
    client,
    signedTransaction,
    requestId: order.requestId,
    maxPollMs: 120_000,
    pollIntervalMs: 2_500,
  });

  // 4) Report final result.
  const finalStatus = (execute.status ?? "Unknown").toString();
  console.log("Final execute status:", finalStatus);
  console.log("Full execute response:", JSON.stringify(execute, null, 2));

  if (execute.signature) {
    console.log(`Explorer: https://solscan.io/tx/${execute.signature}`);
  }

  // Exit non-zero if the status is not a documented success.
  if (finalStatus.toLowerCase() !== "success") {
    process.exitCode = 1;
  }
}

main().catch((error: unknown) => {
  const err = error as {
    message?: string;
    response?: { status?: number; data?: unknown };
  };

  if (axios.isAxiosError(error)) {
    console.error("Axios error message:", err.message ?? "Unknown axios error");
    if (err.response) {
      console.error("HTTP status:", err.response.status);
      console.error("HTTP response:", JSON.stringify(err.response.data, null, 2));
    }
  } else {
    console.error("Unhandled error:", error);
  }
  process.exit(1);
});
