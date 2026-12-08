'use strict';

const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { spawn } = require('node:child_process');
const { runUnifiedField } = require('./unified-field.cjs');
const { invokeAdapter } = require('./local-inference-adapter.cjs');
const { fetchBridgeLedger, verifyLedgerChain } = require('./bridge-approval-sync.cjs');
const { exportBundle, verifyBundle } = require('./export-proof-bundle.cjs');
const { verifyReport } = require('./verify-report.cjs');

const LLAMA_URL = process.env.HF_UNIFIED_FIELD_INFERENCE_URL || 'http://127.0.0.1:11801';
const BRIDGE_URL = process.env.HF_BRIDGE_URL || 'http://127.0.0.1:18806/packet';
const INTERVAL_MS = Number(process.env.HF_WATCHDOG_INTERVAL_MS || 1000);
const MAX_CYCLES = Number(process.env.HF_WATCHDOG_MAX_CYCLES || 0); // 0 = infinite
const AUTO_ADVANCE = process.env.HF_WATCHDOG_AUTO_ADVANCE !== '0';
const MODEL = process.env.HF_UNIFIED_FIELD_MODEL || 'heavenzfire-qwen-0.5b';
const MAX_PARALLEL = Number(process.env.HF_WATCHDOG_MAX_PARALLEL || 4);
const MAX_TOKENS = Number(process.env.HF_WATCHDOG_MAX_TOKENS || 256);

const QUANTUM_LAB = path.resolve(__dirname, '..', '..', '..', '..', '..');
const LLAMA_EXE = path.join(QUANTUM_LAB, 'Runtime', 'llama.cpp', 'llama-server.exe');
const MODEL_PATH = path.join(QUANTUM_LAB, 'Runtime', 'Models', 'qwen2.5-0.5b-instruct-q4_k_m.gguf');
const BRIDGE_PY = path.join(QUANTUM_LAB, 'Runtime', 'Bridge', 'bridge.py');
const REPORT_DIR = path.join(__dirname, 'reports');
const STATE_FILE = path.join(REPORT_DIR, 'watchdog-state.json');

if (!Number.isInteger(INTERVAL_MS) || INTERVAL_MS < 0) throw new RangeError('HF_WATCHDOG_INTERVAL_MS must be >= 0');
if (!Number.isInteger(MAX_CYCLES) || MAX_CYCLES < 0) throw new RangeError('HF_WATCHDOG_MAX_CYCLES must be >= 0');
if (!Number.isInteger(MAX_PARALLEL) || MAX_PARALLEL < 1 || MAX_PARALLEL > 16) throw new RangeError('HF_WATCHDOG_MAX_PARALLEL must be 1..16');
if (!Number.isInteger(MAX_TOKENS) || MAX_TOKENS < 16 || MAX_TOKENS > 2048) throw new RangeError('HF_WATCHDOG_MAX_TOKENS must be 16..2048');

let bridgeRecoverySpawned = false;
let llamaRecoverySpawned = false;

function log(msg, extra = null) {
  const line = `[${new Date().toISOString()}] [watchdog] ${msg}${extra ? ' ' + JSON.stringify(extra) : ''}`;
  console.log(line);
}

async function isHttpAlive(url) {
  try {
    const res = await fetch(url);
    return res.ok;
  } catch {
    return false;
  }
}

function ensureBridgeRunning() {
  if (bridgeRecoverySpawned || !fs.existsSync(BRIDGE_PY)) return;
  const bridgePort = new URL(BRIDGE_URL).port || '18805';
  const child = spawn(process.env.HF_PYTHON_EXE || 'python', [BRIDGE_PY], {
    detached: true,
    stdio: 'ignore',
    windowsHide: true,
    env: { ...process.env, HF_BRIDGE_PORT: bridgePort }
  });
  bridgeRecoverySpawned = true;
  child.once('exit', () => { bridgeRecoverySpawned = false; });
  child.unref();
  log('Spawned one loopback bridge recovery instance', { port: bridgePort });
}

