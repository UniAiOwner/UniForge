import {
  CATALOGUE_VERSION,
  CONTRACT_SCHEMA_VERSION,
  TRUSTED_COMPONENT_CATALOGUE,
  type ExperienceLevel,
  type OperationType,
  type RegisteredComponent,
  type RuntimeDisposition,
} from './generated_contracts.ts';

export const WEB_PLATFORM_ID = 'web_react' as const;

export type WebFallbackReason =
  | 'VERSION_MISMATCH'
  | 'UNVALIDATED_DISPOSITION'
  | 'CONTEXT_STALE'
  | 'PLATFORM_UNSUPPORTED'
  | 'COMPONENT_UNREGISTERED'
  | 'CAPABILITY_VIOLATION'
  | 'AUTH_INVALID';

export interface WebContinuityState {
  readonly taskReference: string;
  readonly userEnteredDrafts: Readonly<Record<string, string>>;
  readonly focusTargetId: string | null;
  readonly scrollAnchorId: string | null;
  readonly currentProgress: number;
}

export interface WebProposalOperation {
  readonly operationId: string;
  readonly targetComponentId: string;
  readonly operationType: OperationType;
  readonly variant?: string;
  readonly propertyUpdates?: Readonly<Record<string, string | number | boolean>>;
  readonly priorityRank?: number;
  readonly expanded?: boolean;
  readonly annotation?: string;
}

export interface WebConfirmationEnvelope {
  readonly confirmedByUser: boolean;
  readonly confirmationToken: string;
  readonly confirmedAtEpochMs: number;
  readonly expiresAtEpochMs: number;
}

export interface WebRuntimeInput {
  readonly schemaVersion: string;
  readonly catalogueVersion: string;
  readonly proposalId: string;
  readonly disposition: RuntimeDisposition;
  readonly targetLevel: ExperienceLevel;
  readonly taskReference: string;
  readonly contextExpiresAtEpochMs: number;
  readonly nowEpochMs: number;
  readonly reducedMotionRequested?: boolean;
  readonly fontScale?: number;
  readonly operations: readonly WebProposalOperation[];
  readonly confirmationEnvelope?: WebConfirmationEnvelope | null;
}

export interface WebRenderOperation {
  readonly operationId: string;
  readonly componentId: string;
  readonly componentType: string;
  readonly operationType: OperationType;
  readonly variant: string | null;
  readonly propertyUpdates: Readonly<Record<string, string | number | boolean>>;
  readonly priorityRank: number | null;
  readonly expanded: boolean | null;
  readonly annotation: string | null;
}

export interface WebRenderPlan {
  readonly proposalId: string;
  readonly appliedLevel: ExperienceLevel;
  readonly platform: typeof WEB_PLATFORM_ID;
  readonly operations: readonly WebRenderOperation[];
  readonly continuity: WebContinuityState;
}

export interface WebRuntimeState {
  readonly activeLevel: ExperienceLevel;
  readonly pinnedLevel: ExperienceLevel | null;
  readonly reducedMotion: boolean;
  readonly fontScale: number;
  readonly continuity: WebContinuityState;
  readonly activePlan: WebRenderPlan | null;
}

export type WebDecision =
  | {
      readonly kind: 'Applied';
      readonly renderPlan: WebRenderPlan;
      readonly continuity: WebContinuityState;
      readonly nextState: WebRuntimeState;
    }
  | {
      readonly kind: 'FallbackL0';
      readonly reason: WebFallbackReason;
      readonly detail: string;
      readonly continuity: WebContinuityState;
      readonly nextState: WebRuntimeState;
    };

const EXPERIENCE_RANK: Readonly<Record<ExperienceLevel, number>> = {
  L0: 0,
  L1: 1,
  L2: 2,
};

const ALLOWED_DISPOSITIONS: ReadonlySet<RuntimeDisposition> = new Set([
  'ACCEPT',
  'ACCEPT_WITH_RESTRICTIONS',
]);

function parseMajorVersion(version: string): number | null {
  const parts = version.split('.');
  if (parts.length === 0 || !/^\d+$/.test(parts[0])) {
    return null;
  }
  return Number.parseInt(parts[0], 10);
}

