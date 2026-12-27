import {
  buildToneInlineStyle,
  UNI_TONE_CSS_VARS,
  type UniSemanticTone,
} from '../tokens.ts';
import { escapeHtml, type UniRenderedMarkup } from './types.ts';

export interface UniDonutSegmentWeb {
  readonly label: string;
  readonly value: number;
  readonly tone: UniSemanticTone;
}

export interface UniDonutHealthCardProps {
  readonly title: string;
  readonly centerHeadline: string;
  readonly centerCaption: string;
  readonly segments: readonly UniDonutSegmentWeb[];
  readonly ariaLabel?: string;
  readonly reducedMotion?: boolean;
}

const DONUT_VIEWBOX_SIZE = 116;
const DONUT_CENTER = DONUT_VIEWBOX_SIZE / 2;
const DONUT_RADIUS = 42;
const DONUT_STROKE_WIDTH = 12;
const DONUT_CIRCUMFERENCE = 2 * Math.PI * DONUT_RADIUS;

function sanitizeSegmentValue(value: number): number {
  return Number.isFinite(value) && value > 0 ? value : 0;
}

export function renderUniDonutHealthCard(
  props: UniDonutHealthCardProps,
): UniRenderedMarkup {
  const reducedMotion = props.reducedMotion ?? true;
  const a11yLabel =
    props.ariaLabel ?? `${props.title}: ${props.centerHeadline} ${props.centerCaption}`;

  const normalizedSegments = props.segments.map((segment) => ({
    ...segment,
    safeValue: sanitizeSegmentValue(segment.value),
  }));
  const total = normalizedSegments.reduce((sum, seg) => sum + seg.safeValue, 0);
  const positiveCount = normalizedSegments.filter((seg) => seg.safeValue > 0).length;
  const variant = positiveCount > 0 ? 'Standard' : 'empty';
  const motionAttr = reducedMotion ? ' data-reduced-motion="true"' : '';

  let accumulatedLength = 0;
  const arcCirclesHtml =
    total > 0
      ? normalizedSegments
          .filter((seg) => seg.safeValue > 0)
          .map((seg) => {
            const fraction = seg.safeValue / total;
            const rawDash = fraction * DONUT_CIRCUMFERENCE;
            const gap = positiveCount > 1 ? Math.min(4, rawDash * 0.25) : 0;
            const dashLength = Math.max(1, rawDash - gap);
            const dashRemainder = Math.max(0, DONUT_CIRCUMFERENCE - dashLength);
            const dashOffset = -accumulatedLength;
            accumulatedLength += rawDash;
            const accentVar = UNI_TONE_CSS_VARS[seg.tone].accentVar;
            return `<circle class="uni-donut-health-card__segment" data-tone="${seg.tone}" cx="${DONUT_CENTER}" cy="${DONUT_CENTER}" r="${DONUT_RADIUS}" fill="none" stroke="${accentVar}" stroke-width="${DONUT_STROKE_WIDTH}" stroke-linecap="round" stroke-dasharray="${dashLength.toFixed(2)} ${dashRemainder.toFixed(2)}" stroke-dashoffset="${dashOffset.toFixed(2)}" transform="rotate(-90 ${DONUT_CENTER} ${DONUT_CENTER})"/>`;
          })
          .join('')
      : '';

  const trackCircleHtml = `<circle class="uni-donut-health-card__track" cx="${DONUT_CENTER}" cy="${DONUT_CENTER}" r="${DONUT_RADIUS}" fill="none" stroke="var(--uni-color-border, #EFE3DC)" stroke-width="${DONUT_STROKE_WIDTH}"/>`;

  const legendItemsHtml = normalizedSegments
    .map((seg) => {
      const pct = total > 0 ? Math.round((seg.safeValue / total) * 100) : 0;
      const accentVar = UNI_TONE_CSS_VARS[seg.tone].accentVar;
      return [
        `<li class="uni-donut-health-card__legend-item" data-tone="${seg.tone}" style="${buildToneInlineStyle(seg.tone)}">`,
        `<span class="uni-donut-health-card__dot" style="background-color:${accentVar}" aria-hidden="true"></span>`,
        `<span class="uni-donut-health-card__legend-label">${escapeHtml(seg.label)}</span>`,
        `<span class="uni-donut-health-card__legend-pct" style="font-variant-numeric:tabular-nums">${pct}%</span>`,
        `</li>`,
      ].join('');
    })
    .join('');

  const svgAriaLabel = `${props.title}: ${props.centerHeadline} ${props.centerCaption}`;

  const html = [
    `<section class="uni-panel uni-donut-health-card${variant === 'empty' ? ' uni-donut-health-card--empty' : ''}" data-component-id="UniDonutHealthCard" data-variant="${variant}"${motionAttr} aria-label="${escapeHtml(a11yLabel)}">`,
    `<header class="uni-panel__header"><div class="uni-panel__heading"><h3 class="uni-panel__title">${escapeHtml(props.title)}</h3></div></header>`,
    `<div class="uni-donut-health-card__body">`,
    `<div class="uni-donut-health-card__chart">`,
    `<svg class="uni-donut-health-card__svg" viewBox="0 0 ${DONUT_VIEWBOX_SIZE} ${DONUT_VIEWBOX_SIZE}" width="${DONUT_VIEWBOX_SIZE}" height="${DONUT_VIEWBOX_SIZE}" role="img" aria-label="${escapeHtml(svgAriaLabel)}">`,
    `<title>${escapeHtml(svgAriaLabel)}</title>`,
    trackCircleHtml,
    arcCirclesHtml,
    `</svg>`,
    `<div class="uni-donut-health-card__center">`,
    `<span class="uni-donut-health-card__headline" style="font-variant-numeric:tabular-nums">${escapeHtml(props.centerHeadline)}</span>`,
    `<span class="uni-donut-health-card__caption">${escapeHtml(props.centerCaption)}</span>`,
    `</div>`,
    `</div>`,
    `<ul class="uni-donut-health-card__legend" aria-label="${escapeHtml(props.title)} legend">${legendItemsHtml}</ul>`,
    `</div>`,
    `</section>`,
  ].join('');

  return {
    componentId: 'UniDonutHealthCard',
    html,
    a11yLabel,
    variant,
    reducedMotion,
    blockedProtectedProperties: [],
  };
}

export const UniDonutHealthCard = renderUniDonutHealthCard;
