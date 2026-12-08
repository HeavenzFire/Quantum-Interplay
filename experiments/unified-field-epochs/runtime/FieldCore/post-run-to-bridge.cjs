'use strict';

const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');

const LATEST_REPORT = path.join(__dirname, 'reports', 'latest-run.json');
const BRIDGE_URL = process.env.HF_BRIDGE_URL || 'http://127.0.0.1:18805/packet';

function canonical(value) {
  if (Array.isArray(value)) return '[' + value.map(canonical).join(',') + ']';
  if (value && typeof value === 'object') {
    return '{' + Object.keys(value).sort().map((k) => JSON.stringify(k) + ':' + canonical(value[k])).join(',') + '}';
  }
  return JSON.stringify(value);
}

(async () => {
  if (!fs.existsSync(LATEST_REPORT)) {
    throw new Error('No latest-run.json found at ' + LATEST_REPORT);
  }
  const report = JSON.parse(fs.readFileSync(LATEST_REPORT, 'utf8'));
  const { integrity, ...body } = report;
  const computedDigest = crypto.createHash('sha256').update(JSON.stringify(body)).digest('hex');
  if (!integrity || integrity.digest !== computedDigest) {
    throw new Error('Report SHA-256 verification failed before bridge dispatch');
  }

  const res = report.result || {};
  const taskId = res.plan && res.plan.taskRecord && res.plan.taskRecord.taskId;
  const traceHead = res.traceHead;
  if (typeof taskId !== 'string' || !taskId.trim()) {
    throw new Error('Run report is missing result.plan.taskRecord.taskId; refusing unbound bridge packet');
  }
  if (typeof traceHead !== 'string' || !/^[a-f0-9]{16,64}$/i.test(traceHead)) {
    throw new Error('Run report is missing a valid result.traceHead; refusing unbound bridge packet');
  }
  const packet = {
    author: 'chatgpt',
    task_id: taskId,
    trace_head: traceHead,
    report_sha256: computedDigest,
    role: 'fieldcore_braided_run',
    summary: `FieldCore run status=${res.status || 'unknown'} ok=${Boolean(res.ok)} model=${report.model} traceHead=${String(res.traceHead || 'none').slice(0, 16)} reportSha256=${computedDigest.slice(0, 16)}`,
    artifacts: ['cognitive_core.py', 'bridge.py'],
    next_action: `Inspect FieldCore/reports/latest-run.json (digest=${computedDigest}) and verify qualityGate=${JSON.stringify(res.qualityGate || null)}.`
  };

  const response = await fetch(BRIDGE_URL, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(packet)
  });
  const responseJson = await response.json();
  if (!response.ok) {
    throw new Error('Bridge rejected packet: ' + JSON.stringify(responseJson));
  }
  process.stdout.write(JSON.stringify({
    linked: true,
    reportDigest: computedDigest,
    taskId,
    traceHead,
    bridgePacketId: responseJson.packet_id,
    bridgeChainHead: responseJson.packet_sha256,
    humanApprovalRequired: responseJson.requires_human_approval === true
  }, null, 2) + '\n');
})().catch((err) => {
  process.stderr.write(String(err && err.stack || err) + '\n');
  process.exitCode = 1;
});
