'use strict';

const { createEnvelope } = require('../PropagationFabric/fabric-envelope.cjs');
const { buildQuadruplePlan } = require('../PropagationFabric/quadruple-planner.cjs');
const { runBraidedPipeline } = require('../BraidedPipeline/braided-pipeline.cjs');
const { redactSensitive, detectPromptInjection } = require('../SovereigntyLab/src/sovereignty-lab.cjs');
const { LANE_BINDINGS } = require('./seraphim-777.cjs');
const { createTaskRecord } = require('./shared-task-contract.cjs');

const LANES = Object.freeze([
  { id: 'architecture', title: 'Architecture', instruction: 'Identify one concrete component boundary relevant to the goal. Name its input, output, and one dependency. If evidence does not identify a component, say so explicitly; do not invent a filename or restate the goal.' },
  { id: 'implementation', title: 'Implementation', instruction: 'Propose one smallest reversible code change and one specific acceptance check. Do not claim the change was made. If repository evidence is insufficient, state what must be inspected.' },
  { id: 'security', title: 'Security', instruction: 'Identify one concrete trust boundary, the asset it protects, and one negative test that must be denied. Separate observed controls from assumptions.' },
  { id: 'verification', title: 'Verification', instruction: 'Specify one falsifiable test with an exact observable pass condition and failure condition. Prefer a command, endpoint, status, or hash that can actually be checked.' }
]);

function validateGoal(goal) {
  if (typeof goal !== 'string' || !goal.trim()) throw new TypeError('goal must be a non-empty string');
  if (goal.length > 12000) throw new RangeError('goal exceeds 12000 characters');
  return goal.trim();
}

function isRefusal(text) {
  return /^(i can(?:not|'t) fulfill this request|i can(?:not|'t) help with (?:that|this request)|i'm sorry,? but i can(?:not|'t)|i can't assist with|i cannot assist with)/i.test(String(text || '').trim());
}

function buildUnifiedFieldPlan(goal, policy = {}) {
  const cleanGoal = validateGoal(goal);
  const decomposition = buildQuadruplePlan({
    rootTask: cleanGoal,
    policy: { maxDepth: 1, maxTotalNodes: 5, maxChildrenPerNode: 4, maxConcurrentWorkers: 16, maxRetries: 0, ...policy }
  });
  const taskRecord = createTaskRecord({
    source: 'unified-field',
    goal: cleanGoal,
    metadata: { planSchema: 'heavenzfire.unified-field-plan.v1', strategy: 'bounded-four-lane-braid' }
  });
  return {
    schema: 'heavenzfire.unified-field-plan.v1',
    strategy: 'bounded-four-lane-braid',
    executionStarted: false,
    goal: cleanGoal,
    taskRecord,
    lanes: LANES.map((lane) => ({ ...lane })),
    decomposition
  };
}

async function runUnifiedField({ goal, invokeAdapter, adapterId = 'ollama-local', model, maxParallel = 16, allowFlaggedInjection = false }) {
  const cleanGoal = validateGoal(goal);
  if (typeof invokeAdapter !== 'function') throw new TypeError('invokeAdapter function is required');
  if (!Number.isInteger(maxParallel) || maxParallel < 1 || maxParallel > 16) throw new RangeError('maxParallel must be 1..16');

  const redaction = redactSensitive(cleanGoal);
  const injection = detectPromptInjection(cleanGoal);
  const plan = buildUnifiedFieldPlan(redaction.text);
  const envelope = createEnvelope({
    type: 'task',
    source: 'heavenzfire-unified-field',
    target: 'local-orchestrator',
    payload: { goal: redaction.text, taskId: plan.taskRecord.taskId, laneIds: LANES.map((lane) => lane.id), policy: 'bounded-four-lane-braid' },
    ttlMs: 5 * 60 * 1000
  });
  const safety = {
    policy: 'hf-sovereignty-heuristic-v1',
    redactionFindings: redaction.findings,
    promptInjection: injection,
    reviewRequired: injection.flagged && allowFlaggedInjection !== true
  };
  if (safety.reviewRequired) {
    return { ok: false, status: 'review_required', executionStarted: false, plan, envelopeId: envelope.id, safety };
  }

  const stages = LANES.map((lane) => ({
    id: lane.id,
    handler: lane.id,
    agent: LANE_BINDINGS[lane.id],
    after: [],
    prompt: 'HF lane=' + lane.title + '. ' + lane.instruction +
      '\nAnswer in one sentence, maximum 18 words. No preamble. Goal: ' + redaction.text
  }));
  stages.push({
    id: 'synthesis',
    handler: 'synthesis',
    agent: LANE_BINDINGS.synthesis,
    after: LANES.map((lane) => lane.id),
    includeDependencies: true,
    prompt: 'Synthesize the four notes into one concrete next engineering action. State the component or boundary, the smallest reversible change, and one exact verification check. Explicitly label unknowns; do not invent repository facts, claim changes were executed, or repeat the goal. Maximum 55 words.'
  });

  const handlers = {};
  for (const stage of stages) {
    handlers[stage.id] = async ({ dependencies }) => {
      let prompt = stage.prompt;
      if (stage.includeDependencies) {
        const compactDependencies = Object.entries(dependencies).map(([key, value]) => JSON.stringify({
          lane: key,
          response: String(value && value.response || '').slice(0, 90),
          finishReason: value && value.finishReason || 'unknown'
        }));
        prompt += '\nNotes:\n' + compactDependencies.join('\n');
      }
      const output = await invokeAdapter(adapterId, { prompt, model });
      return { ...output, agent: stage.agent, lane: stage.id };
    };
  }

  const result = await runBraidedPipeline({
    stages,
    handlers,
    input: { goal: redaction.text, taskId: plan.taskRecord.taskId, envelopeId: envelope.id },
    maxParallel
  });
  const rejectedLanes = LANES.filter((lane) => {
    const laneResult = result.results && result.results[lane.id];
    const text = String(laneResult && laneResult.response || '').trim();
    return !text || isRefusal(text) || (laneResult && laneResult.finishReason === 'length');
  }).map((lane) => lane.id);
  const truncatedLanes = LANES.filter((lane) => result.results && result.results[lane.id] && result.results[lane.id].finishReason === 'length').map((lane) => lane.id);
  const synthesisResult = result.results && result.results.synthesis;
  const synthesisText = String(synthesisResult && synthesisResult.response || '').trim();
  const synthesisTruncated = Boolean(synthesisResult && synthesisResult.finishReason === 'length');
  const synthesisRefusal = isRefusal(synthesisText);
  const synthesisRejected = !synthesisText || synthesisRefusal || synthesisTruncated;
  const qualityGate = {
    passed: result.ok && rejectedLanes.length === 0 && !synthesisRejected,
    rejectedLanes,
    truncatedLanes,
    synthesisRejected,
    synthesisRefusal,
    synthesisTruncated,
    policy: 'all-four-lanes-and-synthesis-must-return-usable-non-refusal-untruncated-output'
  };
  const pipelineOk = result.ok;
  const ok = pipelineOk && qualityGate.passed;
  return { ...result, ok, pipelineOk, status: !pipelineOk ? 'failed' : qualityGate.passed ? 'completed' : 'review_required', qualityGate, executionStarted: true, plan, envelopeId: envelope.id, safety };
}

module.exports = { LANES, validateGoal, isRefusal, buildUnifiedFieldPlan, runUnifiedField };
