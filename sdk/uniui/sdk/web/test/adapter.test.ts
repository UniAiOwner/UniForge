import { describe, it } from 'node:test';
import assert from 'node:assert/strict';

import {
  evaluateWebProposal,
  revertWebToL0,
  type WebContinuityState,
  type WebRuntimeInput,
  type WebRuntimeState,
} from '../src/adapter.ts';
import {
  CATALOGUE_VERSION,
  CONTRACT_SCHEMA_VERSION,
  TRUSTED_COMPONENT_CATALOGUE,
  type RegisteredComponent,
} from '../src/generated_contracts.ts';

function makeContinuity(): WebContinuityState {
  return {
    taskReference: 'task-invoice-1042',
    userEnteredDrafts: {
      customerNote: 'Deliver after 5 PM',
      discountCode: 'FESTIVE10',
    },
    focusTargetId: 'field-discount-code',
    scrollAnchorId: 'section-line-items',
    currentProgress: 0.65,
  };
}

function makeBaseState(overrides: Partial<WebRuntimeState> = {}): WebRuntimeState {
  return {
    activeLevel: 'L0',
    pinnedLevel: null,
    reducedMotion: false,
    fontScale: 1.0,
    continuity: makeContinuity(),
    activePlan: null,
    ...overrides,
  };
}

function makeBaseInput(overrides: Partial<WebRuntimeInput> = {}): WebRuntimeInput {
  return {
    schemaVersion: CONTRACT_SCHEMA_VERSION,
    catalogueVersion: CATALOGUE_VERSION,
    proposalId: 'prop-web-001',
    disposition: 'ACCEPT',
    targetLevel: 'L1',
    taskReference: 'task-invoice-1042',
    contextExpiresAtEpochMs: 2_000_000,
    nowEpochMs: 1_000_000,
    reducedMotionRequested: false,
    fontScale: 1.0,
    operations: [
      {
        operationId: 'op-1',
        targetComponentId: 'UniPanel',
        operationType: 'variant',
        variant: 'Elevated',
        propertyUpdates: {
          variant: 'Elevated',
        },
      },
    ],
    ...overrides,
  };
}

const WEB_ENABLED_CATALOGUE: readonly RegisteredComponent[] =
  TRUSTED_COMPONENT_CATALOGUE.map((component) => ({
    ...component,
    platformSupport: [...component.platformSupport, 'web_react'],
  }));

