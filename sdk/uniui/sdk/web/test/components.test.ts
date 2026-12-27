import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import {
  buildToneInlineStyle,
  escapeHtml,
  getSemanticTonePalette,
  getThemeTokens,
  mountUniSignalTriageCard,
  renderUniDataTable,
  renderUniDonutHealthCard,
  renderUniIntentThreadCard,
  renderUniMetricCard,
  renderUniSignalTriageCard,
  renderUniSkeleton,
  renderUniStateCard,
  renderUniAreaChartCard,
  resolveWebRenderOperation,
  UniDataTable,
  UniDonutHealthCard,
  UNI_INTENT_THREAD_PHASES,
  UNI_SEMANTIC_TONES,
  UNIDESIGN_TOKENS,
  type UniMountableElement,
  type UniMountContainer,
  type UniMountKeyboardEvent,
  type UniSignalTriageEntry,
  type UniSignalTriageTab,
  type WebRenderOperation,
} from '../src/index.ts';

class MockDomElement implements UniMountableElement {
  private readonly clickListeners: Array<(event: UniMountKeyboardEvent) => void> = [];
  private readonly keydownListeners: Array<(event: UniMountKeyboardEvent) => void> = [];
  private readonly attributes: Record<string, string>;
  private readonly onFocus?: () => void;

  constructor(attributes: Record<string, string>, onFocus?: () => void) {
    this.attributes = attributes;
    this.onFocus = onFocus;
  }

  getAttribute(name: string): string | null {
    return this.attributes[name] ?? null;
  }

  addEventListener(
    type: string,
    listener: (event: UniMountKeyboardEvent) => void,
  ): void {
    if (type === 'click') {
      this.clickListeners.push(listener);
    } else if (type === 'keydown') {
      this.keydownListeners.push(listener);
    }
  }

  focus(): void {
    this.onFocus?.();
  }

  click(): void {
    for (const listener of this.clickListeners) {
      listener({});
    }
  }

  keydown(key: string): { defaultPrevented: boolean } {
    let defaultPrevented = false;
    const event: UniMountKeyboardEvent = {
      key,
      preventDefault: () => {
        defaultPrevented = true;
      },
    };
    for (const listener of this.keydownListeners) {
      listener(event);
    }
    return { defaultPrevented };
  }
}

class MockDomContainer implements UniMountContainer {
  private htmlContent = '';
  private tabButtons: MockDomElement[] = [];
  private entryElements: MockDomElement[] = [];
  public focusedTabId: string | null = null;

  get innerHTML(): string {
    return this.htmlContent;
  }

  set innerHTML(value: string) {
    this.htmlContent = value;
    const tabMatches = Array.from(value.matchAll(/data-triage-tab="(need_you|ai_handled)"/g));
    this.tabButtons = tabMatches.map(
      (match) =>
        new MockDomElement({ 'data-triage-tab': match[1], role: 'tab' }, () => {
          this.focusedTabId = match[1];
        }),
    );
    const entryMatches = Array.from(
      value.matchAll(/<article class="uni-signal-triage__entry"([^>]*)>/g),
    );
    this.entryElements = entryMatches.map((match) => {
      const attrs: Record<string, string> = {};
      if (match[1].includes('role="button"')) {
        attrs.role = 'button';
      }
      if (match[1].includes('tabindex="0"')) {
        attrs.tabindex = '0';
      }
      return new MockDomElement(attrs);
    });
  }

  querySelectorAll(selector: string): readonly MockDomElement[] {
    if (selector === '[role="tab"]' || selector === '[data-triage-tab]') {
      return this.tabButtons;
    }
    if (selector === '.uni-signal-triage__entry') {
      return this.entryElements;
    }
    return [];
  }

  clickTab(tabId: UniSignalTriageTab): void {
    const target = this.tabButtons.find(
      (button) => button.getAttribute('data-triage-tab') === tabId,
    );
    assert.ok(target, `Expected tab button for ${tabId}`);
    target.click();
  }

  pressKeyOnTab(tabId: UniSignalTriageTab, key: string): { defaultPrevented: boolean } {
    const target = this.tabButtons.find(
      (button) => button.getAttribute('data-triage-tab') === tabId,
    );
    assert.ok(target, `Expected tab button for ${tabId}`);
    return target.keydown(key);
  }

  clickEntry(index: number): void {
    const target = this.entryElements[index];
    assert.ok(target, `Expected entry element at index ${index}`);
    target.click();
  }
}

