'use strict';

const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { runUnifiedField, buildUnifiedFieldPlan } = require('./unified-field.cjs');
const { invokeWorkerProcess } = require('./worker-process.cjs');

const goal = process.argv[2];
const INFERENCE_URL = process.env.HF_UNIFIED_FIELD_INFERENCE_URL || 'http://127.0.0.1:11800';
const BRIDGE_URL = process.env.HF_BRIDGE_URL || 'http://127.0.0.1:18805/packet';
const model = process.env.HF_UNIFIED_FIELD_MODEL || 'heavenzfire-qwen-0.5b';
const planOnly = process.argv.includes('--plan-only');
const postBridge = process.argv.includes('--post-bridge');
const maxParallelArg = process.argv.find((arg) => arg.startsWith('--max-parallel='));
const maxParallel = Number(maxParallelArg ? maxParallelArg.slice('--max-parallel='.length) : (process.env.HF_UNIFIED_FIELD_MAX_PARALLEL || 16));
const maxTokensArg = process.argv.find((arg) => arg.startsWith('--max-tokens='));
const maxTokens = Number(maxTokensArg ? maxTokensArg.slice('--max-tokens='.length) : (process.env.HF_UNIFIED_FIELD_MAX_TOKENS || 512));

if (!Number.isInteger(maxParallel) || maxParallel < 1 || maxParallel > 16) {
  throw new RangeError('maxParallel must be an integer from 1 through 16');
}
if (!Number.isInteger(maxTokens) || maxTokens < 16 || maxTokens > 2048) {
  throw new RangeError('maxTokens must be an integer from 16 through 2048');
}

function assertLoopbackBridgeUrl(rawUrl) {
  const parsed = new URL(rawUrl);
  if (
    parsed.protocol !== 'http:' ||
    !['127.0.0.1', 'localhost'].includes(parsed.hostname) ||
    parsed.pathname !== '/packet'
  ) {
    throw new Error('HF_BRIDGE_URL must be an http://127.0.0.1:<port>/packet loopback URL');
  }
  return parsed.toString();
}

async function postVerifiedReceiptToBridge({ report, digest, snapshotPath }) {
  const targetUrl = assertLoopbackBridgeUrl(BRIDGE_URL);
  const res = report.result || {};
  const packet = {
    author: 'chatgpt',
    role: 'fieldcore_braided_run',
    summary: `FieldCore run status=${res.status || 'planned'} ok=${Boolean(res.ok)} model=${report.model} traceHead=${String(res.traceHead || 'none').slice(0, 16)} reportSha256=${digest.slice(0, 16)}`,
    artifacts: ['cognitive_core.py', 'bridge.py'],
    next_action: `Inspect ${path.basename(snapshotPath)} (sha256=${digest}) and verify qualityGate=${JSON.stringify(res.qualityGate || null)}.`
  };
  const response = await fetch(targetUrl, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(packet)
  });
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(`Bridge rejected packet (HTTP ${response.status}): ${JSON.stringify(payload)}`);
  }
  return {
    posted: true,
    bridgeUrl: targetUrl,
    packetId: payload.packet_id,
    packetSha256: payload.packet_sha256,
    prevPacketSha256: payload.prev_packet_sha256
  };
}

async function invokeLocalRuntime(_adapterId, task) {
  return invokeWorkerProcess({
    workerPath: path.join(__dirname, 'local-model-worker.cjs'),
    input: {
      endpoint: INFERENCE_URL,
      model: task.model || model,
      prompt: task.prompt,
      maxTokens: Math.min(Number(task.numPredict) || maxTokens, maxTokens),
      temperature: 0.2
    },
    maxOutputBytes: 1024 * 1024
  });
}

(async () => {
  if (!goal || !goal.trim() || goal.startsWith('--')) {
    throw new Error('Pass a non-empty goal as the first argument.');
  }
  const result = planOnly
    ? { ok: true, status: 'planned', executionStarted: false, plan: buildUnifiedFieldPlan(goal) }
    : await runUnifiedField({ goal, invokeAdapter: invokeLocalRuntime, model, maxParallel });

  const reportDir = path.join(__dirname, 'reports');
  const runsDir = path.join(reportDir, 'runs');
  fs.mkdirSync(runsDir, { recursive: true });

  const body = {
    schema: 'heavenzfire.unified-field-run-report.v1',
    generatedAt: new Date().toISOString(),
    model,
    maxParallel,
    maxTokens,
    result
  };
  const digest = crypto.createHash('sha256').update(JSON.stringify(body)).digest('hex');
  const report = { ...body, integrity: { algorithm: 'sha256', digest } };

  const runId = result.runId || result.envelopeId || crypto.randomUUID();
  const safeRunId = String(runId).replace(/[^a-zA-Z0-9-]/g, '');
  const stamp = new Date().toISOString().replace(/[:.]/g, '-');
  const snapshotPath = path.join(runsDir, stamp + '-' + safeRunId + '.json');
  const latestPath = path.join(reportDir, 'latest-run.json');
  const serialized = JSON.stringify(report, null, 2);

  fs.writeFileSync(snapshotPath, serialized, { encoding: 'utf8', flag: 'wx' });
  fs.writeFileSync(latestPath, serialized, 'utf8');

  const stored = JSON.parse(fs.readFileSync(snapshotPath, 'utf8'));
  const { integrity, ...storedBody } = stored;
  const verifiedDigest = crypto.createHash('sha256').update(JSON.stringify(storedBody)).digest('hex');
  if (!integrity || integrity.digest !== verifiedDigest) {
    throw new Error('Persisted report integrity check failed');
  }

  const bridgeReceipt = postBridge
    ? await postVerifiedReceiptToBridge({ report: stored, digest: verifiedDigest, snapshotPath })
    : null;

  const workerResults = result.results
    ? ['architecture', 'implementation', 'security', 'verification', 'synthesis']
        .map((key) => result.results[key])
        .filter(Boolean)
    : [];
  const workerPids = workerResults.map((entry) => entry.workerPid).filter(Number.isInteger);

  process.stdout.write(JSON.stringify({
    ok: result.ok,
    status: result.status || 'planned',
    executionStarted: result.executionStarted,
    model,
    maxParallel,
    maxTokens,
    laneCount: result.plan.lanes.length,
    nodeCount: result.plan.decomposition.nodeCount,
    stageCount: result.trace ? result.trace.filter((e) => e.type === 'stage.completed').length : 0,
    workerPids,
    uniqueWorkerPidCount: new Set(workerPids).size,
    safety: result.safety || null,
    qualityGate: result.qualityGate || null,
    integrity: { algorithm: 'sha256', verified: true, digest: verifiedDigest },
    bridgeReceipt,
    snapshotPath,
    reportPath: latestPath
  }, null, 2) + '\n');

  if (result.ok === false) process.exitCode = 2;
})().catch((error) => {
  process.stderr.write(String(error && error.stack || error) + '\n');
  process.exitCode = 1;
});
