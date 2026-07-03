#!/usr/bin/env node
'use strict';

const assert = require('assert');
const { evaluateExecuteResponse } = require('../scripts/jupiter_execute_response.cjs');

function evalCase(ok, status, execution, signature = 'GOOD') {
  return evaluateExecuteResponse({ ok, status }, execution, signature);
}

assert.deepStrictEqual(
  evalCase(false, 500, { status: 'Success', signature: 'GOOD' }),
  { executeStatus: 'HTTP_500', returnedSignature: true, accepted: false, status: 'unknown' },
);

assert.deepStrictEqual(
  evalCase(true, 200, { status: 'Success', signature: 'GOOD' }),
  { executeStatus: 'Success', returnedSignature: true, accepted: true, status: 'submitted' },
);

assert.deepStrictEqual(
  evalCase(false, 429, { status: 'Failed', signature: 'GOOD' }),
  { executeStatus: 'HTTP_429', returnedSignature: true, accepted: false, status: 'unknown' },
);

assert.deepStrictEqual(
  evalCase(false, 500, { status: 'Failed' }),
  { executeStatus: 'HTTP_500', returnedSignature: false, accepted: false, status: 'failed' },
);

assert.deepStrictEqual(
  evalCase(true, 200, { status: 'Success' }),
  { executeStatus: 'Success', returnedSignature: false, accepted: false, status: 'failed' },
);

assert.throws(
  () => evalCase(true, 200, { status: 'Success', signature: 'BAD' }),
  /jupiter_signature_mismatch/,
);

const fs = require('fs');
const helperSource = fs.readFileSync('scripts/execution_helper.cjs', 'utf8');
assert(helperSource.includes("require('./jupiter_execute_response.cjs')"));
assert(helperSource.includes('const evaluation = evaluateExecuteResponse(response, execution, signature);'));
assert(!helperSource.includes("const status = response.ok && executeStatus === 'Success'"));
assert(!helperSource.includes("submitted: true, confirmed: false, status: 'unknown'"));
assert(helperSource.includes('submission_ambiguous: true'));
assert(helperSource.includes('submitted: false'));
assert(helperSource.includes("const HYPE = '98sMhvDwXj1RQi5c5Mndm3vPe9cBqPrbLaufMXFNMh5g';"));
assert(!helperSource.includes('pool_not_sol_usdc'));
assert(helperSource.includes('pool_not_hype_usdc'));
assert(helperSource.includes('mints.has(HYPE) && mints.has(USDC)'));

console.log('jupiter_execute_response tests passed');
