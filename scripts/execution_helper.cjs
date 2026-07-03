#!/usr/bin/env node

const fs = require('fs');
const DLMMModule = require('@meteora-ag/dlmm');
const DLMM = DLMMModule.default || DLMMModule;
const { StrategyType } = DLMMModule;
const { Connection, PublicKey, Keypair, VersionedTransaction } = require('@solana/web3.js');
const BN = require('bn.js');
const bs58Module = require('bs58');
const bs58 = bs58Module.default || bs58Module;
const { evaluateExecuteResponse } = require('./jupiter_execute_response.cjs');

const HYPE = '98sMhvDwXj1RQi5c5Mndm3vPe9cBqPrbLaufMXFNMh5g';
const USDC = 'EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v';
const connection = new Connection(
  process.env.SOLANA_RPC_URL || 'https://api.mainnet-beta.solana.com',
  'confirmed',
);

function output(value) {
  console.log(JSON.stringify(value, null, 2));
}

function safeError(value) {
  let text = String(value);
  for (const key of ['SOLANA_PRIVATE_KEY_BS58', 'SOLANA_PRIVATE_KEY_BS64', 'JUPITER_API_KEY']) {
    if (process.env[key]) text = text.split(process.env[key]).join('[redacted]');
  }
  return text.replace(/https?:\/\/[^\s'"/]+(?:\/[^\s'"]*)?/g, '[redacted-url]');
}

function strictPending(path) {
  if (!path || !fs.existsSync(path)) throw new Error('missing_pending_state');
  let rows;
  try {
    rows = JSON.parse(fs.readFileSync(path, 'utf8'));
  } catch (error) {
    throw new Error(`malformed_pending_state:${error.constructor.name}`);
  }
  if (!Array.isArray(rows)) throw new Error('invalid_pending_state_type');
  return rows;
}

function writePending(path, rows) {
  const temporary = `${path}.tmp`;
  fs.writeFileSync(temporary, `${JSON.stringify(rows, null, 2)}\n`, { mode: 0o600 });
  fs.renameSync(temporary, path);
}

function updateIntent(args, patch) {
  if (!args.submit) return;
  if (!args.pendingPath || !args.intentId) throw new Error('missing_intent_identity');
  const rows = strictPending(args.pendingPath);
  const index = rows.findIndex((row) => row.idempotency_key === args.intentId);
  if (index < 0) throw new Error('intent_not_found');
  rows[index] = { ...rows[index], ...patch, updated_at_ms: Date.now() };
  writePending(args.pendingPath, rows);
}

function privateKeyBytes() {
  if (process.env.SOLANA_PRIVATE_KEY_BS58) return bs58.decode(process.env.SOLANA_PRIVATE_KEY_BS58);
  if (process.env.SOLANA_PRIVATE_KEY_BS64) return Buffer.from(process.env.SOLANA_PRIVATE_KEY_BS64, 'base64');
  throw new Error('missing_private_key_env');
}

function wallet() {
  const signer = Keypair.fromSecretKey(Uint8Array.from(privateKeyBytes()));
  if (!process.env.SOLANA_PUBLIC_KEY) throw new Error('missing_public_key');
  if (process.env.SOLANA_PUBLIC_KEY !== signer.publicKey.toString()) {
    throw new Error('signer_public_key_mismatch');
  }
  return signer;
}

function sanitizeSimulation(simulation) {
  return {
    err: simulation.value.err || null,
    unitsConsumed: simulation.value.unitsConsumed || null,
    logs: (simulation.value.logs || []).slice(-6),
  };
}

async function signTransaction(transaction, signers) {
  if (transaction instanceof VersionedTransaction) {
    transaction.sign(signers);
    return transaction;
  }
  transaction.feePayer = signers[0].publicKey;
  transaction.recentBlockhash = (await connection.getLatestBlockhash('confirmed')).blockhash;
  transaction.sign(...signers);
  return transaction;
}

function transactionSignature(transaction) {
  const signature = transaction instanceof VersionedTransaction
    ? transaction.signatures[0]
    : transaction.signature;
  if (!signature) throw new Error('signed_transaction_missing_signature');
  return bs58.encode(Buffer.from(signature));
}

async function simulateTransactions(transactionOrTransactions, signers) {
  const transactions = Array.isArray(transactionOrTransactions)
    ? transactionOrTransactions
    : [transactionOrTransactions];
  if (!transactions.length) throw new Error('no_transaction_built');
  const results = [];
  for (const transaction of transactions) {
    const signed = await signTransaction(transaction, signers);
    const simulation = signed instanceof VersionedTransaction
      ? await connection.simulateTransaction(signed, { sigVerify: false, replaceRecentBlockhash: true })
      : await connection.simulateTransaction(signed);
    results.push({
      signed,
      signature: transactionSignature(signed),
      simulation: sanitizeSimulation(simulation),
      simulationOk: !simulation.value.err,
    });
  }
  return results;
}

async function pollSignature(signature) {
  for (let attempt = 0; attempt < 8; attempt += 1) {
    const [status] = (await connection.getSignatureStatuses(
      [signature],
      { searchTransactionHistory: true },
    )).value;
    if (status && (status.confirmationStatus === 'confirmed' || status.confirmationStatus === 'finalized' || status.err)) {
      return status;
    }
    await new Promise((resolve) => setTimeout(resolve, 1500));
  }
  return null;
}

function progressStatus(signatures, transactionCount) {
  const confirmed = signatures.filter((item) => item.status === 'confirmed').length;
  if (signatures.some((item) => item.status === 'failed')) return 'failed';
  if (confirmed === transactionCount && signatures.length === transactionCount) return 'confirmed';
  if (signatures.some((item) => item.status === 'unknown')) return 'unknown';
  return signatures.length ? 'partial' : 'simulated_ready';
}

async function submitTransactions(results, args) {
  const signatures = [];
  const transactionCount = results.length;
  updateIntent(args, { transaction_count: transactionCount, next_index: 0, signatures: [] });

  for (let index = 0; index < transactionCount; index += 1) {
    const result = results[index];
    const entry = { index, signature: result.signature, status: 'sending' };
    signatures.push(entry);
    updateIntent(args, {
      status: index ? 'partial' : 'sending',
      transaction_count: transactionCount,
      next_index: index,
      signatures,
    });
    try {
      const returnedSignature = await connection.sendRawTransaction(
        result.signed.serialize(),
        { skipPreflight: false, maxRetries: 0 },
      );
      if (returnedSignature !== result.signature) throw new Error('rpc_signature_mismatch');
      entry.status = 'submitted';
      updateIntent(args, {
        status: 'submitted',
        transaction_count: transactionCount,
        next_index: index + 1,
        signatures,
      });
      const confirmation = await pollSignature(result.signature);
      entry.confirmation = confirmation;
      entry.status = confirmation ? (confirmation.err ? 'failed' : 'confirmed') : 'unknown';
      const status = progressStatus(signatures, transactionCount);
      updateIntent(args, {
        status,
        transaction_count: transactionCount,
        next_index: index + 1,
        signatures,
        manual_review_required: status === 'unknown' || status === 'failed',
      });
      if (entry.status !== 'confirmed') break;
    } catch (error) {
      entry.status = 'unknown';
      entry.error = safeError(error.message || error).slice(0, 180);
      updateIntent(args, {
        status: 'unknown',
        transaction_count: transactionCount,
        next_index: index,
        signatures,
        manual_review_required: true,
      });
      break;
    }
  }
  return signatures;
}

async function dlmm(poolAddress) {
  const instance = await DLMM.create(connection, new PublicKey(poolAddress));
  const mints = new Set([
    instance.lbPair.tokenXMint.toString(),
    instance.lbPair.tokenYMint.toString(),
  ]);
  if (!(mints.has(HYPE) && mints.has(USDC))) throw new Error('pool_not_hype_usdc');
  return instance;
}

function strategyType(name) {
  const values = StrategyType || {};
  if (values[name] !== undefined) return values[name];
  const aliases = {
    SpotBalanced: values.SpotBalanced ?? values.Spot,
    BidAskBalanced: values.BidAskBalanced ?? values.BidAsk,
    CurveBalanced: values.CurveBalanced ?? values.Curve,
  };
  if (aliases[name] !== undefined) return aliases[name];
  throw new Error(`unknown_strategy_type:${name}`);
}

async function ownedPosition(instance, owner, positionAddress) {
  const positions = await instance.getPositionsByUserAndLbPair(owner.publicKey);
  const position = (positions.userPositions || []).find(
    (item) => item.publicKey.toString() === positionAddress,
  );
  if (!position) throw new Error('position_not_found_for_pool_owner');
  return position;
}

async function range(instance, args) {
  const active = await instance.getActiveBin();
  return {
    minBinId: args.minBinId ?? active.binId - Number(args.binRadius || 10),
    maxBinId: args.maxBinId ?? active.binId + Number(args.binRadius || 10),
  };
}

async function buildNewPosition(args, action) {
  const owner = wallet();
  const instance = await dlmm(args.pool);
  const position = Keypair.generate();
  const { minBinId, maxBinId } = await range(instance, args);
  const transaction = await instance.initializePositionAndAddLiquidityByStrategy({
    positionPubKey: position.publicKey,
    user: owner.publicKey,
    totalXAmount: new BN(String(args.totalXAmount)),
    totalYAmount: new BN(String(args.totalYAmount)),
    strategy: {
      minBinId,
      maxBinId,
      strategyType: strategyType(args.strategyType || 'SpotBalanced'),
    },
    slippage: Number(args.slippageBps || 100) / 100,
  });
  return {
    transaction,
    signers: [owner, position],
    meta: { action, newPosition: position.publicKey.toString(), minBinId, maxBinId },
  };
}

async function buildClaim(args) {
  const owner = wallet();
  const instance = await dlmm(args.pool);
  const position = await ownedPosition(instance, owner, args.position);
  return {
    transaction: await instance.claimSwapFee({ owner: owner.publicKey, position }),
    signers: [owner],
    meta: { action: 'claim_fees', position: args.position },
  };
}

async function buildFullRemove(args, action) {
  const owner = wallet();
  const instance = await dlmm(args.pool);
  const position = await ownedPosition(instance, owner, args.position);
  const data = position.positionData;
  const transaction = await instance.removeLiquidity({
    position: position.publicKey,
    user: owner.publicKey,
    fromBinId: data.lowerBinId,
    toBinId: data.upperBinId,
    bps: new BN('10000'),
    shouldClaimAndClose: true,
  });
  return {
    transaction,
    signers: [owner],
    meta: { action, position: args.position, bps: '10000' },
  };
}

async function buildDlmmAction(args) {
  if (args.action === 'enter') return buildNewPosition(args, 'enter');
  if (args.action === 'rebalance_add') return buildNewPosition(args, 'rebalance_add');
  if (args.action === 'claim_fees') return buildClaim(args);
  if (args.action === 'close') return buildFullRemove(args, 'close');
  if (args.action === 'rebalance') return buildFullRemove(args, 'rebalance_remove');
  throw new Error('unsupported_dlmm_action');
}

function finalDlmmStatus(args, submissionStatus) {
  if (submissionStatus !== 'confirmed') return submissionStatus;
  if (args.action === 'rebalance') return 'rebalance_add_ready';
  if (args.action === 'rebalance_add') return 'completed';
  return 'confirmed';
}

async function runDlmm(args) {
  if (args.submit) updateIntent(args, { status: 'building' });
  let built;
  try {
    built = await buildDlmmAction(args);
  } catch (error) {
    if (args.submit) updateIntent(args, { status: 'pre_send_failed', error: safeError(error.message || error).slice(0, 180) });
    throw error;
  }
  const results = await simulateTransactions(built.transaction, built.signers);
  const simulationOk = results.every((result) => result.simulationOk);
  if (!simulationOk) {
    if (args.submit) updateIntent(args, { status: 'simulation_failed', simulations: results.map((result) => result.simulation) });
    return {
      ok: true,
      action: args.action,
      ...built.meta,
      transactionCount: results.length,
      simulationOk: false,
      simulations: results.map((result) => result.simulation),
      submitted: false,
      confirmed: false,
      status: 'simulation_failed',
      signatures: [],
    };
  }

  if (args.submit && results.length !== 1) {
    const patch = args.action === 'rebalance_add'
      ? { status: 'rebalance_add_ready', step: 'add', last_add_error: 'multi_transaction_submission_requires_manual_review' }
      : { status: 'pre_send_failed', error: 'multi_transaction_submission_requires_manual_review' };
    updateIntent(args, patch);
    throw new Error('multi_transaction_submission_requires_manual_review');
  }

  if (args.submit) {
    updateIntent(args, {
      status: 'simulated_ready',
      transaction_count: results.length,
      new_position: built.meta.newPosition || null,
      signatures: [],
    });
  }
  const signatures = args.submit ? await submitTransactions(results, args) : [];
  const submissionStatus = args.submit ? progressStatus(signatures, results.length) : 'simulated';
  const status = finalDlmmStatus(args, submissionStatus);
  if (args.submit && submissionStatus === 'confirmed') {
    const patch = { status };
    if (args.action === 'rebalance') {
      patch.step_history = {
        remove: { transaction_count: results.length, signatures, confirmed_at_ms: Date.now() },
      };
      patch.step = 'add';
      patch.remove_confirmed_at_ms = Date.now();
      patch.transaction_count = null;
      patch.next_index = 0;
      patch.signatures = [];
    } else if (args.action === 'rebalance_add') {
      const rows = strictPending(args.pendingPath);
      const parent = rows.find((row) => row.idempotency_key === args.intentId) || {};
      patch.step_history = {
        ...(parent.step_history || {}),
        add: { transaction_count: results.length, signatures, confirmed_at_ms: Date.now() },
      };
      patch.step = 'complete';
      patch.new_position = built.meta.newPosition;
    }
    updateIntent(args, patch);
  }
  return {
    ok: true,
    action: args.action,
    ...built.meta,
    transactionCount: results.length,
    simulationOk: true,
    simulations: results.map((result) => result.simulation),
    submitted: signatures.length > 0,
    confirmed: submissionStatus === 'confirmed',
    status,
    signatures: signatures.map((item) => item.signature),
    signatureStatuses: signatures.map((item) => item.status),
  };
}

async function runJupiter(args) {
  if (args.submit) updateIntent(args, { status: 'building' });
  const owner = wallet();
  const transaction = VersionedTransaction.deserialize(Buffer.from(args.transaction, 'base64'));
  const signerCount = transaction.message.header.numRequiredSignatures;
  const signerKeys = transaction.message.staticAccountKeys.slice(0, signerCount);
  const ownerIndex = signerKeys.findIndex((key) => key.equals(owner.publicKey));
  if (ownerIndex < 0) throw new Error('jupiter_taker_is_not_required_signer');
  for (let index = 0; index < signerCount; index += 1) {
    const present = Buffer.from(transaction.signatures[index]).some((byte) => byte !== 0);
    if (index === ownerIndex && present) throw new Error('unexpected_existing_taker_signature');
    if (index !== ownerIndex && !present) throw new Error('unexpected_unsigned_jupiter_cosigner');
  }
  transaction.sign([owner]);
  const signature = transactionSignature(transaction);
  const simulationResult = await connection.simulateTransaction(
    transaction,
    { sigVerify: false, replaceRecentBlockhash: true },
  );
  const simulation = sanitizeSimulation(simulationResult);
  const simulationOk = !simulationResult.value.err;
  if (!simulationOk) {
    if (args.submit) updateIntent(args, { status: 'simulation_failed', simulation });
    return { ok: true, action: 'swap', simulationOk: false, simulation, submitted: false, confirmed: false, status: 'simulation_failed' };
  }
  if (!args.submit) {
    return { ok: true, action: 'swap', simulationOk: true, simulation, submitted: false, confirmed: false, status: 'simulated' };
  }

  const signatures = [{ index: 0, signature, status: 'sending' }];
  updateIntent(args, {
    status: 'sending',
    transaction_count: 1,
    next_index: 0,
    signatures,
    requestId: args.requestId,
  });
  let executeStatus = 'ambiguous';
  let accepted = false;
  try {
    const base = process.env.JUPITER_API_KEY
      ? 'https://api.jup.ag/ultra/v1/execute'
      : 'https://lite-api.jup.ag/ultra/v1/execute';
    const headers = { 'Content-Type': 'application/json' };
    if (process.env.JUPITER_API_KEY) headers['x-api-key'] = process.env.JUPITER_API_KEY;
    const response = await fetch(base, {
      method: 'POST',
      headers,
      body: JSON.stringify({
        signedTransaction: Buffer.from(transaction.serialize()).toString('base64'),
        requestId: args.requestId,
      }),
    });
    const execution = await response.json();
    const evaluation = evaluateExecuteResponse(response, execution, signature);
    executeStatus = evaluation.executeStatus;
    accepted = evaluation.accepted;
    const { returnedSignature, status } = evaluation;
    signatures[0].status = status;
    updateIntent(args, {
      status,
      signatures,
      jupiter_status: executeStatus,
      manual_review_required: status !== 'submitted',
    });
    if (status !== 'submitted') {
      return {
        ok: true,
        action: 'swap',
        simulationOk: true,
        simulation,
        accepted: false,
        submitted: returnedSignature,
        confirmed: false,
        status,
        executeStatus,
        signature: returnedSignature ? signature : null,
      };
    }
  } catch (error) {
    signatures[0].status = 'unknown';
    signatures[0].error = safeError(error.message || error).slice(0, 180);
    updateIntent(args, { status: 'unknown', signatures, manual_review_required: true });
    return { ok: true, action: 'swap', simulationOk: true, simulation, accepted: false, submitted: false, submission_ambiguous: true, confirmed: false, status: 'unknown', executeStatus, signature };
  }

  const confirmation = await pollSignature(signature);
  signatures[0].confirmation = confirmation;
  signatures[0].status = confirmation ? (confirmation.err ? 'failed' : 'confirmed') : 'unknown';
  const status = signatures[0].status;
  updateIntent(args, { status, signatures, next_index: 1, manual_review_required: status === 'unknown' });
  return {
    ok: true,
    action: 'swap',
    simulationOk: true,
    simulation,
    accepted,
    submitted: true,
    confirmed: status === 'confirmed',
    status,
    executeStatus,
    signature,
  };
}

async function main() {
  const mode = process.argv[2];
  const args = JSON.parse(fs.readFileSync(0, 'utf8'));
  const result = mode === 'dlmm'
    ? await runDlmm(args)
    : mode === 'jupiter'
      ? await runJupiter(args)
      : (() => { throw new Error('missing_mode'); })();
  output(result);
}

if (require.main === module) {
  main().catch((error) => {
    output({ ok: false, error: safeError(error.message || error) });
    process.exit(1);
  });
}

module.exports = {
  evaluateExecuteResponse,
};