function fallbackL0(
  currentState: WebRuntimeState,
  reason: WebFallbackReason,
  detail: string,
): WebDecision {
  return {
    kind: 'FallbackL0',
    reason,
    detail,
    continuity: currentState.continuity,
    nextState: revertWebToL0(currentState),
  };
}

function isConfirmationEnvelopeValid(
  envelope: WebConfirmationEnvelope | null | undefined,
  nowEpochMs: number,
): boolean {
  if (!envelope || !envelope.confirmedByUser) {
    return false;
  }
  if (envelope.confirmationToken.trim().length === 0) {
    return false;
  }
  if (
    !Number.isFinite(envelope.confirmedAtEpochMs) ||
    !Number.isFinite(envelope.expiresAtEpochMs)
  ) {
    return false;
  }
  return envelope.confirmedAtEpochMs <= nowEpochMs && nowEpochMs < envelope.expiresAtEpochMs;
}

/**
 * Reverts the web runtime state to deterministic baseline L0 while preserving
 * task continuity, drafts, focus/scroll anchors, and accessibility preferences.
 */
export function revertWebToL0(state: WebRuntimeState): WebRuntimeState {
  return {
    ...state,
    activeLevel: 'L0',
    activePlan: null,
  };
}

/**
 * Evaluates a validated adaptive UI proposal for the web_react target runtime.
 * Fails closed to FallbackL0 on version mismatch, unvalidated disposition,
 * stale context, unsupported platform, unregistered/invalid component, or invalid L2 auth.
 */
