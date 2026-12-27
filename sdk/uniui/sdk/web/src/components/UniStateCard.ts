import { escapeHtml, type UniRenderedMarkup } from './types.ts';

export type UniStateKind = 'Empty' | 'Offline' | 'Error' | 'Success';

export interface UniStateCardProps {
  readonly kind: UniStateKind;
  readonly title: string;
  readonly description: string;
  readonly primaryActionLabel?: string;
}

const STATE_TONE: Record<UniStateKind, string> = {
  Empty: 'info',
  Offline: 'warning',
  Error: 'danger',
  Success: 'success',
};

const STATE_SVG: Record<UniStateKind, string> = {
  Empty:
    '<svg class="uni-state-card__svg" viewBox="0 0 64 64" width="56" height="56" aria-hidden="true"><circle cx="32" cy="32" r="28" fill="var(--uni-color-indigoSoft, #ECE9FE)"/><rect x="18" y="21" width="28" height="22" rx="4" fill="none" stroke="var(--uni-color-indigo, #5B4AD1)" stroke-width="2.2"/><path d="M18 33h8l3 4h6l3-4h8" fill="none" stroke="var(--uni-color-indigo, #5B4AD1)" stroke-width="2.2" stroke-linecap="round"/></svg>',
  Offline:
    '<svg class="uni-state-card__svg" viewBox="0 0 64 64" width="56" height="56" aria-hidden="true"><circle cx="32" cy="32" r="28" fill="var(--uni-color-amberSoft, #FEF3C7)"/><path d="M18 30a18 18 0 0 1 28 0M24 36a10 10 0 0 1 16 0" fill="none" stroke="var(--uni-color-warning, #B45309)" stroke-width="2.2" stroke-linecap="round"/><line x1="20" y1="45" x2="44" y2="21" stroke="var(--uni-color-warning, #B45309)" stroke-width="2.2" stroke-linecap="round"/></svg>',
  Error:
    '<svg class="uni-state-card__svg" viewBox="0 0 64 64" width="56" height="56" aria-hidden="true"><circle cx="32" cy="32" r="28" fill="var(--uni-color-roseSoft, #FFE4E6)"/><path d="M32 18L47 44H17Z" fill="none" stroke="var(--uni-color-rose, #C93A4E)" stroke-width="2.2" stroke-linejoin="round"/><line x1="32" y1="27" x2="32" y2="35" stroke="var(--uni-color-rose, #C93A4E)" stroke-width="2.2" stroke-linecap="round"/><circle cx="32" cy="39.5" r="1.5" fill="var(--uni-color-rose, #C93A4E)"/></svg>',
  Success:
    '<svg class="uni-state-card__svg" viewBox="0 0 64 64" width="56" height="56" aria-hidden="true"><circle cx="32" cy="32" r="28" fill="var(--uni-color-emeraldSoft, #D1FAE5)"/><circle cx="32" cy="32" r="15" fill="none" stroke="var(--uni-color-success, #2E7D32)" stroke-width="2.2"/><path d="M24 32l5 5 11-11" fill="none" stroke="var(--uni-color-success, #2E7D32)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
};

export function renderUniStateCard(props: UniStateCardProps): UniRenderedMarkup {
  const tone = STATE_TONE[props.kind];
  const liveAttr = props.kind === 'Empty' ? '' : ' aria-live="polite"';
  const actionHtml = props.primaryActionLabel
    ? `<button type="button" class="uni-state-card__cta">${escapeHtml(props.primaryActionLabel)}</button>`
    : '';
  const html = [
    `<section class="uni-state-card uni-state-card--${props.kind.toLowerCase()}" data-state-kind="${props.kind}" data-tone="${tone}"${liveAttr}>`,
    STATE_SVG[props.kind],
    `<h3 class="uni-state-card__title">${escapeHtml(props.title)}</h3>`,
    `<p class="uni-state-card__desc">${escapeHtml(props.description)}</p>`,
    actionHtml,
    `</section>`,
  ].join('');

  return {
    componentId: 'UniStateCard',
    html,
    a11yLabel: `${props.kind}: ${props.title}`,
    reducedMotion: true,
    variant: props.kind,
    blockedProtectedProperties: [],
  };
}

export const UniStateCard = renderUniStateCard;
