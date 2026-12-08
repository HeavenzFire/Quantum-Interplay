'use strict';

const { transitionTask } = require('./shared-task-contract.cjs');

function assertLoopbackUrl(rawUrl) {
  const parsed = new URL(rawUrl);
  if (parsed.protocol !== 'http:' || !['127.0.0.1', 'localhost'].includes(parsed.hostname)) {
    throw new Error('Bridge URL must be loopback-only (127.0.0.1 or localhost)');
  }
  return parsed.origin;
}

async function fetchBridgeLedger(bridgeUrl = process.env.HF_BRIDGE_URL || 'http://127.0.0.1:18805') {
  const origin = assertLoopbackUrl(bridgeUrl);
  const res = await fetch(origin + '/ledger', { headers: { Accept: 'application/json' } });
  const data = await res.json();
  if (!res.ok) throw new Error('Bridge ledger HTTP ' + res.status + ': ' + JSON.stringify(data));
  return data;
}

function verifyLedgerChain(ledger) {
  if (!ledger || !Array.isArray(ledger.packets) || !ledger.ledger_chain) {
    return { valid: false, reason: 'invalid_ledger_response', count: 0 };
  }
  const chain = ledger.ledger_chain;
  if (chain.valid !== true || chain.checked_packets !== ledger.packets.length) {
    return { valid: false, reason: 'server_chain_verification_failed', count: ledger.packets.length };
  }
  const expectedHead = ledger.packets.length
    ? ledger.packets[ledger.packets.length - 1].packet_sha256
    : 'GENESIS';
  if (chain.head_sha256 !== expectedHead) {
    return { valid: false, reason: 'ledger_head_mismatch', count: ledger.packets.length };
  }
  return { valid: true, count: ledger.packets.length, headSha256: expectedHead };
}

function findApprovalForPacket(ledger, packetId, packetSha256) {
  if (!ledger || !Array.isArray(ledger.approvals)) return null;
  return ledger.approvals.find((approval) =>
    approval && approval.valid === true &&
    approval.packet_id === packetId &&
    approval.packet_sha256 === packetSha256 &&
    typeof approval.approved_by === 'string' &&
    typeof approval.approval_hmac === 'string' &&
    /^[a-f0-9]{64}$/i.test(approval.approval_hmac)
  ) || null;
}

async function finalizeTaskWithBridgeProof({ taskRecord, packet, traceHead, reportDigest, bridgeUrl }) {
  if (!taskRecord || typeof taskRecord.taskId !== 'string') throw new Error('A shared task record with taskId is required');
  if (!packet || !packet.packet_id || !packet.packet_sha256) throw new Error('Bridge packet identity and SHA-256 are required');
  if (packet.task_id !== taskRecord.taskId) throw new Error('Bridge packet is not bound to this task record');
  if (typeof traceHead !== 'string' || !/^[a-f0-9]{16,64}$/i.test(traceHead)) throw new Error('traceHead must be a 16-64 character hexadecimal digest');
  if (typeof reportDigest !== 'string' || !/^[a-f0-9]{64}$/i.test(reportDigest)) throw new Error('reportDigest must be a SHA-256 digest');
  if (packet.trace_head !== traceHead || packet.report_sha256 !== reportDigest) {
    throw new Error('Trace head or report digest does not match the bridge packet');
  }

  const origin = assertLoopbackUrl(bridgeUrl || process.env.HF_BRIDGE_URL || 'http://127.0.0.1:18805');
  const ledger = await fetchBridgeLedger(origin);
  const chain = verifyLedgerChain(ledger);
  if (!chain.valid) throw new Error('Bridge packet ledger failed verification: ' + chain.reason);

  const ledgerPacket = ledger.packets.find((item) =>
    item.packet_id === packet.packet_id && item.packet_sha256 === packet.packet_sha256
  );
  if (!ledgerPacket) throw new Error('Exact packet ID and digest were not found in the verified bridge ledger');
  if (ledgerPacket.task_id !== taskRecord.taskId ||
      ledgerPacket.trace_head !== traceHead ||
      ledgerPacket.report_sha256 !== reportDigest) {
    throw new Error('Verified ledger packet does not bind the requested task and evidence');
  }

  const approval = findApprovalForPacket(ledger, packet.packet_id, packet.packet_sha256);
  if (!approval) {
    return {
      synced: false,
      reason: 'awaiting_human_approval',
      packetId: packet.packet_id,
      packetSha256: packet.packet_sha256,
      taskRecord
    };
  }

  const response = await fetch(origin + '/finalize-task', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify({
      task_id: taskRecord.taskId,
      packet_id: packet.packet_id,
      trace_head: traceHead,
      report_sha256: reportDigest
    })
  });
  const proof = await response.json();
  if (!response.ok || proof.ok !== true || !proof.approval || proof.approval.valid !== true) {
    throw new Error('Bridge proof verification rejected: HTTP ' + response.status + ' ' + JSON.stringify(proof));
  }
  if (proof.packet_id !== packet.packet_id ||
      proof.packet_sha256 !== packet.packet_sha256 ||
      proof.task_id !== taskRecord.taskId ||
      proof.trace_head !== traceHead ||
      proof.report_sha256 !== reportDigest ||
      !/^[a-f0-9]{64}$/i.test(proof.bound_proof_sha256 || '')) {
    throw new Error('Bridge returned a proof envelope that does not match the requested evidence');
  }

  const approver = proof.approval.approved_by;
  const evidenceSummary = [
    'Bridge packet ' + packet.packet_sha256,
    'locally approved by ' + approver,
    'trace ' + traceHead,
    'report ' + reportDigest,
    'bound proof ' + proof.bound_proof_sha256
  ].join('; ');
  const approved = transitionTask(taskRecord, 'approved', {
    approvalState: 'approved',
    evidenceItem: { kind: 'bridge-approval', summary: evidenceSummary },
    actor: approver
  });
  const running = transitionTask(approved, 'running', { actor: 'fieldcore-braided-dag' });
  const completed = transitionTask(running, 'completed', {
    evidenceItem: { kind: 'bound-bridge-proof', summary: evidenceSummary },
    actor: 'fieldcore-braided-dag'
  });
  return {
    synced: true,
    packetId: packet.packet_id,
    packetSha256: packet.packet_sha256,
    boundProofSha256: proof.bound_proof_sha256,
    approval: proof.approval,
    taskRecord: completed
  };
}

module.exports = {
  assertLoopbackUrl,
  fetchBridgeLedger,
  verifyLedgerChain,
  findApprovalForPacket,
  finalizeTaskWithBridgeProof
};
