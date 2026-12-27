import type { WebRenderOperation } from '../adapter.ts';
import type { RegisteredComponent } from '../generated_contracts.ts';
import { buildToneInlineStyle, type UniSemanticTone } from '../tokens.ts';
import {
  escapeHtml,
  renderStatusBadgeMarkup,
  resolveWebRenderOperation,
  type UniRenderedMarkup,
} from './types.ts';
import { renderUniSkeleton } from './UniSkeleton.ts';

export type UniMetricState = 'Ready' | 'Loading' | 'Unavailable' | 'Error';
export type UniMetricCardVariant = 'Standard' | 'Compact' | 'Emphasized';
export type UniMetricGlyph = 'Grid' | 'Alert' | 'Clock' | 'Layers';

export interface UniMetricCardProps {
  readonly label: string;
  readonly value: string;
  readonly supporting: string;
  readonly tone?: UniSemanticTone;
  readonly semanticLabel?: string;
  readonly unit?: string;
  readonly state?: UniMetricState;
  readonly variant?: UniMetricCardVariant;
  readonly glyph?: UniMetricGlyph;
  readonly reducedMotion?: boolean;
  readonly operation?: WebRenderOperation | null;
  readonly catalogue?: readonly RegisteredComponent[];
}

function renderGlyphSvg(glyph: UniMetricGlyph): string {
  switch (glyph) {
    case 'Grid':
      return `<svg width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><rect x="1.5" y="1.5" width="5.5" height="5.5" rx="1.5"/><rect x="9" y="1.5" width="5.5" height="5.5" rx="1.5"/><rect x="1.5" y="9" width="5.5" height="5.5" rx="1.5"/><rect x="9" y="9" width="5.5" height="5.5" rx="1.5"/></svg>`;
    case 'Alert':
      return `<svg width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><line x1="8" y1="2.5" x2="8" y2="10"/><circle cx="8" cy="13" r="1" fill="currentColor" stroke="none"/></svg>`;
    case 'Clock':
      return `<svg width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><circle cx="8" cy="8" r="6"/><polyline points="8,4.5 8,8 11,9.5"/></svg>`;
    case 'Layers':
      return `<svg width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><line x1="2.5" y1="4.5" x2="13.5" y2="4.5"/><line x1="2.5" y1="8" x2="13.5" y2="8"/><line x1="2.5" y1="11.5" x2="13.5" y2="11.5"/></svg>`;
  }
}

function renderSparklineSvg(): string {
  return `<svg class="uni-metric-card__sparkline" viewBox="0 0 48 22" fill="none" aria-hidden="true"><path d="M0 18 L9.6 12.8 L19.2 14.5 L28.8 7.9 L38.4 9.7 L48 3.5 L48 22 L0 22 Z" fill="currentColor" opacity="0.16"/><path d="M0 18 L9.6 12.8 L19.2 14.5 L28.8 7.9 L38.4 9.7 L48 3.5" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><circle cx="48" cy="3.5" r="2.2" fill="currentColor"/></svg>`;
}

export function renderUniMetricCard(props: UniMetricCardProps): UniRenderedMarkup {
  const tone = props.tone ?? 'primary';
  const state = props.state ?? 'Ready';
  const reducedMotion = props.reducedMotion ?? false;
  const resolved = resolveWebRenderOperation('UniMetricCard', props.operation, props.catalogue);

  const variant: UniMetricCardVariant =
    resolved.variant === 'Standard' ||
    resolved.variant === 'Compact' ||
    resolved.variant === 'Emphasized'
      ? resolved.variant
      : (props.variant ?? 'Standard');

  const a11yLabel = props.semanticLabel ?? `${props.label} KPI`;
  const panelVariantClass = variant === 'Emphasized' ? ' uni-panel--elevated' : '';
  const metricVariantClass =
    variant === 'Compact'
      ? ' uni-metric-card--compact'
      : variant === 'Emphasized'
        ? ' uni-metric-card--emphasized'
        : '';

  const motionAttr = reducedMotion ? ' data-reduced-motion="true"' : '';
  const priorityAttr =
    resolved.priorityRank !== null ? ` data-priority-rank="${resolved.priorityRank}"` : '';

  const glyphHtml = props.glyph
    ? `<div class="uni-panel__actions"><span class="uni-metric-card__glyph" style="${buildToneInlineStyle(tone)}">${renderGlyphSvg(props.glyph)}</span></div>`
    : '';

  let bodyHtml = '';
  if (state === 'Ready') {
    const unitHtml = props.unit
      ? `<span class="uni-metric-card__unit">${escapeHtml(props.unit)}</span>`
      : '';
    bodyHtml = `<div class="uni-metric-card__row" style="${buildToneInlineStyle(tone)}"><p class="uni-metric-card__value" aria-label="${escapeHtml(a11yLabel)}">${escapeHtml(props.value)}${unitHtml}</p>${renderSparklineSvg()}</div>${renderStatusBadgeMarkup(props.supporting, tone)}`;
  } else if (state === 'Loading') {
    const s1 = renderUniSkeleton({ width: '55%', height: '24px', reducedMotion });
    const s2 = renderUniSkeleton({ width: '38%', height: '14px', reducedMotion });
    bodyHtml = `<div class="uni-metric-card__skeleton-stack">${s1.html}${s2.html}</div>`;
  } else if (state === 'Unavailable') {
    bodyHtml = renderStatusBadgeMarkup('Unavailable', 'neutral');
  } else {
    bodyHtml = renderStatusBadgeMarkup('Could not load', 'danger');
  }

  const html = `<section class="uni-panel uni-metric-card${panelVariantClass}${metricVariantClass}" data-component-id="UniMetricCard" data-variant="${variant}" data-state="${state}"${motionAttr}${priorityAttr} aria-label="${escapeHtml(a11yLabel)}"><header class="uni-panel__header"><div class="uni-panel__heading"><h3 class="uni-panel__title">${escapeHtml(props.label)}</h3></div>${glyphHtml}</header><div class="uni-panel__body">${bodyHtml}</div></section>`;

  return {
    componentId: 'UniMetricCard',
    html,
    a11yLabel,
    variant,
    reducedMotion,
    blockedProtectedProperties: resolved.blockedProtectedProperties,
  };
}

export const UniMetricCard = renderUniMetricCard;
