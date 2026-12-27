import { escapeHtml, type UniRenderedMarkup } from './types.ts';

export interface UniChartPointWeb {
  readonly label: string;
  readonly value: number;
  readonly formattedValue: string;
}

export interface UniChartSeriesWeb {
  readonly rangeLabel: string;
  readonly headlineValue: string;
  readonly deltaLabel: string;
  readonly deltaPositive: boolean;
  readonly points: readonly UniChartPointWeb[];
}

export interface UniAreaChartCardProps {
  readonly title: string;
  readonly seriesOptions: readonly UniChartSeriesWeb[];
  readonly activeRangeIndex?: number;
}

function buildSvgPolylinePoints(points: readonly UniChartPointWeb[], width = 280, height = 96): string {
  if (points.length < 2) return '';
  const minVal = Math.min(...points.map((p) => p.value));
  const maxVal = Math.max(...points.map((p) => p.value));
  const span = maxVal - minVal > 0.001 ? maxVal - minVal : 1;
  return points
    .map((pt, idx) => {
      const x = (width * idx) / (points.length - 1);
      const norm = (pt.value - minVal) / span;
      const y = 10 + (height - 20) * (1 - norm);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(' ');
}

export function renderUniAreaChartCard(props: UniAreaChartCardProps): UniRenderedMarkup {
  const safeIdx = Math.max(0, Math.min(props.activeRangeIndex ?? 0, Math.max(0, props.seriesOptions.length - 1)));
  const active = props.seriesOptions[safeIdx];
  if (!active) {
    return {
      componentId: 'UniAreaChartCard',
      html: '<section class="uni-area-chart-card uni-area-chart-card--empty"></section>',
      a11yLabel: `${props.title}: empty`,
      reducedMotion: true,
      variant: 'empty',
      blockedProtectedProperties: [],
    };
  }
  const polyPoints = buildSvgPolylinePoints(active.points);
  const deltaClass = active.deltaPositive ? 'uni-area-chart__delta--up' : 'uni-area-chart__delta--down';
  const tabsHtml = props.seriesOptions
    .map(
      (s, idx) =>
        `<button type="button" role="tab" aria-selected="${idx === safeIdx}" class="uni-area-chart__tab${idx === safeIdx ? ' is-active' : ''}">${escapeHtml(s.rangeLabel)}</button>`,
    )
    .join('');

  const html = [
    `<section class="uni-area-chart-card" data-active-range="${escapeHtml(active.rangeLabel)}">`,
    `<header class="uni-area-chart__header">`,
    `<div><div class="uni-area-chart__title">${escapeHtml(props.title)}</div>`,
    `<div class="uni-area-chart__metric" style="font-variant-numeric:tabular-nums">${escapeHtml(active.headlineValue)} <span class="uni-area-chart__delta ${deltaClass}">${escapeHtml(active.deltaLabel)}</span></div></div>`,
    `<div class="uni-area-chart__tabs" role="tablist">${tabsHtml}</div>`,
    `</header>`,
    `<svg class="uni-area-chart__svg" viewBox="0 0 280 96" aria-label="${escapeHtml(props.title)} ${escapeHtml(active.rangeLabel)}">`,
    `<polyline fill="none" stroke="var(--uni-color-primary, #C24521)" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" points="${polyPoints}"/>`,
    `</svg>`,
    `</section>`,
  ].join('');

  return {
    componentId: 'UniAreaChartCard',
    html,
    a11yLabel: `${props.title} ${active.rangeLabel}`,
    reducedMotion: true,
    variant: active.rangeLabel,
    blockedProtectedProperties: [],
  };
}

export const UniAreaChartCard = renderUniAreaChartCard;
