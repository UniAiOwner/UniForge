import type { WebRenderOperation } from '../adapter.ts';
import type { RegisteredComponent } from '../generated_contracts.ts';
import { buildToneInlineStyle, type UniSemanticTone } from '../tokens.ts';
import {
  escapeHtml,
  renderStatusBadgeMarkup,
  resolveWebRenderOperation,
  type UniRenderedMarkup,
} from './types.ts';

export type UniSignalTriageTab = 'need_you' | 'ai_handled';

export interface UniSignalTriageEntry {
  readonly title: string;
  readonly detail: string;
  readonly severity: string;
  readonly tone?: UniSemanticTone;
  readonly aiHandled?: boolean;
}

export interface UniSignalTriageCardProps {
  readonly entries: readonly UniSignalTriageEntry[];
  readonly activeTab?: UniSignalTriageTab;
  readonly title?: string;
  readonly reducedMotion?: boolean;
  readonly operation?: WebRenderOperation | null;
  readonly catalogue?: readonly RegisteredComponent[];
  readonly onTabChange?: (tab: UniSignalTriageTab) => void;
  readonly onEntryClick?: (entry: UniSignalTriageEntry, index: number) => void;
}

export interface UniMountKeyboardEvent {
  readonly key?: string;
  preventDefault?: () => void;
}

export interface UniMountableElement {
  getAttribute(name: string): string | null;
  addEventListener(
    type: string,
    listener: (event: UniMountKeyboardEvent) => void,
  ): void;
  focus?(): void;
}

export interface UniMountContainer {
  innerHTML: string;
  querySelectorAll(
    selector: string,
  ): ArrayLike<UniMountableElement> | Iterable<UniMountableElement>;
}

export interface UniMountedSignalTriageHandle {
  getActiveTab(): UniSignalTriageTab;
  setActiveTab(tab: UniSignalTriageTab): void;
  destroy(): void;
}

export function renderUniSignalTriageCard(
  props: UniSignalTriageCardProps,
): UniRenderedMarkup {
  const title = props.title ?? 'Signal Triage';
  const activeTab: UniSignalTriageTab = props.activeTab ?? 'need_you';
  const reducedMotion = props.reducedMotion ?? false;
  const resolved = resolveWebRenderOperation('UniPanel', props.operation, props.catalogue);

  const needYouEntries = props.entries.filter((entry) => !entry.aiHandled);
  const aiHandledEntries = props.entries.filter((entry) => Boolean(entry.aiHandled));
  const visibleEntries =
    activeTab === 'ai_handled' ? aiHandledEntries : needYouEntries;

  const supportingText = `${props.entries.length} signals · ${needYouEntries.length} need you`;
  const needYouSelected = activeTab === 'need_you';
  const aiHandledSelected = activeTab === 'ai_handled';

  const interactiveEntryAttrs = props.onEntryClick
    ? ' role="button" tabindex="0"'
    : '';

  const entriesHtml =
    visibleEntries.length > 0
      ? visibleEntries
          .map((entry) => {
            const tone: UniSemanticTone =
              entry.tone ?? (entry.aiHandled ? 'success' : 'warning');
            const toneStyle = buildToneInlineStyle(tone);
            return `<article class="uni-signal-triage__entry"${interactiveEntryAttrs} data-ai-handled="${Boolean(entry.aiHandled)}"><span class="uni-signal-triage__accent" style="${toneStyle}" aria-hidden="true"></span><div class="uni-signal-triage__entry-body"><p class="uni-signal-triage__entry-title">${escapeHtml(entry.title)}</p><p class="uni-signal-triage__entry-detail">${escapeHtml(entry.detail)}</p></div>${renderStatusBadgeMarkup(entry.severity, tone)}</article>`;
          })
          .join('')
      : `<p class="uni-signal-triage__empty">${
          activeTab === 'need_you'
            ? 'No signals require your attention.'
            : 'No signals handled by AI yet.'
        }</p>`;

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

  const html = `<section class="uni-panel uni-signal-triage${panelVariantClass}" data-component-id="UniSignalTriageCard" data-active-tab="${activeTab}" data-variant="${escapeHtml(variant)}"${motionAttr}${priorityAttr} aria-label="${escapeHtml(title)}"><header class="uni-panel__header"><div class="uni-panel__heading"><h3 class="uni-panel__title">${escapeHtml(title)}</h3><p class="uni-panel__supporting">${escapeHtml(supportingText)}</p></div></header><div class="uni-panel__body"><div class="uni-signal-triage__tabs" role="tablist" aria-label="Signal triage queues"><button type="button" class="uni-signal-triage__tab" role="tab" data-triage-tab="need_you" aria-selected="${needYouSelected}">Need You (${needYouEntries.length})</button><button type="button" class="uni-signal-triage__tab" role="tab" data-triage-tab="ai_handled" aria-selected="${aiHandledSelected}">AI Handled (${aiHandledEntries.length})</button></div><div class="uni-signal-triage__list" role="tabpanel">${entriesHtml}</div></div></section>`;

  return {
    componentId: 'UniSignalTriageCard',
    html,
    a11yLabel: title,
    variant,
    reducedMotion,
    blockedProtectedProperties: resolved.blockedProtectedProperties,
  };
}

