import type { WebRenderOperation } from '../adapter.ts';
import type { RegisteredComponent } from '../generated_contracts.ts';
import type { UniSemanticTone } from '../tokens.ts';
import type { UniAiKeyValueRow } from './UniAiMessageBubble.ts';
import type {
  UniMountContainer,
  UniMountKeyboardEvent,
} from './UniSignalTriageCard.ts';
import {
  escapeHtml,
  renderStatusBadgeMarkup,
  resolveWebRenderOperation,
  type UniRenderedMarkup,
} from './types.ts';

export interface UniAiProposalCardProps {
  readonly id?: string;
  readonly title: string;
  readonly description: string;
  readonly authorityLabel?: string;
  readonly tone?: UniSemanticTone;
  readonly kvRows?: readonly UniAiKeyValueRow[];
  readonly confirmLabel?: string;
  readonly confirmedLabel?: string;
  readonly dismissLabel?: string;
  readonly holdDurationMs?: number;
  readonly confirmed?: boolean;
  readonly dismissed?: boolean;
  readonly reducedMotion?: boolean;
  readonly operation?: WebRenderOperation | null;
  readonly catalogue?: readonly RegisteredComponent[];
  readonly onConfirm?: () => void;
  readonly onDismiss?: () => void;
}

export interface UniMountedAiProposalCardHandle {
  isConfirmed(): boolean;
  isDismissed(): boolean;
  confirm(): void;
  dismiss(): void;
  reset(): void;
  destroy(): void;
}

export function renderUniAiProposalCard(
  props: UniAiProposalCardProps,
): UniRenderedMarkup {
  const authorityLabel = props.authorityLabel ?? 'L2 Action · Hold to Confirm';
  const tone: UniSemanticTone = props.tone ?? 'warning';
  const confirmLabel = props.confirmLabel ?? 'Hold to Confirm';
  const confirmedLabel = props.confirmedLabel ?? 'Confirmed';
  const dismissLabel = props.dismissLabel ?? 'Dismiss';
  const holdDurationMs = props.holdDurationMs ?? 1200;
  const confirmed = props.confirmed ?? false;
  const dismissed = props.dismissed ?? false;
  const reducedMotion = props.reducedMotion ?? false;
  const resolved = resolveWebRenderOperation(
    'UniPanel',
    props.operation,
    props.catalogue,
  );

  const variant = resolved.variant ?? 'Elevated';
  const panelVariantClass =
    variant === 'Elevated'
      ? ' uni-panel--elevated'
      : variant === 'Subtle'
        ? ' uni-panel--subtle'
        : '';
  const stateClass = confirmed
    ? ' uni-ai-proposal--confirmed'
    : dismissed
      ? ' uni-ai-proposal--dismissed'
      : '';
  const motionAttr = reducedMotion ? ' data-reduced-motion="true"' : '';
  const priorityAttr =
    resolved.priorityRank !== null
      ? ` data-priority-rank="${resolved.priorityRank}"`
      : '';
  const idAttr = props.id ? ` data-proposal-id="${escapeHtml(props.id)}"` : '';

  const kvRowsHtml =
    props.kvRows && props.kvRows.length > 0
      ? `<dl class="uni-ai-kv-list">${props.kvRows
          .map((row) => {
            const toneAttr = row.tone ? ` data-tone="${row.tone}"` : '';
            return `<div class="uni-ai-kv__row"${toneAttr}><dt class="uni-ai-kv__label">${escapeHtml(row.label)}</dt><dd class="uni-ai-kv__value">${escapeHtml(row.value)}</dd></div>`;
          })
          .join('')}</dl>`
      : '';

  const activeBadge = confirmed
    ? renderStatusBadgeMarkup(confirmedLabel, 'success')
    : dismissed
      ? renderStatusBadgeMarkup('Dismissed', 'neutral')
      : renderStatusBadgeMarkup(authorityLabel, tone);

  const disabledAttr = confirmed || dismissed ? ' disabled' : '';
  const holdBtnLabel = confirmed ? confirmedLabel : confirmLabel;

  const html = `<section class="uni-panel uni-ai-proposal${panelVariantClass}${stateClass}" data-component-id="UniAiProposalCard" data-confirmed="${confirmed}" data-dismissed="${dismissed}" data-hold-duration-ms="${holdDurationMs}" data-variant="${escapeHtml(variant)}"${idAttr}${motionAttr}${priorityAttr} aria-label="${escapeHtml(props.title)}"><header class="uni-panel__header"><div class="uni-panel__heading"><h3 class="uni-panel__title">${escapeHtml(props.title)}</h3></div><div class="uni-panel__actions">${activeBadge}</div></header><div class="uni-panel__body"><p class="uni-ai-proposal__desc">${escapeHtml(props.description)}</p>${kvRowsHtml}<div class="uni-ai-proposal__actions"><button type="button" class="uni-ai-hold-btn${confirmed ? ' is-confirmed' : ''}" data-ai-action="hold-confirm" data-hold-duration-ms="${holdDurationMs}" aria-label="${escapeHtml(holdBtnLabel)}"${disabledAttr}><span class="uni-ai-hold-btn__fill" aria-hidden="true" style="width:${confirmed ? '100%' : '0%'}"></span><span class="uni-ai-hold-btn__label">${escapeHtml(holdBtnLabel)}</span></button><button type="button" class="uni-ai-dismiss-btn" data-ai-action="dismiss" aria-label="${escapeHtml(dismissLabel)}"${disabledAttr}>${escapeHtml(dismissLabel)}</button></div></div></section>`;

  return {
    componentId: 'UniAiProposalCard',
    html,
    a11yLabel: props.title,
    variant,
    reducedMotion,
    blockedProtectedProperties: resolved.blockedProtectedProperties,
  };
}

