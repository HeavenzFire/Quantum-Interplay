'use strict';

const fs = require('node:fs');
const path = require('node:path');
const { fetchBridgeLedger, verifyLedgerChain } = require('./bridge-approval-sync.cjs');
const { verifyBundle } = require('./export-proof-bundle.cjs');

async function main() {
  const llamaUrl = process.env.HF_UNIFIED_FIELD_INFERENCE_URL || 'http://127.0.0.1:11801';
  const bridgeUrl = process.env.HF_BRIDGE_URL || 'http://127.0.0.1:18805/packet';

  const status = {
    timestamp: new Date().toISOString(),
    llamaServer: { url: llamaUrl, ok: false, slots: 0, nCtx: null },
    bridgeLedger: { url: bridgeUrl, ok: false, valid: false, count: 0, headSha256: null },
    proofBundles: { total: 0, valid: 0, invalid: [] }
  };

  try {
    const res = await fetch(`${llamaUrl}/slots`);
    if (res.ok) {
      const slots = await res.json();
      status.llamaServer = {
        url: llamaUrl,
        ok: true,
        slots: Array.isArray(slots) ? slots.length : 0,
        nCtx: Array.isArray(slots) && slots[0] ? slots[0].n_ctx : null
      };
    }
  } catch (err) {
    status.llamaServer.error = err.message;
  }

  try {
    const packets = await fetchBridgeLedger(bridgeUrl);
    const chain = verifyLedgerChain(packets);
    status.bridgeLedger = {
      url: bridgeUrl,
      ok: true,
      valid: chain.valid,
      count: chain.count,
      headSha256: chain.headSha256 || null
    };
  } catch (err) {
    status.bridgeLedger.error = err.message;
  }

  const bundlesDir = path.join(__dirname, 'reports', 'bundles');
  if (fs.existsSync(bundlesDir)) {
    const files = fs.readdirSync(bundlesDir).filter((f) => f.endsWith('.json'));
    status.proofBundles.total = files.length;
    for (const file of files) {
      const check = verifyBundle(path.join(bundlesDir, file));
      if (check.valid) status.proofBundles.valid += 1;
      else status.proofBundles.invalid.push(file);
    }
  }

  console.log(JSON.stringify(status, null, 2));
}

main();
