import type { WebRenderOperation } from '../adapter.ts';
import {
  TRUSTED_COMPONENT_CATALOGUE,
  type RegisteredComponent,
} from '../generated_contracts.ts';
import { buildToneInlineStyle, type UniSemanticTone } from '../tokens.ts';

export interface UniRenderedMarkup {
  readonly componentId: string;
  readonly html: string;
  readonly a11yLabel: string;
  readonly variant: string;
  readonly reducedMotion: boolean;
  readonly blockedProtectedProperties: readonly string[];
}

export interface ResolvedWebOperation {
  readonly variant: string | null;
  readonly priorityRank: number | null;
  readonly expanded: boolean | null;
  readonly annotation: string | null;
  readonly appliedProperties: Readonly<Record<string, string | number | boolean>>;
  readonly blockedProtectedProperties: readonly string[];
}

const HTML_ESCAPE_MAP: Readonly<Record<string, string>> = {
  '&': '&amp;',
  '<': '&lt;',
  '>': '&gt;',
  '"': '&quot;',
  "'": '&#39;',
};

export function escapeHtml(value: string): string {
  return value.replace(/[&<>"']/g, (char) => HTML_ESCAPE_MAP[char] ?? char);
}

export function resolveWebRenderOperation(
  componentId: string,
  operation: WebRenderOperation | null | undefined,
  catalogue: readonly RegisteredComponent[] = TRUSTED_COMPONENT_CATALOGUE,
): ResolvedWebOperation {
  if (!operation || operation.componentId !== componentId) {
    return {
      variant: null,
      priorityRank: null,
      expanded: null,
      annotation: null,
      appliedProperties: {},
      blockedProtectedProperties: [],
    };
  }

  const registered = catalogue.find((entry) => entry.componentId === componentId);
  const protectedProps = new Set<string>(registered?.capability.protectedProperties ?? []);
  const allowedProps = new Set<string>(registered?.capability.allowedProperties ?? []);
  const allowedVariants = new Set<string>(registered?.capability.allowedVariants ?? []);

  const appliedProperties: Record<string, string | number | boolean> = {};
  const blockedProtectedProperties: string[] = [];

  for (const [key, value] of Object.entries(operation.propertyUpdates)) {
    if (protectedProps.has(key)) {
      blockedProtectedProperties.push(key);
      continue;
    }
    if (allowedProps.size === 0 || allowedProps.has(key)) {
      appliedProperties[key] = value;
    }
  }

  const candidateVariant = operation.variant ?? null;
  const resolvedVariant =
    candidateVariant !== null &&
    (allowedVariants.size === 0 || allowedVariants.has(candidateVariant))
      ? candidateVariant
      : null;

  return {
    variant: resolvedVariant,
    priorityRank: operation.priorityRank ?? null,
    expanded: operation.expanded ?? null,
    annotation: operation.annotation ?? null,
    appliedProperties,
    blockedProtectedProperties,
  };
}

export function renderStatusBadgeMarkup(
  label: string,
  tone: UniSemanticTone = 'neutral',
): string {
  const safeLabel = escapeHtml(label);
  const toneStyle = buildToneInlineStyle(tone);
  return `<span class="uni-status-badge" data-tone="${tone}" style="${toneStyle}"><span class="uni-status-badge__dot" aria-hidden="true"></span><span>${safeLabel}</span></span>`;
}