function ensureLlamaRunning() {
  if (llamaRecoverySpawned || !fs.existsSync(LLAMA_EXE) || !fs.existsSync(MODEL_PATH)) return;
  const child = spawn(
    LLAMA_EXE,
    [
      '-m', MODEL_PATH,
      '--host', '127.0.0.1',
      '--port', String(new URL(LLAMA_URL).port || '11801'),
      '-np', '4',
      '-c', '4096',
      '-t', '6',
      '-tb', '10',
      '-b', '2048',
      '-ub', '512',
      '-cb',
      '--cache-idle-slots',
      '-ngl', '0',
      '--alias', MODEL
    ],
    {
      detached: true,
      stdio: 'ignore',
      windowsHide: true
    }
  );
  llamaRecoverySpawned = true;
  child.once('exit', () => { llamaRecoverySpawned = false; });
  child.unref();
  log('Spawned one loopback inference recovery instance');
}

function deriveNextGoal(cycle) {
  const objectives = [
    'Specify a falsifiable negative test for report and trace integrity, including expected rejection evidence.',
    'Validate SHA-256 bridge-chain continuity and confirm new packets remain pending human approval.',
    'Compare four-lane latency and finish reasons; identify the slowest stage and any output-quality weakness.',
    'Define executable tests for quality-gate rejection, refusal detection, and truncated-output handling.',
    'Audit loopback-only service recovery and verify that healthy inference and bridge processes are never duplicated.',
    'Check proof-bundle reproducibility and define a test that detects altered report fields or trace events.'
  ];
  const objective = objectives[(cycle - 1) % objectives.length];
  let context = '';
  const latestPath = path.join(REPORT_DIR, 'latest-run.json');
  if (fs.existsSync(latestPath)) {
    try {
      const latest = JSON.parse(fs.readFileSync(latestPath, 'utf8'));
      const prior = typeof latest.synthesis === 'string' ? latest.synthesis : '';
      if (prior.trim().length > 10) context = ' Prior synthesis: ' + prior.trim().slice(0, 100);
    } catch {}
  }
  return 'Cycle ' + cycle + ': ' + objective + context;
}

function persistRunReport(goal, result) {
  const runsDir = path.join(REPORT_DIR, 'runs');
  fs.mkdirSync(runsDir, { recursive: true });
  const synthesis = result.results && result.results.synthesis
    ? String(result.results.synthesis.response || '')
    : '';
  const body = {
    schema: 'heavenzfire.unified-field-run-report.v1',
    generatedAt: new Date().toISOString(),
    goal,
    depth: 1,
    model: MODEL,
    maxParallel: MAX_PARALLEL,
    maxTokens: MAX_TOKENS,
    qualityGate: result.qualityGate || null,
    safety: result.safety || null,
    synthesis,
    result
  };
  const digest = crypto.createHash('sha256').update(JSON.stringify(body)).digest('hex');
  const report = { ...body, integrity: { algorithm: 'sha256', digest } };
  const runId = String(result.runId || result.envelopeId || crypto.randomUUID()).replace(/[^a-zA-Z0-9-]/g, '');
  const stamp = new Date().toISOString().replace(/[:.]/g, '-');
  const snapshotPath = path.join(runsDir, `${stamp}-${runId}.json`);
  const latestPath = path.join(REPORT_DIR, 'latest-run.json');
  const serialized = JSON.stringify(report, null, 2);
  fs.writeFileSync(snapshotPath, serialized, { encoding: 'utf8', flag: 'wx' });
  fs.writeFileSync(latestPath, serialized, 'utf8');

  const verification = verifyReport(latestPath);
  if (!verification.ok) throw new Error('Persisted report or trace integrity verification failed');
  return { latestPath, snapshotPath, reportSha256: digest, synthesis };
}

async function postPacketToBridge(packet) {
  const res = await fetch(BRIDGE_URL, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify(packet)
  });
  const raw = await res.text();
  if (!res.ok) throw new Error(`Bridge POST HTTP ${res.status}: ${raw.slice(0, 500)}`);
  return JSON.parse(raw);
}

