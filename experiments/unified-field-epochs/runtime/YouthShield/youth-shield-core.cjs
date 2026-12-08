'use strict';
const crypto = require('node:crypto');
const CATEGORIES = new Set(['immediate_danger','suspected_abuse','exploitation_concern','missing_youth','urgent_welfare','other']);
const URGENCIES = new Set(['immediate','urgent','routine']);
const SOURCES = new Set(['youth_self_report','family_guardian','authorized_school','authorized_provider','authorized_community_partner']);
const GENESIS_HASH = '0'.repeat(64);
function assertExactKeys(value, allowed, label) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new TypeError(label + ' must be an object');
  const unknown = Object.keys(value).filter((key) => !allowed.includes(key));
  if (unknown.length) throw new TypeError(label + ' contains unsupported fields: ' + unknown.join(', '));
}
function createIntakeRecord(input, now = new Date()) {
  assertExactKeys(input, ['category','reportedUrgency','source'], 'intake');
  if (!CATEGORIES.has(input.category)) throw new TypeError('Unsupported safeguarding category');
  if (!URGENCIES.has(input.reportedUrgency)) throw new TypeError('reportedUrgency must be immediate, urgent, or routine');
  if (!SOURCES.has(input.source)) throw new TypeError('Unsupported intake source');
  if (!(now instanceof Date) || Number.isNaN(now.getTime())) throw new TypeError('now must be a valid Date');
  const immediate = input.reportedUrgency === 'immediate';
  return Object.freeze({
    schema:'heavenzfire.youth-shield.intake.v1',
    caseId:crypto.randomUUID(),
    receivedAt:now.toISOString(),
    category:input.category,
    reportedUrgency:input.reportedUrgency,
    source:input.source,
    status:'pending_human_review',
    requiresHumanReview:true,
    modelDecision:false,
    routing:immediate?'immediate_human_escalation':input.reportedUrgency==='urgent'?'priority_human_review':'standard_human_review',
    immediateSafetyInstruction:immediate?'If anyone is in immediate danger, contact emergency services now. Do not wait for this software.':null
  });
}
function createAuditEvent(record, previousHash = GENESIS_HASH) {
  if (!record || record.schema !== 'heavenzfire.youth-shield.intake.v1') throw new TypeError('A valid Youth Shield intake record is required');
  if (!/^[a-f0-9]{64}$/.test(previousHash)) throw new TypeError('previousHash must be a SHA-256 hex digest');
  const event = {
    schema:'heavenzfire.youth-shield.audit.v1',
    caseId:record.caseId,
    receivedAt:record.receivedAt,
    category:record.category,
    reportedUrgency:record.reportedUrgency,
    source:record.source,
    status:record.status,
    previousHash
  };
  const digest=crypto.createHash('sha256').update(JSON.stringify(event)).digest('hex');
  return Object.freeze({...event,digest});
}
function verifyAuditChain(events) {
  if (!Array.isArray(events)) return {valid:false,reason:'events_not_array',count:0};
  let previousHash=GENESIS_HASH;
  for (let index=0;index<events.length;index+=1) {
    const event=events[index];
    if (!event || event.previousHash!==previousHash) return {valid:false,reason:'chain_link_mismatch',index};
    const {digest,...body}=event;
    const expected=crypto.createHash('sha256').update(JSON.stringify(body)).digest('hex');
    if (digest!==expected) return {valid:false,reason:'event_digest_mismatch',index};
    previousHash=digest;
  }
  return {valid:true,count:events.length,headSha256:previousHash};
}
module.exports={CATEGORIES,URGENCIES,SOURCES,GENESIS_HASH,createIntakeRecord,createAuditEvent,verifyAuditChain};