export const UniAiProposalCard = renderUniAiProposalCard;

export function mountUniAiProposalCard(
  container: UniMountContainer,
  props: UniAiProposalCardProps,
): UniMountedAiProposalCardHandle {
  let confirmed = props.confirmed ?? false;
  let dismissed = props.dismissed ?? false;
  let destroyed = false;
  let holdTimer: ReturnType<typeof setTimeout> | null = null;
  const holdDurationMs = Math.max(0, props.holdDurationMs ?? 1200);

  const clearHoldTimer = (): void => {
    if (holdTimer !== null) {
      clearTimeout(holdTimer);
      holdTimer = null;
    }
  };

  const triggerConfirm = (): void => {
    if (destroyed || confirmed || dismissed) {
      return;
    }
    clearHoldTimer();
    confirmed = true;
    props.onConfirm?.();
    renderAndBind();
  };

  const triggerDismiss = (): void => {
    if (destroyed || confirmed || dismissed) {
      return;
    }
    clearHoldTimer();
    dismissed = true;
    props.onDismiss?.();
    renderAndBind();
  };

  const startHold = (): void => {
    if (destroyed || confirmed || dismissed || holdTimer !== null) {
      return;
    }
    if (holdDurationMs === 0) {
      triggerConfirm();
      return;
    }
    holdTimer = setTimeout(() => {
      holdTimer = null;
      triggerConfirm();
    }, holdDurationMs);
  };

  const cancelHold = (): void => {
    clearHoldTimer();
  };

  const renderAndBind = (): void => {
    if (destroyed) {
      return;
    }
    const rendered = renderUniAiProposalCard({
      ...props,
      confirmed,
      dismissed,
    });
    container.innerHTML = rendered.html;

    const holdBtn = Array.from(
      container.querySelectorAll('[data-ai-action="hold-confirm"]'),
    )[0];
    if (holdBtn && !confirmed && !dismissed) {
      holdBtn.addEventListener('pointerdown', startHold);
      holdBtn.addEventListener('pointerup', cancelHold);
      holdBtn.addEventListener('pointerleave', cancelHold);
      holdBtn.addEventListener('pointercancel', cancelHold);
      holdBtn.addEventListener('keydown', (event: UniMountKeyboardEvent) => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault?.();
          startHold();
        }
      });
      holdBtn.addEventListener('keyup', (event: UniMountKeyboardEvent) => {
        if (event.key === 'Enter' || event.key === ' ') {
          cancelHold();
        }
      });
    }

    const dismissBtn = Array.from(
      container.querySelectorAll('[data-ai-action="dismiss"]'),
    )[0];
    if (dismissBtn && !confirmed && !dismissed) {
      dismissBtn.addEventListener('click', triggerDismiss);
      dismissBtn.addEventListener('keydown', (event: UniMountKeyboardEvent) => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault?.();
          triggerDismiss();
        }
      });
    }
  };

  renderAndBind();

  return {
    isConfirmed: () => confirmed,
    isDismissed: () => dismissed,
    confirm: triggerConfirm,
    dismiss: triggerDismiss,
    reset: () => {
      if (destroyed) {
        return;
      }
      clearHoldTimer();
      confirmed = false;
      dismissed = false;
      renderAndBind();
    },
    destroy: () => {
      destroyed = true;
      clearHoldTimer();
      container.innerHTML = '';
    },
  };
}