async function runCycle(cycle) {
  const bridgeOrigin = new URL(BRIDGE_URL).origin;
  const bridgeOk = await isHttpAlive(`${bridgeOrigin}/health`);
  if (!bridgeOk) ensureBridgeRunning();

  const llamaOk = await isHttpAlive(`${LLAMA_URL}/slots`);
  if (!llamaOk) ensureLlamaRunning();

  if (!bridgeOk || !llamaOk) await new Promise((resolve) => setTimeout(resolve, 2500));

  let chain = { valid: false, count: 0, headSha256: null };
  try {
    chain = verifyLedgerChain(await fetchBridgeLedger(BRIDGE_URL));
  } catch (err) {
    log('Ledger read warning', { error: err.message });
  }

  let cycleResult = null;
  if (AUTO_ADVANCE) {
    const goal = deriveNextGoal(cycle);
    log(`Starting four-lane autonomous advancement cycle #${cycle}`, { goal, maxParallel: MAX_PARALLEL, model: MODEL });
    const result = await runUnifiedField({
      goal,
      invokeAdapter,
      adapterId: 'ollama-local',
      model: MODEL,
      maxParallel: MAX_PARALLEL
    });

    const persisted = persistRunReport(goal, result);
    let receipt = null;
    if (result.qualityGate && result.qualityGate.passed) {
      receipt = await postPacketToBridge({
        claimed_author: 'fieldcore-watchdog',
        role: 'autonomous_four_lane_advancement',
        summary: `Cycle #${cycle} status=${result.status} qualityGate=passed traceHead=${result.traceHead || 'n/a'} reportSha256=${persisted.reportSha256}`,
        next_action: persisted.synthesis,
        requires_human_approval: true,
        approved: false,
        approved_by: null
      });
      try {
        chain = verifyLedgerChain(await fetchBridgeLedger(BRIDGE_URL));
      } catch (err) {
        log('Post-receipt ledger verification warning', { error: err.message });
      }
    }

    const bundle = exportBundle(persisted.latestPath);
    const bundleVerification = verifyBundle(bundle.outFile);
    if (!bundleVerification.valid) throw new Error('Exported proof bundle failed SHA-256 verification');

    cycleResult = {
      cycle,
      status: result.status,
      qualityGatePassed: Boolean(result.qualityGate && result.qualityGate.passed),
      reportSha256: persisted.reportSha256,
      reportIntegrityVerified: true,
      bridgePacketSha256: receipt ? receipt.packet_sha256 : null,
      approvalPending: Boolean(receipt),
      bundleSha256: bundle.bundleSha256,
      bundleIntegrityVerified: bundleVerification.valid,
      traceHead: result.traceHead || null
    };
  }

  const state = {
    updatedAt: new Date().toISOString(),
    cycle,
    model: MODEL,
    maxParallel: MAX_PARALLEL,
    llamaAlive: await isHttpAlive(`${LLAMA_URL}/slots`),
    bridgeAlive: await isHttpAlive(`${bridgeOrigin}/health`),
    ledgerChain: chain,
    lastAdvancement: cycleResult
  };

  fs.mkdirSync(path.dirname(STATE_FILE), { recursive: true });
  fs.writeFileSync(STATE_FILE, JSON.stringify(state, null, 2), 'utf8');
  log(`Cycle #${cycle} complete`, state);
}

async function main() {
  let cycle = 1;
  try {
    const previousState = JSON.parse(fs.readFileSync(STATE_FILE, 'utf8'));
    if (Number.isInteger(previousState.cycle) && previousState.cycle >= 1) cycle = previousState.cycle + 1;
  } catch {}
  log('HeavenzFire Autonomous Watchdog online', {
    intervalMs: INTERVAL_MS,
    maxCycles: MAX_CYCLES,
    autoAdvance: AUTO_ADVANCE,
    maxParallel: MAX_PARALLEL,
    model: MODEL
  });
  while (true) {
    try {
      await runCycle(cycle);
    } catch (err) {
      log(`Cycle #${cycle} error`, { error: err.message });
    }
    if (MAX_CYCLES > 0 && cycle >= MAX_CYCLES) break;
    cycle += 1;
    await new Promise((resolve) => setTimeout(resolve, INTERVAL_MS));
  }
  log('Watchdog bounded run finished.');
}

main();
