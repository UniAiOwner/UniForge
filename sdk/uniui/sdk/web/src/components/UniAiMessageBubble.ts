import type { WebRenderOperation } from '../adapter.ts';
import type { RegisteredComponent } from '../generated_contracts.ts';
import type { UniSemanticTone } from '../tokens.ts';
import type {
  UniMountableElement,
  UniMountContainer,
  UniMountKeyboardEvent,
} from './UniSignalTriageCard.ts';
import {
  escapeHtml,
  renderStatusBadgeMarkup,
  resolveWebRenderOperation,
  type UniRenderedMarkup,
} from './types.ts';

export type UniAiMessageRole = 'assistant' | 'user';

export interface UniAiKeyValueRow {
  readonly label: string;
  readonly value: string;
  readonly tone?: UniSemanticTone;
}

export interface UniAiEvidencePill {
  readonly id: string;
  readonly label: string;
  readonly detail?: string;
}

export interface UniAiRunwayBadge {
  readonly label: string;
  readonly tone?: UniSemanticTone;
}

export interface UniAiMessageBubbleProps {
  readonly id?: string;
  readonly role?: UniAiMessageRole;
  readonly senderLabel?: string;
  readonly timestamp?: string;
  readonly content: string;
  readonly kvRows?: readonly UniAiKeyValueRow[];
  readonly runwayBadge?: UniAiRunwayBadge;
  readonly evidence?: readonly UniAiEvidencePill[];
  readonly showCopy?: boolean;
  readonly showRetry?: boolean;
  readonly reducedMotion?: boolean;
  readonly operation?: WebRenderOperation | null;
  readonly catalogue?: readonly RegisteredComponent[];
  readonly onEvidenceClick?: (pill: UniAiEvidencePill, index: number) => void;
  readonly onCopy?: (content: string) => void;
  readonly onRetry?: () => void;
}

export interface UniMountedAiMessageBubbleHandle {
  update(nextProps: Partial<UniAiMessageBubbleProps>): void;
  destroy(): void;
}

export function renderUniAiMessageBubble(
  props: UniAiMessageBubbleProps,
): UniRenderedMarkup {
  const role: UniAiMessageRole = props.role ?? 'assistant';
  const senderLabel =
    props.senderLabel ?? (role === 'user' ? 'You' : 'UniCortex AI');
  const reducedMotion = props.reducedMotion ?? false;
  const showCopy = props.showCopy ?? role === 'assistant';
  const showRetry = props.showRetry ?? false;
  const resolved = resolveWebRenderOperation(
    'UniPanel',
    props.operation,
    props.catalogue,
  );

  const variant = resolved.variant ?? 'Standard';
  const panelVariantClass =
    variant === 'Elevated'
      ? ' uni-panel--elevated'
      : variant === 'Subtle'
        ? ' uni-panel--subtle'
        : '';
  const roleClass =
    role === 'user' ? ' uni-ai-bubble--user' : ' uni-ai-bubble--assistant';
  const motionAttr = reducedMotion ? ' data-reduced-motion="true"' : '';
  const priorityAttr =
    resolved.priorityRank !== null
      ? ` data-priority-rank="${resolved.priorityRank}"`
      : '';
  const idAttr = props.id ? ` data-message-id="${escapeHtml(props.id)}"` : '';

  const timestampHtml = props.timestamp
    ? `<span class="uni-ai-bubble__timestamp">${escapeHtml(props.timestamp)}</span>`
    : '';

  const runwayHtml = props.runwayBadge
    ? `<div class="uni-ai-bubble__runway">${renderStatusBadgeMarkup(
        props.runwayBadge.label,
        props.runwayBadge.tone ?? 'warning',
      )}</div>`
    : '';

  const kvRowsHtml =
    props.kvRows && props.kvRows.length > 0
      ? `<dl class="uni-ai-kv-list">${props.kvRows
          .map((row) => {
            const toneAttr = row.tone ? ` data-tone="${row.tone}"` : '';
            return `<div class="uni-ai-kv__row"${toneAttr}><dt class="uni-ai-kv__label">${escapeHtml(row.label)}</dt><dd class="uni-ai-kv__value">${escapeHtml(row.value)}</dd></div>`;
          })
          .join('')}</dl>`
      : '';

  const evidenceHtml =
    props.evidence && props.evidence.length > 0
      ? `<div class="uni-ai-evidence-row" role="group" aria-label="Supporting evidence">${props.evidence
          .map(
            (pill, index) =>
              `<button type="button" class="uni-ai-evidence-pill" data-evidence-id="${escapeHtml(pill.id)}" data-evidence-index="${index}"${
                pill.detail ? ` title="${escapeHtml(pill.detail)}"` : ''
              }>${escapeHtml(pill.label)}</button>`,
          )
          .join('')}</div>`
      : '';

  const actions: string[] = [];
  if (showCopy) {
    actions.push(
      '<button type="button" class="uni-ai-action-btn" data-ai-action="copy" aria-label="Copy message">Copy</button>',
    );
  }
  if (showRetry) {
    actions.push(
      '<button type="button" class="uni-ai-action-btn" data-ai-action="retry" aria-label="Retry response">Retry</button>',
    );
  }
  const actionsHtml =
    actions.length > 0
      ? `<footer class="uni-ai-bubble__actions">${actions.join('')}</footer>`
      : '';

  const html = `<article class="uni-panel uni-ai-bubble${roleClass}${panelVariantClass}" data-component-id="UniAiMessageBubble" data-role="${role}" data-variant="${escapeHtml(variant)}"${idAttr}${motionAttr}${priorityAttr} aria-label="${escapeHtml(senderLabel)} message"><header class="uni-ai-bubble__header"><div class="uni-ai-bubble__meta"><span class="uni-ai-bubble__sender">${escapeHtml(senderLabel)}</span>${timestampHtml}</div>${runwayHtml}</header><div class="uni-ai-bubble__body"><p class="uni-ai-bubble__content">${escapeHtml(props.content)}</p>${kvRowsHtml}${evidenceHtml}</div>${actionsHtml}</article>`;

  return {
    componentId: 'UniAiMessageBubble',
    html,
    a11yLabel: `${senderLabel}: ${props.content}`,
    variant,
    reducedMotion,
    blockedProtectedProperties: resolved.blockedProtectedProperties,
  };
}

