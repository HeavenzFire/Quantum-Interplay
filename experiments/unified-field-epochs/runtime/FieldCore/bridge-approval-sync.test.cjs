'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const { createTaskRecord } = require('./shared-task-contract.cjs');
const {
  assertLoopbackUrl,
  verifyLedgerChain,
  findApprovalForPacket,
  finalizeTaskWithBridgeProof
} = require('./bridge-approval-sync.cjs');

test('assertLoopbackUrl rejects non-loopback hosts', () => {
  assert.equal(assertLoopbackUrl('http://127.0.0.1:18805/packet'), 'http://127.0.0.1:18805');
  assert.equal(assertLoopbackUrl('http://localhost:18805/ledger'), 'http://localhost:18805');
  assert.throws(() => assertLoopbackUrl('https://example.com/ledger'), /loopback-only/);
  assert.throws(() => assertLoopbackUrl('http://192.168.1.10:18805/ledger'), /loopback-only/);
});

test('verifyLedgerChain requires the bridge server verification envelope', () => {
  const valid = {
    packets: [
      { packet_id: 'p1', packet_sha256: 'aaa', prev_packet_sha256: 'GENESIS' },
      { packet_id: 'p2', packet_sha256: 'bbb', prev_packet_sha256: 'aaa' }
    ],
    ledger_chain: { valid: true, checked_packets: 2, head_sha256: 'bbb' }
  };
  assert.deepEqual(verifyLedgerChain(valid), { valid: true, count: 2, headSha256: 'bbb' });
  assert.equal(verifyLedgerChain({ ...valid, ledger_chain: { ...valid.ledger_chain, valid: false } }).valid, false);
  assert.equal(verifyLedgerChain({ ...valid, ledger_chain: { ...valid.ledger_chain, head_sha256: 'tampered' } }).valid, false);
  assert.equal(verifyLedgerChain([{ packet_id: 'p1' }]).valid, false);
});

test('findApprovalForPacket ignores claimed approved booleans and requires verified HMAC receipt', () => {
  const packet = { packet_id: 'p1', packet_sha256: 'hash-1', approved: true, approved_by: 'spoofed' };
  assert.equal(findApprovalForPacket({ packets: [packet], approvals: [] }, 'p1', 'hash-1'), null);
  const receipt = {
    valid: true, packet_id: 'p1', packet_sha256: 'hash-1',
    approved_by: 'local-human', approval_hmac: 'a'.repeat(64)
  };
  assert.deepEqual(findApprovalForPacket({ packets: [packet], approvals: [receipt] }, 'p1', 'hash-1'), receipt);
  assert.equal(findApprovalForPacket({ approvals: [{ ...receipt, valid: false }] }, 'p1', 'hash-1'), null);
});

test('finalizeTaskWithBridgeProof waits for bridge-verified human approval then closes task', async () => {
  const baseTask = createTaskRecord({
    taskId: 'task-sync-1',
    source: 'fieldcore',
    goal: 'Verify bridge closure',
    metadata: { requestedBy: 'fieldcore', lane: 'synthesis' }
  });
  const packet = {
    packet_id: 'p1',
    packet_sha256: 'f'.repeat(64),
    task_id: baseTask.taskId,
    trace_head: 'a'.repeat(64),
    report_sha256: 'b'.repeat(64),
    requires_human_approval: true,
    approved: true
  };
  const ledgerBase = {
    ok: true,
    packets: [packet],
    ledger_chain: { valid: true, checked_packets: 1, head_sha256: packet.packet_sha256 },
    approvals: []
  };
  const originalFetch = global.fetch;
  try {
    global.fetch = async (url) => ({
      ok: true, status: 200,
      json: async () => ledgerBase
    });
    const pending = await finalizeTaskWithBridgeProof({
      taskRecord: baseTask, packet, traceHead: packet.trace_head, reportDigest: packet.report_sha256
    });
    assert.equal(pending.synced, false);
    assert.equal(pending.reason, 'awaiting_human_approval');
    assert.equal(pending.taskRecord.status, 'proposed');

    const receipt = {
      valid: true, packet_id: packet.packet_id, packet_sha256: packet.packet_sha256,
      approved_by: 'local-human', approved_utc: '2026-11-28T00:00:00Z',
      approval_hmac: 'c'.repeat(64)
    };
    const ledgerApproved = { ...ledgerBase, approvals: [receipt] };
    const calls = [];
    global.fetch = async (url, options = {}) => {
      calls.push({ url: String(url), options });
      if (String(url).endsWith('/ledger')) {
        return { ok: true, status: 200, json: async () => ledgerApproved };
      }
      return {
        ok: true, status: 200,
        json: async () => ({
          ok: true,
          task_id: baseTask.taskId,
          packet_id: packet.packet_id,
          packet_sha256: packet.packet_sha256,
          trace_head: packet.trace_head,
          report_sha256: packet.report_sha256,
          bound_proof_sha256: 'd'.repeat(64),
          approval: receipt
        })
      };
    };
    const closed = await finalizeTaskWithBridgeProof({
      taskRecord: baseTask, packet, traceHead: packet.trace_head, reportDigest: packet.report_sha256
    });
    assert.equal(calls.length, 2);
    assert.ok(calls[1].url.endsWith('/finalize-task'));
    assert.equal(JSON.parse(calls[1].options.body).task_id, baseTask.taskId);
    assert.equal(closed.synced, true);
    assert.equal(closed.taskRecord.status, 'completed');
    assert.equal(closed.taskRecord.approvalState, 'approved');
    assert.equal(closed.boundProofSha256.length, 64);
  } finally {
    global.fetch = originalFetch;
  }
});

test('finalizeTaskWithBridgeProof rejects mismatched evidence before transition', async () => {
  const task = createTaskRecord({ taskId: 'task-sync-2', source: 'fieldcore', goal: 'Reject mismatch' });
  const packet = {
    packet_id: 'p2', packet_sha256: 'e'.repeat(64), task_id: task.taskId,
    trace_head: 'a'.repeat(64), report_sha256: 'b'.repeat(64)
  };
  await assert.rejects(
    finalizeTaskWithBridgeProof({ taskRecord: task, packet, traceHead: 'c'.repeat(64), reportDigest: packet.report_sha256 }),
    /does not match/
  );
});
