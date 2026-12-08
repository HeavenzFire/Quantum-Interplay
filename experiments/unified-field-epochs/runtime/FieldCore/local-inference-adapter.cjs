'use strict';

const INFERENCE_URL = process.env.HF_UNIFIED_FIELD_INFERENCE_URL || 'http://127.0.0.1:11801';
const DEFAULT_MODEL = process.env.HF_UNIFIED_FIELD_MODEL || 'heavenzfire-qwen-0.5b';

async function invokeAdapter(adapterId, { prompt, model } = {}) {
  const endpoint = new URL(INFERENCE_URL);
  if (endpoint.protocol !== 'http:' || !['127.0.0.1', 'localhost'].includes(endpoint.hostname)) {
    throw new Error('Unified Field inference adapter is restricted to loopback HTTP');
  }
  if (typeof prompt !== 'string' || !prompt.trim()) throw new TypeError('Inference prompt is required');

  const response = await fetch(endpoint.origin + '/v1/chat/completions', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify({
      model: model || DEFAULT_MODEL,
      messages: [{ role: 'user', content: prompt }],
      stream: false,
      max_tokens: 256,
      temperature: 0.2
    })
  });

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = data.error && data.error.message ? data.error.message : JSON.stringify(data.error || {});
    throw new Error('Local inference HTTP ' + response.status + ': ' + String(detail).slice(0, 400));
  }

  const choice = data.choices && data.choices[0];
  const output = choice && choice.message && choice.message.content;
  if (typeof output !== 'string' || !output.trim()) {
    throw new Error('Local inference returned no usable text');
  }

  return {
    adapter: adapterId || 'unified-local-runtime',
    model: data.model || model || DEFAULT_MODEL,
    response: output,
    finishReason: choice.finish_reason || 'unknown'
  };
}

module.exports = { invokeAdapter };
