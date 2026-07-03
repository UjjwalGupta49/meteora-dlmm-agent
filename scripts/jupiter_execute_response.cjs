'use strict';

function evaluateExecuteResponse(response, execution, signature) {
  const executeStatus = response.ok ? (execution.status || `HTTP_${response.status}`) : `HTTP_${response.status}`;
  if (execution.signature && execution.signature !== signature) throw new Error('jupiter_signature_mismatch');
  const returnedSignature = Boolean(execution.signature);
  const status = response.ok && executeStatus === 'Success' && returnedSignature
    ? 'submitted'
    : (returnedSignature ? 'unknown' : 'failed');
  return {
    executeStatus,
    returnedSignature,
    accepted: status === 'submitted',
    status,
  };
}

module.exports = { evaluateExecuteResponse };