export const UniSignalTriageCard = renderUniSignalTriageCard;

export function mountUniSignalTriageCard(
  container: UniMountContainer,
  props: UniSignalTriageCardProps,
): UniMountedSignalTriageHandle {
  let currentTab: UniSignalTriageTab = props.activeTab ?? 'need_you';
  let destroyed = false;

  const renderAndBind = (): void => {
    if (destroyed) {
      return;
    }
    const rendered = renderUniSignalTriageCard({
      ...props,
      activeTab: currentTab,
    });
    container.innerHTML = rendered.html;

    const tabNodes = Array.from(container.querySelectorAll('[role="tab"]'));
    tabNodes.forEach((tabNode, index) => {
      const activateTab = (targetTab: string | null, shouldFocus: boolean): void => {
        if (destroyed) {
          return;
        }
        if (
          (targetTab === 'need_you' || targetTab === 'ai_handled') &&
          targetTab !== currentTab
        ) {
          currentTab = targetTab;
          props.onTabChange?.(currentTab);
          renderAndBind();
          if (shouldFocus) {
            const refreshedTabs = Array.from(container.querySelectorAll('[role="tab"]'));
            const nextFocused = refreshedTabs.find(
              (node) => node.getAttribute('data-triage-tab') === currentTab,
            );
            nextFocused?.focus?.();
          }
        }
      };

      tabNode.addEventListener('click', () => {
        activateTab(tabNode.getAttribute('data-triage-tab'), false);
      });

      tabNode.addEventListener('keydown', (event: UniMountKeyboardEvent) => {
        if (destroyed || tabNodes.length === 0) {
          return;
        }
        if (event.key !== 'ArrowRight' && event.key !== 'ArrowLeft') {
          return;
        }
        event.preventDefault?.();
        const delta = event.key === 'ArrowRight' ? 1 : -1;
        const nextIndex = (index + delta + tabNodes.length) % tabNodes.length;
        const nextTabNode = tabNodes[nextIndex];
        const nextTabId = nextTabNode?.getAttribute('data-triage-tab') ?? null;
        if (nextTabId && nextTabId !== currentTab) {
          activateTab(nextTabId, true);
        } else {
          nextTabNode?.focus?.();
        }
      });
    });

    if (props.onEntryClick) {
      const visibleEntries = props.entries.filter((entry) =>
        currentTab === 'ai_handled' ? Boolean(entry.aiHandled) : !entry.aiHandled,
      );
      const entryNodes = Array.from(
        container.querySelectorAll('.uni-signal-triage__entry'),
      );
      entryNodes.forEach((entryNode, index) => {
        const entry = visibleEntries[index];
        if (!entry) {
          return;
        }
        const triggerEntryClick = (): void => {
          if (destroyed) {
            return;
          }
          props.onEntryClick?.(entry, index);
        };
        entryNode.addEventListener('click', triggerEntryClick);
        entryNode.addEventListener('keydown', (event: UniMountKeyboardEvent) => {
          if (event.key === 'Enter' || event.key === ' ') {
            event.preventDefault?.();
            triggerEntryClick();
          }
        });
      });
    }
  };

  renderAndBind();

  return {
    getActiveTab: () => currentTab,
    setActiveTab: (tab: UniSignalTriageTab) => {
      if (destroyed || tab === currentTab) {
        return;
      }
      currentTab = tab;
      props.onTabChange?.(currentTab);
      renderAndBind();
    },
    destroy: () => {
      destroyed = true;
      container.innerHTML = '';
    },
  };
}
