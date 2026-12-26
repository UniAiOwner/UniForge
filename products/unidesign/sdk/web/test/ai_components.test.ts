import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { describe, it } from 'node:test';

import {
  mountUniAiMessageBubble,
  mountUniAiProposalCard,
  renderUniAiMessageBubble,
  renderUniAiProposalCard,
  UniAiMessageBubble,
  UniAiProposalCard,
  type UniAiEvidencePill,
  type UniMountableElement,
  type UniMountContainer,
  type UniMountKeyboardEvent,
  type WebRenderOperation,
} from '../src/index.ts';

class MockAiDomElement implements UniMountableElement {
  private readonly listeners = new Map<
    string,
    Array<(event: UniMountKeyboardEvent) => void>
  >();
  private readonly attributes: Record<string, string>;

  constructor(attributes: Record<string, string>) {
    this.attributes = attributes;
  }

  getAttribute(name: string): string | null {
    return this.attributes[name] ?? null;
  }

  addEventListener(
    type: string,
    listener: (event: UniMountKeyboardEvent) => void,
  ): void {
    const existing = this.listeners.get(type) ?? [];
    existing.push(listener);
    this.listeners.set(type, existing);
  }

  dispatch(type: string, event: UniMountKeyboardEvent = {}): void {
    for (const listener of this.listeners.get(type) ?? []) {
      listener(event);
    }
  }
}

class MockAiDomContainer implements UniMountContainer {
  public innerHTML = '';
  private elementsBySelector = new Map<string, MockAiDomElement[]>();

  private rebuildElements(): void {
    this.elementsBySelector.clear();

    const evidenceMatches = Array.from(
      this.innerHTML.matchAll(
        /<button[^>]*class="uni-ai-evidence-pill"[^>]*data-evidence-id="([^"]*)"[^>]*data-evidence-index="([^"]*)"[^>]*>/g,
      ),
    );
    this.elementsBySelector.set(
      '.uni-ai-evidence-pill',
      evidenceMatches.map(
        (m) =>
          new MockAiDomElement({
            'data-evidence-id': m[1] ?? '',
            'data-evidence-index': m[2] ?? '',
          }),
      ),
    );

    const copyMatch = this.innerHTML.match(
      /<button[^>]*data-ai-action="copy"[^>]*>/,
    );
    this.elementsBySelector.set(
      '[data-ai-action="copy"]',
      copyMatch ? [new MockAiDomElement({ 'data-ai-action': 'copy' })] : [],
    );

    const retryMatch = this.innerHTML.match(
      /<button[^>]*data-ai-action="retry"[^>]*>/,
    );
    this.elementsBySelector.set(
      '[data-ai-action="retry"]',
      retryMatch ? [new MockAiDomElement({ 'data-ai-action': 'retry' })] : [],
    );

    const holdMatch = this.innerHTML.match(
      /<button[^>]*data-ai-action="hold-confirm"[^>]*>/,
    );
    this.elementsBySelector.set(
      '[data-ai-action="hold-confirm"]',
      holdMatch
        ? [new MockAiDomElement({ 'data-ai-action': 'hold-confirm' })]
        : [],
    );

    const dismissMatch = this.innerHTML.match(
      /<button[^>]*data-ai-action="dismiss"[^>]*>/,
    );
    this.elementsBySelector.set(
      '[data-ai-action="dismiss"]',
      dismissMatch
        ? [new MockAiDomElement({ 'data-ai-action': 'dismiss' })]
        : [],
    );
  }

  querySelectorAll(selector: string): readonly MockAiDomElement[] {
    if (this.elementsBySelector.size === 0 && this.innerHTML.length > 0) {
      this.rebuildElements();
    }
    return this.elementsBySelector.get(selector) ?? [];
  }

  resetCacheAndSetHtml(html: string): void {
    this.innerHTML = html;
    this.elementsBySelector.clear();
  }
}

function createTrackedContainer(): MockAiDomContainer {
  const base = new MockAiDomContainer();
  return new Proxy(base, {
    set(target, prop, value) {
      if (prop === 'innerHTML') {
        target.resetCacheAndSetHtml(String(value));
        return true;
      }
      return Reflect.set(target, prop, value);
    },
  });
}