export function evaluateWebProposal(
  input: WebRuntimeInput,
  currentState: WebRuntimeState,
  catalogue: readonly RegisteredComponent[] = TRUSTED_COMPONENT_CATALOGUE,
): WebDecision {
  const expectedSchemaMajor = parseMajorVersion(CONTRACT_SCHEMA_VERSION);
  const actualSchemaMajor = parseMajorVersion(input.schemaVersion);
  const expectedCatalogueMajor = parseMajorVersion(CATALOGUE_VERSION);
  const actualCatalogueMajor = parseMajorVersion(input.catalogueVersion);

  if (
    actualSchemaMajor === null ||
    actualSchemaMajor !== expectedSchemaMajor ||
    actualCatalogueMajor === null ||
    actualCatalogueMajor !== expectedCatalogueMajor
  ) {
    return fallbackL0(
      currentState,
      'VERSION_MISMATCH',
      `Incompatible contract/catalogue version: schema=${input.schemaVersion}, catalogue=${input.catalogueVersion}`,
    );
  }

  if (!ALLOWED_DISPOSITIONS.has(input.disposition)) {
    return fallbackL0(
      currentState,
      'UNVALIDATED_DISPOSITION',
      `Disposition '${input.disposition}' is not permitted for runtime application`,
    );
  }

  if (input.taskReference !== currentState.continuity.taskReference) {
    return fallbackL0(
      currentState,
      'CONTEXT_STALE',
      `Task reference mismatch: expected '${currentState.continuity.taskReference}', got '${input.taskReference}'`,
    );
  }

  if (
    !Number.isFinite(input.nowEpochMs) ||
    !Number.isFinite(input.contextExpiresAtEpochMs) ||
    input.nowEpochMs >= input.contextExpiresAtEpochMs
  ) {
    return fallbackL0(
      currentState,
      'CONTEXT_STALE',
      'Proposal context has expired or has invalid timestamps',
    );
  }

  if (
    currentState.pinnedLevel === 'L0' ||
    (currentState.pinnedLevel !== null &&
      EXPERIENCE_RANK[input.targetLevel] > EXPERIENCE_RANK[currentState.pinnedLevel])
  ) {
    return fallbackL0(
      currentState,
      'CONTEXT_STALE',
      `Target level '${input.targetLevel}' exceeds pinned level '${currentState.pinnedLevel}'`,
    );
  }

  if (currentState.reducedMotion && input.reducedMotionRequested === false) {
    return fallbackL0(
      currentState,
      'CONTEXT_STALE',
      'Proposal conflicts with user reducedMotion preference',
    );
  }

  if (
    input.fontScale !== undefined &&
    (!Number.isFinite(input.fontScale) || Math.abs(input.fontScale - currentState.fontScale) > 0.05)
  ) {
    return fallbackL0(
      currentState,
      'CONTEXT_STALE',
      `Proposal fontScale ${String(input.fontScale)} conflicts with runtime fontScale ${String(currentState.fontScale)}`,
    );
  }

  const componentById = new Map<string, RegisteredComponent>();
  for (const component of catalogue) {
    componentById.set(component.componentId, component);
  }

  const renderOperations: WebRenderOperation[] = [];
  for (const op of input.operations) {
    const component = componentById.get(op.targetComponentId);
    if (
      !component ||
      component.lifecycleStatus !== 'active' ||
      !component.sharedConformanceEvidenced
    ) {
      return fallbackL0(
        currentState,
        'COMPONENT_UNREGISTERED',
        `Component '${op.targetComponentId}' is missing, inactive, or lacks shared conformance evidence`,
      );
    }

    if (!component.platformSupport.includes(WEB_PLATFORM_ID)) {
      return fallbackL0(
        currentState,
        'PLATFORM_UNSUPPORTED',
        `Component '${op.targetComponentId}' does not support '${WEB_PLATFORM_ID}'`,
      );
    }

    if (!component.capability.allowedDimensions.includes(op.operationType)) {
      return fallbackL0(
        currentState,
        'CAPABILITY_VIOLATION',
        `Operation '${op.operationType}' is not allowed on '${op.targetComponentId}'`,
      );
    }

    if (
      op.variant !== undefined &&
      !component.capability.allowedVariants.includes(op.variant)
    ) {
      return fallbackL0(
        currentState,
        'CAPABILITY_VIOLATION',
        `Variant '${op.variant}' is not allowed on '${op.targetComponentId}'`,
      );
    }

    if (
      EXPERIENCE_RANK[input.targetLevel] >
      EXPERIENCE_RANK[component.capability.maxExperienceLevel]
    ) {
      return fallbackL0(
        currentState,
        'CAPABILITY_VIOLATION',
        `Target level '${input.targetLevel}' exceeds maxExperienceLevel '${component.capability.maxExperienceLevel}' for '${op.targetComponentId}'`,
      );
    }

    if (op.propertyUpdates) {
      for (const propKey of Object.keys(op.propertyUpdates)) {
        if (
          component.capability.protectedProperties.includes(propKey) ||
          !component.capability.allowedProperties.includes(propKey)
        ) {
          return fallbackL0(
            currentState,
            'CAPABILITY_VIOLATION',
            `Property '${propKey}' cannot be mutated on '${op.targetComponentId}'`,
          );
        }
      }
    }

    renderOperations.push({
      operationId: op.operationId,
      componentId: component.componentId,
      componentType: component.componentType,
      operationType: op.operationType,
      variant: op.variant ?? null,
      propertyUpdates: op.propertyUpdates ?? {},
      priorityRank: op.priorityRank ?? null,
      expanded: op.expanded ?? null,
      annotation: op.annotation ?? null,
    });
  }

  if (
    input.targetLevel === 'L2' &&
    !isConfirmationEnvelopeValid(input.confirmationEnvelope, input.nowEpochMs)
  ) {
    return fallbackL0(
      currentState,
      'AUTH_INVALID',
      'L2 proposal requires a valid, non-expired user confirmation envelope',
    );
  }

  const renderPlan: WebRenderPlan = {
    proposalId: input.proposalId,
    appliedLevel: input.targetLevel,
    platform: WEB_PLATFORM_ID,
    operations: renderOperations,
    continuity: currentState.continuity,
  };

  return {
    kind: 'Applied',
    renderPlan,
    continuity: currentState.continuity,
    nextState: {
      ...currentState,
      activeLevel: input.targetLevel,
      activePlan: renderPlan,
    },
  };
}