describe('Web Adapter SDK (P5.3)', () => {
  it('explicitly degrades default android_compose-only catalogue to FallbackL0(PLATFORM_UNSUPPORTED)', () => {
    const state = makeBaseState();
    const input = makeBaseInput();

    const decision = evaluateWebProposal(input, state);

    assert.equal(decision.kind, 'FallbackL0');
    assert.equal(decision.reason, 'PLATFORM_UNSUPPORTED');
    assert.deepEqual(decision.continuity, state.continuity);
    assert.equal(decision.nextState.activeLevel, 'L0');
    assert.equal(decision.nextState.activePlan, null);
  });

  it('returns Applied with WebRenderPlan and preserved continuity for web_react-enabled catalogue', () => {
    const state = makeBaseState();
    const input = makeBaseInput();

    const decision = evaluateWebProposal(input, state, WEB_ENABLED_CATALOGUE);

    assert.equal(decision.kind, 'Applied');
    assert.equal(decision.renderPlan.proposalId, 'prop-web-001');
    assert.equal(decision.renderPlan.appliedLevel, 'L1');
    assert.equal(decision.renderPlan.platform, 'web_react');
    assert.equal(decision.renderPlan.operations.length, 1);
    assert.equal(decision.renderPlan.operations[0].componentId, 'UniPanel');
    assert.equal(decision.renderPlan.operations[0].variant, 'Elevated');
    assert.deepEqual(decision.continuity, state.continuity);
    assert.deepEqual(decision.renderPlan.continuity, state.continuity);
    assert.equal(decision.nextState.activeLevel, 'L1');
    assert.deepEqual(decision.nextState.activePlan, decision.renderPlan);
  });

  it('falls back to L0 with UNVALIDATED_DISPOSITION when disposition is REJECT', () => {
    const state = makeBaseState();
    const input = makeBaseInput({ disposition: 'REJECT' });

    const decision = evaluateWebProposal(input, state, WEB_ENABLED_CATALOGUE);

    assert.equal(decision.kind, 'FallbackL0');
    assert.equal(decision.reason, 'UNVALIDATED_DISPOSITION');
    assert.deepEqual(decision.continuity, state.continuity);
    assert.equal(decision.nextState.activeLevel, 'L0');
  });

  it('falls back to L0 with CONTEXT_STALE when runtime is pinned to L0', () => {
    const state = makeBaseState({ pinnedLevel: 'L0' });
    const input = makeBaseInput({ targetLevel: 'L1' });

    const decision = evaluateWebProposal(input, state, WEB_ENABLED_CATALOGUE);

    assert.equal(decision.kind, 'FallbackL0');
    assert.equal(decision.reason, 'CONTEXT_STALE');
    assert.deepEqual(decision.continuity, state.continuity);
    assert.equal(decision.nextState.pinnedLevel, 'L0');
  });

  it('falls back to L0 with CONTEXT_STALE when context is expired', () => {
    const state = makeBaseState();
    const input = makeBaseInput({
      nowEpochMs: 2_500_000,
      contextExpiresAtEpochMs: 2_000_000,
    });

    const decision = evaluateWebProposal(input, state, WEB_ENABLED_CATALOGUE);

    assert.equal(decision.kind, 'FallbackL0');
    assert.equal(decision.reason, 'CONTEXT_STALE');
    assert.deepEqual(decision.continuity, state.continuity);
  });

  it('falls back to L0 with VERSION_MISMATCH on major schema mismatch', () => {
    const state = makeBaseState();
    const input = makeBaseInput({ schemaVersion: '2.0.0' });

    const decision = evaluateWebProposal(input, state, WEB_ENABLED_CATALOGUE);

    assert.equal(decision.kind, 'FallbackL0');
    assert.equal(decision.reason, 'VERSION_MISMATCH');
  });

  it('enforces valid L2 confirmation envelope and fails closed with AUTH_INVALID when missing', () => {
    const state = makeBaseState();
    const missingAuthInput = makeBaseInput({
      targetLevel: 'L2',
      confirmationEnvelope: null,
    });

    const rejected = evaluateWebProposal(missingAuthInput, state, WEB_ENABLED_CATALOGUE);
    assert.equal(rejected.kind, 'FallbackL0');
    assert.equal(rejected.reason, 'AUTH_INVALID');

    const validAuthInput = makeBaseInput({
      targetLevel: 'L2',
      confirmationEnvelope: {
        confirmedByUser: true,
        confirmationToken: 'confirm-tok-991',
        confirmedAtEpochMs: 950_000,
        expiresAtEpochMs: 1_500_000,
      },
    });

    const applied = evaluateWebProposal(validAuthInput, state, WEB_ENABLED_CATALOGUE);
    assert.equal(applied.kind, 'Applied');
    assert.equal(applied.renderPlan.appliedLevel, 'L2');
  });

  it('revertWebToL0 resets activeLevel and activePlan while preserving continuity and preferences', () => {
    const state = makeBaseState({
      reducedMotion: true,
      fontScale: 1.25,
    });
    const applied = evaluateWebProposal(
      makeBaseInput({ reducedMotionRequested: true, fontScale: 1.25 }),
      state,
      WEB_ENABLED_CATALOGUE,
    );
    assert.equal(applied.kind, 'Applied');

    const reverted = revertWebToL0(applied.nextState);
    assert.equal(reverted.activeLevel, 'L0');
    assert.equal(reverted.activePlan, null);
    assert.equal(reverted.reducedMotion, true);
    assert.equal(reverted.fontScale, 1.25);
    assert.deepEqual(reverted.continuity, state.continuity);
  });
});
