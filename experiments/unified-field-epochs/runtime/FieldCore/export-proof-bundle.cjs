'use strict';

const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');

function canonicalize(val) {
  if (val === null || typeof val !== 'object') return JSON.stringify(val);
  if (Array.isArray(val)) return `[${val.map(canonicalize).join(',')}]`;
  return `{${Object.keys(val).sort().map((k) => `${JSON.stringify(k)}:${canonicalize(val[k])}`).join(',')}}`;
}

function sha256(str) {
  return crypto.createHash('sha256').update(str).digest('hex');
}

function exportBundle(reportPath = path.join(__dirname, 'reports', 'latest-run.json')) {
  const report = JSON.parse(fs.readFileSync(reportPath, 'utf8'));
  const payload = {
    schema: 'hf-sovereign-proof-bundle-v1',
    exportedAt: new Date().toISOString(),
    goal: report.goal || null,
    depth: report.depth || 1,
    model: report.model || null,
    qualityGate: report.qualityGate || null,
    safety: report.safety || null,
    integrity: report.integrity || null,
    bridgeReceipt: report.bridgeReceipt || null,
    approvalSync: report.approvalSync || null,
    synthesis: report.synthesis || null
  };
  const bundleSha256 = sha256(canonicalize(payload));
  const bundle = { ...payload, bundleSha256 };

  const outDir = path.join(__dirname, 'reports', 'bundles');
  fs.mkdirSync(outDir, { recursive: true });
  const outFile = path.join(outDir, `proof-${Date.now()}-${bundleSha256.slice(0, 12)}.json`);
  fs.writeFileSync(outFile, JSON.stringify(bundle, null, 2), 'utf8');
  return { outFile, bundleSha256 };
}

function verifyBundle(bundlePath) {
  const raw = JSON.parse(fs.readFileSync(bundlePath, 'utf8'));
  const { bundleSha256, ...payload } = raw;
  const recomputed = sha256(canonicalize(payload));
  return {
    valid: recomputed === bundleSha256,
    bundleSha256,
    recomputed
  };
}

if (require.main === module) {
  const args = process.argv.slice(2);
  if (args[0] === '--verify' && args[1]) {
    console.log(JSON.stringify(verifyBundle(args[1]), null, 2));
  } else {
    console.log(JSON.stringify(exportBundle(args[0]), null, 2));
  }
}

module.exports = { exportBundle, verifyBundle };