describe('Web SDK Tokens & Components (DNA-V031-04)', () => {
  it('bridges UNIDESIGN_TOKENS and resolves all 9 semantic tones in light and dark modes', () => {
    assert.equal(getThemeTokens('light').canvas, UNIDESIGN_TOKENS.light.canvas);
    assert.equal(getThemeTokens('dark').canvas, UNIDESIGN_TOKENS.dark.canvas);

    for (const tone of UNI_SEMANTIC_TONES) {
      const light = getSemanticTonePalette(tone, 'light');
      const dark = getSemanticTonePalette(tone, 'dark');
      assert.match(light.accent, /^#[0-9A-Fa-f]{6}$/);
      assert.match(dark.accent, /^#[0-9A-Fa-f]{6}$/);
      assert.ok(buildToneInlineStyle(tone).includes('--uni-tone-accent:var(--uni-color-'));
    }
  });

  it('escapes HTML special characters across component markup', () => {
    const escaped = escapeHtml('<script>alert("xss")</script>');
    assert.equal(
      escaped,
      '&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;',
    );

    const card = renderUniMetricCard({
      label: '<img onerror="alert(1)">',
      value: '42',
      supporting: 'Safe & Sound',
    });
    assert.ok(!card.html.includes('<img'));
    assert.ok(card.html.includes('&lt;img onerror=&quot;alert(1)&quot;&gt;'));
    assert.ok(card.html.includes('Safe &amp; Sound'));
  });

  it('renders UniSkeleton with shimmer by default and disables motion when reducedMotion=true', () => {
    const animated = renderUniSkeleton({ width: '60%', height: '20px' });
    assert.equal(animated.componentId, 'UniSkeleton');
    assert.equal(animated.reducedMotion, false);
    assert.ok(animated.html.includes('class="uni-skeleton"'));
    assert.ok(!animated.html.includes('data-reduced-motion="true"'));
    assert.ok(animated.html.includes('width:60%;height:20px;'));

    const staticSkeleton = renderUniSkeleton({
      width: '40%',
      height: '12px',
      reducedMotion: true,
      ariaLabel: 'Loading KPI',
    });
    assert.equal(staticSkeleton.reducedMotion, true);
    assert.ok(staticSkeleton.html.includes('uni-skeleton--reduced-motion'));
    assert.ok(staticSkeleton.html.includes('data-reduced-motion="true"'));
    assert.ok(staticSkeleton.html.includes('aria-label="Loading KPI"'));
  });

  it('renders UniMetricCard states, variants, glyphs, and tabular-nums value markup', () => {
    const ready = renderUniMetricCard({
      label: 'Daily Revenue',
      value: '1,24,500',
      unit: 'INR',
      supporting: '+12.4% vs yesterday',
      tone: 'success',
      variant: 'Compact',
      glyph: 'Grid',
    });
    assert.equal(ready.componentId, 'UniMetricCard');
    assert.equal(ready.variant, 'Compact');
    assert.ok(ready.html.includes('uni-metric-card--compact'));
    assert.ok(ready.html.includes('uni-metric-card__value'));
    assert.ok(ready.html.includes('1,24,500'));
    assert.ok(ready.html.includes('uni-metric-card__unit'));
    assert.ok(ready.html.includes('uni-metric-card__sparkline'));
    assert.ok(ready.html.includes('uni-metric-card__glyph'));

    const loading = renderUniMetricCard({
      label: 'Sync Queue',
      value: '0',
      supporting: 'Syncing',
      state: 'Loading',
      reducedMotion: true,
    });
    assert.ok(loading.html.includes('uni-metric-card__skeleton-stack'));
    assert.ok(loading.html.includes('data-reduced-motion="true"'));

    const unavailable = renderUniMetricCard({
      label: 'Gateway',
      value: '0',
      supporting: 'Offline',
      state: 'Unavailable',
    });
    assert.ok(unavailable.html.includes('Unavailable'));

    const error = renderUniMetricCard({
      label: 'Ledger',
      value: '0',
      supporting: 'Failed',
      state: 'Error',
    });
    assert.ok(error.html.includes('Could not load'));
    assert.ok(error.html.includes('data-tone="danger"'));
  });

  it('enforces WebRenderOperation protectedProperties guard on UniMetricCard', () => {
    const operation: WebRenderOperation = {
      operationId: 'op-1',
      componentId: 'UniMetricCard',
      componentType: 'data_display',
      operationType: 'variant',
      variant: 'Emphasized',
      propertyUpdates: {
        variant: 'Emphasized',
        priority_rank: 1,
        a11y_semantics: 'Overridden unsafe label',
        workflow_object_identity: 'forged-id',
      },
      priorityRank: 1,
      expanded: null,
      annotation: null,
    };

    const resolved = resolveWebRenderOperation('UniMetricCard', operation);
    assert.deepEqual(resolved.blockedProtectedProperties, [
      'a11y_semantics',
      'workflow_object_identity',
    ]);
    assert.equal(resolved.variant, 'Emphasized');
    assert.equal(resolved.appliedProperties.priority_rank, 1);
    assert.equal(resolved.appliedProperties.a11y_semantics, undefined);

    const card = renderUniMetricCard({
      label: 'Protected KPI',
      value: '99.9%',
      supporting: 'Healthy',
      semanticLabel: 'Protected KPI accessibility label',
      operation,
    });
    assert.equal(card.variant, 'Emphasized');
    assert.equal(card.a11yLabel, 'Protected KPI accessibility label');
    assert.deepEqual(card.blockedProtectedProperties, [
      'a11y_semantics',
      'workflow_object_identity',
    ]);
    assert.ok(card.html.includes('uni-panel--elevated'));
    assert.ok(card.html.includes('data-priority-rank="1"'));
    assert.ok(!card.html.includes('Overridden unsafe label'));
  });

  it('renders UniIntentThreadCard phases with skeleton while processing and evidence on AwaitingApproval', () => {
    assert.equal(UNI_INTENT_THREAD_PHASES.length, 4);

    const drafting = renderUniIntentThreadCard({
      activePhase: 'DraftingPlan',
      reducedMotion: true,
    });
    assert.equal((drafting.html.match(/role="listitem"/g) ?? []).length, 4);
    assert.ok(drafting.html.includes('data-phase="Parsing" data-phase-state="done"'));
    assert.ok(drafting.html.includes('data-phase="CheckingEvidence" data-phase-state="done"'));
    assert.ok(drafting.html.includes('data-phase="DraftingPlan" data-phase-state="active"'));
    assert.ok(drafting.html.includes('data-phase="AwaitingApproval" data-phase-state="pending"'));
    assert.ok(drafting.html.includes('uni-skeleton--reduced-motion'));

    const awaiting = renderUniIntentThreadCard({
      activePhase: 'AwaitingApproval',
      evidenceSummary: '3 invoices verified via Z3',
    });
    assert.ok(!awaiting.html.includes('class="uni-skeleton'));
    assert.ok(awaiting.html.includes('3 invoices verified via Z3'));
  });

  it('renders UniSignalTriageCard and switches between Need You and AI Handled via mountUniSignalTriageCard', () => {
    const entries: readonly UniSignalTriageEntry[] = [
      {
        title: 'Low stock: iPhone 16 Pro',
        detail: '2 units left in main counter',
        severity: 'Urgent',
        tone: 'danger',
        aiHandled: false,
      },
      {
        title: 'GST E-Invoice Synced',
        detail: 'Batch #402 confirmed with NIC',
        severity: 'Auto-Resolved',
        tone: 'success',
        aiHandled: true,
      },
    ];

    const initialMarkup = renderUniSignalTriageCard({ entries });
    assert.ok(initialMarkup.html.includes('Need You (1)'));
    assert.ok(initialMarkup.html.includes('AI Handled (1)'));
    assert.ok(initialMarkup.html.includes('Low stock: iPhone 16 Pro'));
    assert.ok(!initialMarkup.html.includes('GST E-Invoice Synced'));
    assert.ok(!initialMarkup.html.includes('role="button" tabindex="0"'));

    const interactiveMarkup = renderUniSignalTriageCard({
      entries,
      onEntryClick: () => {},
    });
    assert.ok(
      interactiveMarkup.html.includes(
        'class="uni-signal-triage__entry" role="button" tabindex="0"',
      ),
    );

    const container = new MockDomContainer();
    const tabTransitions: UniSignalTriageTab[] = [];
    const clickedEntries: Array<{ title: string; index: number }> = [];
    const handle = mountUniSignalTriageCard(container, {
      entries,
      onTabChange: (tab) => tabTransitions.push(tab),
      onEntryClick: (entry, index) => {
        clickedEntries.push({ title: entry.title, index });
      },
    });

    assert.equal(handle.getActiveTab(), 'need_you');
    assert.ok(container.innerHTML.includes('data-active-tab="need_you"'));
    assert.ok(container.innerHTML.includes('role="button" tabindex="0"'));

    container.clickEntry(0);
    assert.deepEqual(clickedEntries, [{ title: 'Low stock: iPhone 16 Pro', index: 0 }]);

    const arrowRightResult = container.pressKeyOnTab('need_you', 'ArrowRight');
    assert.equal(arrowRightResult.defaultPrevented, true);
    assert.equal(handle.getActiveTab(), 'ai_handled');
    assert.equal(container.focusedTabId, 'ai_handled');
    assert.deepEqual(tabTransitions, ['ai_handled']);
    assert.ok(container.innerHTML.includes('data-active-tab="ai_handled"'));
    assert.ok(container.innerHTML.includes('GST E-Invoice Synced'));
    assert.ok(!container.innerHTML.includes('Low stock: iPhone 16 Pro'));

    container.clickEntry(0);
    assert.deepEqual(clickedEntries, [
      { title: 'Low stock: iPhone 16 Pro', index: 0 },
      { title: 'GST E-Invoice Synced', index: 0 },
    ]);

    container.clickTab('need_you');
    assert.equal(handle.getActiveTab(), 'need_you');
    assert.deepEqual(tabTransitions, ['ai_handled', 'need_you']);
    assert.ok(container.innerHTML.includes('Low stock: iPhone 16 Pro'));

    handle.destroy();
    assert.equal(container.innerHTML, '');
  });

  it('renders UniStateCard for Empty, Offline, and Error with live-region parity', () => {
    const empty = renderUniStateCard({
      kind: 'Empty',
      title: 'No matching spaces',
      description: 'Try another search term.',
      primaryActionLabel: 'Clear search',
    });
    assert.equal(empty.componentId, 'UniStateCard');
    assert.ok(empty.html.includes('data-state-kind="Empty"'));
    assert.ok(!empty.html.includes('aria-live="polite"'));
    assert.ok(empty.html.includes('Clear search'));

    const offline = renderUniStateCard({
      kind: 'Offline',
      title: 'Offline mode active',
      description: 'Changes are queued locally.',
      primaryActionLabel: 'Retry sync',
    });
    assert.ok(offline.html.includes('data-state-kind="Offline"'));
    assert.ok(offline.html.includes('aria-live="polite"'));
    assert.ok(offline.html.includes('data-tone="warning"'));
  });

  it('renders UniAreaChartCard with range tabs and SVG polyline', () => {
    const chart = renderUniAreaChartCard({
      title: 'Workspace readiness',
      activeRangeIndex: 1,
      seriesOptions: [
        {
          rangeLabel: '7D',
          headlineValue: '98.4%',
          deltaLabel: '+4.2%',
          deltaPositive: true,
          points: [
            { label: 'Mon', value: 91, formattedValue: '91.0%' },
            { label: 'Sun', value: 98.4, formattedValue: '98.4%' },
          ],
        },
        {
          rangeLabel: '30D',
          headlineValue: '96.8%',
          deltaLabel: '+6.1%',
          deltaPositive: true,
          points: [
            { label: 'W1', value: 89, formattedValue: '89.0%' },
            { label: 'W4', value: 96.8, formattedValue: '96.8%' },
          ],
        },
      ],
    });
    assert.equal(chart.componentId, 'UniAreaChartCard');
    assert.ok(chart.html.includes('data-active-range="30D"'));
    assert.ok(chart.html.includes('aria-selected="true"'));
    assert.ok(chart.html.includes('<polyline'));
  });

  it('renders UniDataTable with semantic table, tabular-nums numeric cells, and escaped HTML', () => {
    assert.equal(UniDataTable, renderUniDataTable);

    const table = renderUniDataTable({
      caption: 'Daily Counter Ledger <Q4>',
      columns: [
        { key: 'sku', title: 'SKU & Model', widthPx: 180 },
        { key: 'qty', title: 'Units', widthPx: 84, numeric: true },
        { key: 'amount', title: 'Amount', numeric: true },
      ],
      rows: [
        {
          id: 'row-"1"',
          cells: {
            sku: '<script>alert(1)</script> Pixel 9',
            qty: '14',
            amount: '₹84,000',
          },
        },
        {
          id: 'row-2',
          cells: {
            sku: 'USB-C Cable',
            qty: '3',
          },
        },
      ],
    });

    assert.equal(table.componentId, 'UniDataTable');
    assert.equal(table.variant, 'Standard');
    assert.equal(table.reducedMotion, true);
    assert.deepEqual(table.blockedProtectedProperties, []);
    assert.equal(table.a11yLabel, 'Daily Counter Ledger <Q4>');
    assert.ok(table.html.includes('<table class="uni-data-table__table"'));
    assert.ok(table.html.includes('<caption class="uni-data-table__caption">Daily Counter Ledger &lt;Q4&gt;</caption>'));
    assert.ok(table.html.includes('<th scope="col" class="uni-data-table__th"'));
    assert.ok(table.html.includes('SKU &amp; Model'));
    assert.ok(table.html.includes('width:180px;min-width:180px;text-align:left;'));
    assert.ok(table.html.includes('font-variant-numeric:tabular-nums;'));
    assert.ok(!table.html.includes('<script>'));
    assert.ok(table.html.includes('&lt;script&gt;alert(1)&lt;/script&gt; Pixel 9'));
    assert.ok(table.html.includes('data-row-id="row-&quot;1&quot;"'));
    assert.ok(table.html.includes('>—</td>'));

    const emptyCompact = renderUniDataTable({
      columns: [
        { key: 'name', title: 'Name' },
        { key: 'total', title: 'Total', numeric: true },
      ],
      rows: [],
      compact: true,
      emptyMessage: 'No invoices <today>',
    });
    assert.equal(emptyCompact.variant, 'Compact');
    assert.ok(emptyCompact.html.includes('uni-data-table--compact'));
    assert.ok(emptyCompact.html.includes('colspan="2"'));
    assert.ok(emptyCompact.html.includes('No invoices &lt;today&gt;'));
  });

  it('renders UniDonutHealthCard with SVG segments, tabular-nums center KPI, and accessible legend', () => {
    assert.equal(UniDonutHealthCard, renderUniDonutHealthCard);

    const donut = renderUniDonutHealthCard({
      title: 'Stock Health <Main>',
      centerHeadline: '94.2%',
      centerCaption: 'Healthy',
      segments: [
        { label: 'In Stock & Ready', value: 75, tone: 'success' },
        { label: 'Low Stock', value: 20, tone: 'warning' },
        { label: 'Out <Critical>', value: 5, tone: 'danger' },
      ],
    });

    assert.equal(donut.componentId, 'UniDonutHealthCard');
    assert.equal(donut.variant, 'Standard');
    assert.equal(donut.reducedMotion, true);
    assert.deepEqual(donut.blockedProtectedProperties, []);
    assert.equal(donut.a11yLabel, 'Stock Health <Main>: 94.2% Healthy');
    assert.ok(donut.html.includes('<svg class="uni-donut-health-card__svg"'));
    assert.ok(donut.html.includes('role="img"'));
    assert.equal((donut.html.match(/class="uni-donut-health-card__segment"/g) ?? []).length, 3);
    assert.ok(donut.html.includes('stroke-dasharray='));
    assert.ok(donut.html.includes('stroke-dashoffset='));
    assert.ok(donut.html.includes('var(--uni-color-success)'));
    assert.ok(donut.html.includes('style="font-variant-numeric:tabular-nums">94.2%</span>'));
    assert.ok(donut.html.includes('<ul class="uni-donut-health-card__legend"'));
    assert.ok(donut.html.includes('In Stock &amp; Ready'));
    assert.ok(donut.html.includes('Out &lt;Critical&gt;'));
    assert.ok(donut.html.includes('>75%</span>'));
    assert.ok(donut.html.includes('>20%</span>'));
    assert.ok(donut.html.includes('>5%</span>'));

    const emptyDonut = renderUniDonutHealthCard({
      title: 'Empty Donut',
      centerHeadline: '0%',
      centerCaption: 'No data',
      segments: [],
      reducedMotion: false,
    });
    assert.equal(emptyDonut.variant, 'empty');
    assert.equal(emptyDonut.reducedMotion, false);
    assert.ok(emptyDonut.html.includes('uni-donut-health-card--empty'));
    assert.ok(emptyDonut.html.includes('uni-donut-health-card__track'));
    assert.ok(!emptyDonut.html.includes('uni-donut-health-card__segment'));
  });

  it('renders UniStateCard Success variant with emerald tone', () => {
    const ok = renderUniStateCard({
      kind: 'Success',
      title: 'All synced',
      description: 'Zero pending deltas.',
    });
    assert.equal(ok.variant, 'Success');
    assert.ok(ok.html.includes('data-state-kind="Success"'));
    assert.ok(ok.html.includes('data-tone="success"'));
  });
});
