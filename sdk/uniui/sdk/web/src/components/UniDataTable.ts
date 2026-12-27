import { escapeHtml, type UniRenderedMarkup } from './types.ts';

export interface UniTableColumnWeb {
  readonly key: string;
  readonly title: string;
  readonly widthPx?: number;
  readonly numeric?: boolean;
}

export interface UniTableRowWeb {
  readonly id: string;
  readonly cells: Readonly<Record<string, string>>;
}

export interface UniDataTableProps {
  readonly columns: readonly UniTableColumnWeb[];
  readonly rows: readonly UniTableRowWeb[];
  readonly caption?: string;
  readonly ariaLabel?: string;
  readonly compact?: boolean;
  readonly emptyMessage?: string;
  readonly reducedMotion?: boolean;
}

function buildColumnStyle(column: UniTableColumnWeb): string {
  const parts: string[] = [];
  if (typeof column.widthPx === 'number' && Number.isFinite(column.widthPx) && column.widthPx > 0) {
    const px = Math.round(column.widthPx);
    parts.push(`width:${px}px;min-width:${px}px;`);
  }
  if (column.numeric) {
    parts.push('text-align:right;font-variant-numeric:tabular-nums;');
  } else {
    parts.push('text-align:left;');
  }
  return parts.join('');
}

export function renderUniDataTable(props: UniDataTableProps): UniRenderedMarkup {
  const variant = props.compact ? 'Compact' : 'Standard';
  const reducedMotion = props.reducedMotion ?? true;
  const a11yLabel = props.ariaLabel ?? props.caption ?? 'Data table';
  const compactClass = props.compact ? ' uni-data-table--compact' : '';
  const motionAttr = reducedMotion ? ' data-reduced-motion="true"' : '';

  const captionHtml = props.caption
    ? `<caption class="uni-data-table__caption">${escapeHtml(props.caption)}</caption>`
    : '';

  const headerCellsHtml = props.columns
    .map((col) => {
      const numericClass = col.numeric ? ' uni-data-table__cell--numeric' : '';
      const style = buildColumnStyle(col);
      return `<th scope="col" class="uni-data-table__th${numericClass}" data-column-key="${escapeHtml(col.key)}" style="${style}">${escapeHtml(col.title)}</th>`;
    })
    .join('');

  const bodyRowsHtml =
    props.rows.length > 0
      ? props.rows
          .map((row) => {
            const cellsHtml = props.columns
              .map((col) => {
                const numericClass = col.numeric ? ' uni-data-table__cell--numeric' : '';
                const style = buildColumnStyle(col);
                const cellValue = row.cells[col.key] ?? '—';
                return `<td class="uni-data-table__td${numericClass}" data-column-key="${escapeHtml(col.key)}" style="${style}">${escapeHtml(cellValue)}</td>`;
              })
              .join('');
            return `<tr class="uni-data-table__row" data-row-id="${escapeHtml(row.id)}">${cellsHtml}</tr>`;
          })
          .join('')
      : `<tr class="uni-data-table__empty-row"><td class="uni-data-table__empty" colspan="${Math.max(1, props.columns.length)}">${escapeHtml(props.emptyMessage ?? 'No rows available')}</td></tr>`;

  const html = [
    `<div class="uni-data-table${compactClass}" data-component-id="UniDataTable" data-variant="${variant}"${motionAttr} style="overflow-x:auto">`,
    `<table class="uni-data-table__table" aria-label="${escapeHtml(a11yLabel)}">`,
    captionHtml,
    `<thead class="uni-data-table__thead"><tr class="uni-data-table__header-row">${headerCellsHtml}</tr></thead>`,
    `<tbody class="uni-data-table__tbody">${bodyRowsHtml}</tbody>`,
    `</table>`,
    `</div>`,
  ].join('');

  return {
    componentId: 'UniDataTable',
    html,
    a11yLabel,
    variant,
    reducedMotion,
    blockedProtectedProperties: [],
  };
}

export const UniDataTable = renderUniDataTable;