describe('Web SDK AI Chat Components (Phase A2)', () => {
  it('renders UniAiMessageBubble with tnum Key-Value rows, runway badge, evidence pills, and escaped HTML', () => {
    assert.equal(UniAiMessageBubble, renderUniAiMessageBubble);

    const markup = renderUniAiMessageBubble({
      id: 'msg-1',
      role: 'assistant',
      senderLabel: 'UniCortex <AI>',
      timestamp: '13:15',
      content: 'Low stock <alert> on iPhone 16 Pro.',
      runwayBadge: { label: '12d Runway · Low', tone: 'warning' },
      kvRows: [
        { label: 'On Hand', value: '18 units', tone: 'neutral' },
        { label: 'Reorder Value', value: '₹1,19,900', tone: 'warning' },
      ],
      evidence: [
        { id: 'ev-1', label: 'Stock Ledger #402', detail: '2 counters checked' },
        { id: 'ev-2', label: '7-Day Velocity' },
      ],
      showCopy: true,
      showRetry: true,
      reducedMotion: true,
    });

    assert.equal(markup.componentId, 'UniAiMessageBubble');
    assert.equal(markup.reducedMotion, true);
    assert.ok(markup.html.includes('data-component-id="UniAiMessageBubble"'));
    assert.ok(markup.html.includes('data-role="assistant"'));
    assert.ok(markup.html.includes('data-reduced-motion="true"'));
    assert.ok(markup.html.includes('UniCortex &lt;AI&gt;'));
    assert.ok(markup.html.includes('Low stock &lt;alert&gt; on iPhone 16 Pro.'));
    assert.ok(markup.html.includes('12d Runway · Low'));
    assert.ok(markup.html.includes('class="uni-ai-kv__value">18 units</dd>'));
    assert.ok(markup.html.includes('class="uni-ai-kv__value">₹1,19,900</dd>'));
    assert.ok(markup.html.includes('data-evidence-id="ev-1"'));
    assert.ok(markup.html.includes('data-evidence-id="ev-2"'));
    assert.ok(markup.html.includes('data-ai-action="copy"'));
    assert.ok(markup.html.includes('data-ai-action="retry"'));
  });

  it('mounts UniAiMessageBubble and dispatches evidence pill, Copy, and Retry callbacks', () => {
    const container = createTrackedContainer();
    const clickedEvidence: UniAiEvidencePill[] = [];
    const copiedTexts: string[] = [];
    let retryCount = 0;

    const handle = mountUniAiMessageBubble(container, {
      content: 'Restock recommendation ready.',
      evidence: [
        { id: 'ev-ledger', label: 'Stock Ledger' },
        { id: 'ev-sales', label: 'Sales Velocity' },
      ],
      showCopy: true,
      showRetry: true,
      onEvidenceClick: (pill) => clickedEvidence.push(pill),
      onCopy: (text) => copiedTexts.push(text),
      onRetry: () => {
        retryCount += 1;
      },
    });

    const pills = Array.from(container.querySelectorAll('.uni-ai-evidence-pill')) as MockAiDomElement[];
    assert.equal(pills.length, 2);
    pills[1].dispatch('click');
    pills[0].dispatch('keydown', { key: 'Enter' });

    assert.deepEqual(
      clickedEvidence.map((p) => p.id),
      ['ev-sales', 'ev-ledger'],
    );

    const copyBtn = Array.from(container.querySelectorAll('[data-ai-action="copy"]'))[0] as MockAiDomElement;
    copyBtn.dispatch('click');
    assert.deepEqual(copiedTexts, ['Restock recommendation ready.']);

    const retryBtn = Array.from(container.querySelectorAll('[data-ai-action="retry"]'))[0] as MockAiDomElement;
    retryBtn.dispatch('keydown', { key: ' ' });
    assert.equal(retryCount, 1);

    handle.update({ content: 'Updated summary.' });
    assert.ok(container.innerHTML.includes('Updated summary.'));

    handle.destroy();
    assert.equal(container.innerHTML, '');
  });

  it('renders UniAiProposalCard and enforces WebRenderOperation protectedProperties guard', () => {
    assert.equal(UniAiProposalCard, renderUniAiProposalCard);

    const operation: WebRenderOperation = {
      operationId: 'op-ai-1',
      componentId: 'UniPanel',
      componentType: 'container',
      operationType: 'variant',
      variant: 'Elevated',
      propertyUpdates: {
        a11y_semantics: 'Unsafe override',
        workflow_object_identity: 'spoofed-id',
      },
      priorityRank: 2,
      expanded: null,
      annotation: null,
    };

    const card = renderUniAiProposalCard({
      id: 'prop-1',
      title: 'Create Draft PO <Urgent>',
      description: 'Order 10 units before weekend.',
      kvRows: [{ label: 'Total', value: '₹1,19,900' }],
      holdDurationMs: 1200,
      operation,
    });

    assert.equal(card.componentId, 'UniAiProposalCard');
    assert.equal(card.variant, 'Elevated');
    assert.deepEqual(card.blockedProtectedProperties, [
      'a11y_semantics',
      'workflow_object_identity',
    ]);
    assert.ok(card.html.includes('Create Draft PO &lt;Urgent&gt;'));
    assert.ok(card.html.includes('data-ai-action="hold-confirm"'));
    assert.ok(card.html.includes('data-ai-action="dismiss"'));
    assert.ok(card.html.includes('data-hold-duration-ms="1200"'));
    assert.ok(!card.html.includes('Unsafe override'));
  });

  it('mounts UniAiProposalCard: cancels early pointer release, confirms after hold duration, supports Dismiss & reset', async () => {
    const container = createTrackedContainer();
    let confirmCount = 0;
    let dismissCount = 0;

    const handle = mountUniAiProposalCard(container, {
      title: 'Approve Restock PO',
      description: 'Requires L2 hold confirmation.',
      holdDurationMs: 30,
      onConfirm: () => {
        confirmCount += 1;
      },
      onDismiss: () => {
        dismissCount += 1;
      },
    });

    // Early release should NOT confirm
    const holdBtn = Array.from(
      container.querySelectorAll('[data-ai-action="hold-confirm"]'),
    )[0] as MockAiDomElement;
    holdBtn.dispatch('pointerdown');
    holdBtn.dispatch('pointerup');
    await new Promise((resolve) => setTimeout(resolve, 50));
    assert.equal(confirmCount, 0);
    assert.equal(handle.isConfirmed(), false);

    // Full hold should confirm
    holdBtn.dispatch('pointerdown');
    await new Promise((resolve) => setTimeout(resolve, 60));
    assert.equal(confirmCount, 1);
    assert.equal(handle.isConfirmed(), true);
    assert.ok(container.innerHTML.includes('data-confirmed="true"'));
    assert.ok(container.innerHTML.includes('is-confirmed'));

    // Reset and test Dismiss
    handle.reset();
    assert.equal(handle.isConfirmed(), false);
    assert.equal(handle.isDismissed(), false);

    const dismissBtn = Array.from(
      container.querySelectorAll('[data-ai-action="dismiss"]'),
    )[0] as MockAiDomElement;
    dismissBtn.dispatch('click');
    assert.equal(dismissCount, 1);
    assert.equal(handle.isDismissed(), true);
    assert.ok(container.innerHTML.includes('data-dismissed="true"'));

    handle.destroy();
    assert.equal(container.innerHTML, '');
  });

  it('defines Warm Ivory Light / Warm Obsidian Dark .uni-ai-* CSS rules with tnum and 48px targets', () => {
    const css = readFileSync(
      new URL('../src/styles/unidesign.components.css', import.meta.url),
      'utf8',
    );
    assert.ok(css.includes('.uni-ai-bubble'));
    assert.ok(css.includes('[data-theme="dark"] .uni-ai-bubble--assistant'));
    assert.ok(css.includes('.uni-ai-kv__value'));
    assert.ok(css.includes('font-variant-numeric: tabular-nums;'));
    assert.ok(css.includes('.uni-ai-evidence-pill'));
    assert.ok(css.includes('.uni-ai-hold-btn'));
    assert.ok(css.includes('.uni-ai-dismiss-btn'));
    assert.ok(css.includes('min-height: 48px;'));
  });
});
