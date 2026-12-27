import { escapeHtml, type UniRenderedMarkup } from './types.ts';

export interface UniSkeletonProps {
  readonly width?: string;
  readonly height?: string;
  readonly reducedMotion?: boolean;
  readonly ariaLabel?: string;
  readonly className?: string;
}

export function renderUniSkeleton(props: UniSkeletonProps = {}): UniRenderedMarkup {
  const width = props.width ?? '100%';
  const height = props.height ?? '16px';
  const reducedMotion = props.reducedMotion ?? false;
  const a11yLabel = props.ariaLabel ?? 'Loading placeholder';
  const extraClass = props.className ? ` ${escapeHtml(props.className)}` : '';
  const motionClass = reducedMotion ? ' uni-skeleton--reduced-motion' : '';
  const motionAttr = reducedMotion ? ' data-reduced-motion="true"' : '';
  const safeStyle = `width:${escapeHtml(width)};height:${escapeHtml(height)};`;

  const html = `<div class="uni-skeleton${motionClass}${extraClass}" role="status" aria-label="${escapeHtml(a11yLabel)}"${motionAttr} style="${safeStyle}"></div>`;

  return {
    componentId: 'UniSkeleton',
    html,
    a11yLabel,
    variant: reducedMotion ? 'ReducedMotion' : 'Standard',
    reducedMotion,
    blockedProtectedProperties: [],
  };
}

export const UniSkeleton = renderUniSkeleton;