export const UniAiMessageBubble = renderUniAiMessageBubble;

export function mountUniAiMessageBubble(
  container: UniMountContainer,
  initialProps: UniAiMessageBubbleProps,
): UniMountedAiMessageBubbleHandle {
  let currentProps = initialProps;
  let destroyed = false;

  const bindElement = (
    node: UniMountableElement | undefined,
    handler: () => void,
  ): void => {
    if (!node) {
      return;
    }
    node.addEventListener('click', () => {
      if (!destroyed) {
        handler();
      }
    });
    node.addEventListener('keydown', (event: UniMountKeyboardEvent) => {
      if (destroyed) {
        return;
      }
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault?.();
        handler();
      }
    });
  };

  const renderAndBind = (): void => {
    if (destroyed) {
      return;
    }
    const rendered = renderUniAiMessageBubble(currentProps);
    container.innerHTML = rendered.html;

    const evidenceNodes = Array.from(
      container.querySelectorAll('.uni-ai-evidence-pill'),
    );
    const evidenceList = currentProps.evidence ?? [];
    evidenceNodes.forEach((node) => {
      const idxAttr = node.getAttribute('data-evidence-index');
      const index = idxAttr !== null ? Number(idxAttr) : -1;
      const pill = evidenceList[index];
      if (pill && currentProps.onEvidenceClick) {
        bindElement(node, () => currentProps.onEvidenceClick?.(pill, index));
      }
    });

    const copyBtn = Array.from(
      container.querySelectorAll('[data-ai-action="copy"]'),
    )[0];
    if (copyBtn && currentProps.onCopy) {
      bindElement(copyBtn, () => currentProps.onCopy?.(currentProps.content));
    }

    const retryBtn = Array.from(
      container.querySelectorAll('[data-ai-action="retry"]'),
    )[0];
    if (retryBtn && currentProps.onRetry) {
      bindElement(retryBtn, () => currentProps.onRetry?.());
    }
  };

  renderAndBind();

  return {
    update: (nextProps: Partial<UniAiMessageBubbleProps>) => {
      if (destroyed) {
        return;
      }
      currentProps = { ...currentProps, ...nextProps };
      renderAndBind();
    },
    destroy: () => {
      destroyed = true;
      container.innerHTML = '';
    },
  };
}
