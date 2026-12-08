'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {GENESIS_HASH,createIntakeRecord,createAuditEvent,verifyAuditChain}=require('./youth-shield-core.cjs');
test('creates data-minimized intake and requires human review',()=>{
 const r=createIntakeRecord({category:'urgent_welfare',reportedUrgency:'urgent',source:'authorized_school'},new Date('2026-11-28T12:00:00.000Z'));
 assert.equal(r.status,'pending_human_review'); assert.equal(r.requiresHumanReview,true); assert.equal(r.modelDecision,false); assert.equal(r.routing,'priority_human_review');
 assert.deepEqual(Object.keys(r).sort(),['caseId','category','immediateSafetyInstruction','modelDecision','receivedAt','reportedUrgency','requiresHumanReview','routing','schema','source','status'].sort());
});
test('immediate reports escalate and show emergency instruction',()=>{
 const r=createIntakeRecord({category:'immediate_danger',reportedUrgency:'immediate',source:'youth_self_report'});
 assert.equal(r.routing,'immediate_human_escalation'); assert.match(r.immediateSafetyInstruction,/contact emergency services now/i);
});
test('rejects free text and identifying fields',()=>{
 assert.throws(()=>createIntakeRecord({category:'other',reportedUrgency:'routine',source:'family_guardian',childName:'Synthetic Test'}),/unsupported fields/i);
 assert.throws(()=>createIntakeRecord({category:'other',reportedUrgency:'routine',source:'family_guardian',narrative:'test'}),/unsupported fields/i);
});
test('rejects invalid categories, urgency, and source',()=>{
 assert.throws(()=>createIntakeRecord({category:'unverified_accusation',reportedUrgency:'urgent',source:'authorized_school'}));
 assert.throws(()=>createIntakeRecord({category:'other',reportedUrgency:'critical',source:'authorized_school'}));
 assert.throws(()=>createIntakeRecord({category:'other',reportedUrgency:'routine',source:'anonymous_internet'}));
});
test('creates and verifies metadata-only tamper-evident audit chain',()=>{
 const a=createIntakeRecord({category:'missing_youth',reportedUrgency:'immediate',source:'authorized_provider'});
 const b=createIntakeRecord({category:'urgent_welfare',reportedUrgency:'urgent',source:'family_guardian'});
 const e1=createAuditEvent(a); const e2=createAuditEvent(b,e1.digest);
 assert.equal(e1.previousHash,GENESIS_HASH); assert.equal(verifyAuditChain([e1,e2]).valid,true);
 assert.equal(verifyAuditChain([e1,{...e2,category:'other'}]).valid,false);
});
test('rejects broken audit link',()=>{
 const r=createIntakeRecord({category:'other',reportedUrgency:'routine',source:'authorized_community_partner'});
 const e=createAuditEvent(r); assert.equal(verifyAuditChain([{...e,previousHash:'f'.repeat(64)}]).reason,'chain_link_mismatch');
});
