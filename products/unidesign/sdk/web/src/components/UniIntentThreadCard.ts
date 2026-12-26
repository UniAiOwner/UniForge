import type { WebRenderOperation } from '../adapter.ts';
import type { RegisteredComponent } from '../generated_contracts.ts';
import {
  escapeHtml,
  resolveWebRenderOperation,
  type UniRenderedMarkup,
} from './types.ts';
import { renderUniSkeleton } from './UniSkeleton.ts';

export const UNI_INTENT_THREAD_PHASES = [
  { id: 'Parsing', label: 'Parsing Intent' },
  { id: 'CheckingEvidence', label: 'Checking Evidence' },
  { id: 'DraftingPlan', label: 'Drafting Plan' },
  { id: 'AwaitingApproval', label: 'Awaiting Approval' },
] as const;

export type UniIntentThreadPhase = (typeof UNI_INTENT_THREAD_PHASES)[number]['id'];

export interface UniIntentThreadCardProps {
  readonly activePhase: UniIntentThreadPhase;
  readonly evidenceSummary?: string;
  readonly reducedMotion?: boolean;
  readonly title?: string;
  readonly operation?: WebRenderOperation | null;
  readonly catalogue?: readonly RegisteredComponent[];
}

export function renderUniIntentThreadCard(
  props: UniIntentThreadCardProps,
): UniRenderedMarkup {
  const title = props.title ?? 'AI Intent Thread';
  const evidenceSummary = props.evidenceSummary ?? 'Workspace verified';
  const reducedMotion = props.reducedMotion ?? false;
  const resolved = resolveWebRenderOperation('UniPanel', props.operation, props.catalogue);

  const activeIndex = UNI_INTENT_THREAD_PHASES.findIndex(
    (phase) => phase.id === props.activePhase,
  );
  const effectiveActiveIndex = activeIndex >= 0 ? activeIndex : 0;

  const phaseRowsHtml = UNI_INTENT_THREAD_PHASES.map((phase, index) => {
    const isDone = index < effectiveActiveIndex;
    const isActive = index === effectiveActiveIndex;
    const modifierClass = isDone
      ? ' uni-intent-thread__phase--done'
      : isActive
        ? ' uni-intent-thread__phase--active'
        : ' uni-intent-thread__phase--pending';
    const stateLabel = isDone ? 'Done' : isActive ? 'Active' : 'Pending';
    const ariaCurrent = isActive ? ' aria-current="step"' : '';
    return `<div class="uni-intent-thread__phase${modifierClass}" role="listitem" data-phase="${phase.id}" data-phase-state="${stateLabel.toLowerCase()}"${ariaCurrent}><span class="uni-intent-thread__phase-label">${escapeHtml(phase.label)}</span><span class="uni-intent-thread__phase-state">${stateLabel}</span></div>`;
  }).join('');

  const footerHtml =
    props.activePhase !== 'AwaitingApproval'
      ? renderUniSkeleton({
          width: '100%',
          height: '8px',
          reducedMotion,
          ariaLabel: 'Processing intent phase',
        }).html
      : `<p class="uni-intent-thread__evidence">${escapeHtml(evidenceSummary)}</p>`;

  const motionAttr = reducedMotion ? ' data-reduced-motion="true"' : '';
  const priorityAttr =
    resolved.priorityRank !== null ? ` data-priority-rank="${resolved.priorityRank}"` : '';
  const variant = resolved.variant ?? 'Standard';
  const panelVariantClass =
    variant === 'Elevated'
      ? ' uni-panel--elevated'
      : variant === 'Subtle'
        ? ' uni-panel--subtle'
        : '';

  const html = `<section class="uni-panel uni-intent-thread${panelVariantClass}" data-component-id="UniIntentThreadCard" data-active-phase="${props.activePhase}" data-variant="${escapeHtml(variant)}"${motionAttr}${priorityAttr} aria-label="${escapeHtml(title)}"><header class="uni-panel__header"><div class="uni-panel__heading"><h3 class="uni-panel__title">${escapeHtml(title)}</h3></div></header><div class="uni-panel__body"><div class="uni-intent-thread__phases" role="list">${phaseRowsHtml}</div>${footerHtml}</div></section>`;

  return {
    componentId: 'UniIntentThreadCard',
    html,
    a11yLabel: title,
    variant,
    reducedMotion,
    blockedProtectedProperties: resolved.blockedProtectedProperties,
  };
}

export const UniIntentThreadCard = renderUniIntentThreadCard;
