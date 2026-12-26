import { UNIDESIGN_TOKENS } from './generated_contracts.ts';

export type UniThemeMode = 'light' | 'dark';

export const UNI_SEMANTIC_TONES = [
  'primary',
  'success',
  'warning',
  'danger',
  'info',
  'indigo',
  'rose',
  'evergreen',
  'neutral',
] as const;

export type UniSemanticTone = (typeof UNI_SEMANTIC_TONES)[number];

export interface UniTonePalette {
  readonly accent: string;
  readonly background: string;
  readonly foreground: string;
  readonly border: string;
}

export interface UniToneCssVars {
  readonly accentVar: string;
  readonly backgroundVar: string;
  readonly foregroundVar: string;
  readonly borderVar: string;
}

export type UniTokenLight = typeof UNIDESIGN_TOKENS.light;
export type UniTokenDark = typeof UNIDESIGN_TOKENS.dark;

export const UNI_TOKENS = UNIDESIGN_TOKENS;

export const UNI_TONE_CSS_VARS: Readonly<Record<UniSemanticTone, UniToneCssVars>> = {
  primary: {
    accentVar: 'var(--uni-color-primary)',
    backgroundVar: 'var(--uni-color-primary-container)',
    foregroundVar: 'var(--uni-color-on-primary-container)',
    borderVar: 'var(--uni-color-primary)',
  },
  success: {
    accentVar: 'var(--uni-color-success)',
    backgroundVar: 'var(--uni-color-emerald-soft)',
    foregroundVar: 'var(--uni-color-on-emerald-soft)',
    borderVar: 'var(--uni-color-success)',
  },
  warning: {
    accentVar: 'var(--uni-color-warning)',
    backgroundVar: 'var(--uni-color-amber-soft)',
    foregroundVar: 'var(--uni-color-on-amber-soft)',
    borderVar: 'var(--uni-color-warning)',
  },
  danger: {
    accentVar: 'var(--uni-color-danger)',
    backgroundVar: 'var(--uni-color-coral-soft)',
    foregroundVar: 'var(--uni-color-on-coral-soft)',
    borderVar: 'var(--uni-color-danger)',
  },
  info: {
    accentVar: 'var(--uni-color-info)',
    backgroundVar: 'var(--uni-color-secondary-container)',
    foregroundVar: 'var(--uni-color-on-secondary-container)',
    borderVar: 'var(--uni-color-info)',
  },
  indigo: {
    accentVar: 'var(--uni-color-indigo)',
    backgroundVar: 'var(--uni-color-indigo-soft)',
    foregroundVar: 'var(--uni-color-on-indigo-soft)',
    borderVar: 'var(--uni-color-indigo)',
  },
  rose: {
    accentVar: 'var(--uni-color-rose)',
    backgroundVar: 'var(--uni-color-rose-soft)',
    foregroundVar: 'var(--uni-color-on-rose-soft)',
    borderVar: 'var(--uni-color-rose)',
  },
  evergreen: {
    accentVar: 'var(--uni-color-secondary)',
    backgroundVar: 'var(--uni-color-secondary-container)',
    foregroundVar: 'var(--uni-color-on-secondary-container)',
    borderVar: 'var(--uni-color-secondary)',
  },
  neutral: {
    accentVar: 'var(--uni-color-text-secondary)',
    backgroundVar: 'var(--uni-color-surface-subtle)',
    foregroundVar: 'var(--uni-color-text)',
    borderVar: 'var(--uni-color-border-strong)',
  },
} as const;

export const UNI_SEMANTIC_TONE_MAP: Readonly<
  Record<UniThemeMode, Readonly<Record<UniSemanticTone, UniTonePalette>>>
> = {
  light: {
    primary: {
      accent: UNIDESIGN_TOKENS.light.primary,
      background: UNIDESIGN_TOKENS.light.primaryContainer,
      foreground: UNIDESIGN_TOKENS.light.onPrimaryContainer,
      border: UNIDESIGN_TOKENS.light.primary,
    },
    success: {
      accent: UNIDESIGN_TOKENS.light.success,
      background: UNIDESIGN_TOKENS.light.emeraldSoft,
      foreground: UNIDESIGN_TOKENS.light.onEmeraldSoft,
      border: UNIDESIGN_TOKENS.light.success,
    },
    warning: {
      accent: UNIDESIGN_TOKENS.light.warning,
      background: UNIDESIGN_TOKENS.light.amberSoft,
      foreground: UNIDESIGN_TOKENS.light.onAmberSoft,
      border: UNIDESIGN_TOKENS.light.warning,
    },
    danger: {
      accent: UNIDESIGN_TOKENS.light.danger,
      background: UNIDESIGN_TOKENS.light.coralSoft,
      foreground: UNIDESIGN_TOKENS.light.onCoralSoft,
      border: UNIDESIGN_TOKENS.light.danger,
    },
    info: {
      accent: UNIDESIGN_TOKENS.light.info,
      background: UNIDESIGN_TOKENS.light.secondaryContainer,
      foreground: UNIDESIGN_TOKENS.light.onSecondaryContainer,
      border: UNIDESIGN_TOKENS.light.info,
    },
    indigo: {
      accent: UNIDESIGN_TOKENS.light.indigo,
      background: UNIDESIGN_TOKENS.light.indigoSoft,
      foreground: UNIDESIGN_TOKENS.light.onIndigoSoft,
      border: UNIDESIGN_TOKENS.light.indigo,
    },
    rose: {
      accent: UNIDESIGN_TOKENS.light.rose,
      background: UNIDESIGN_TOKENS.light.roseSoft,
      foreground: UNIDESIGN_TOKENS.light.onRoseSoft,
      border: UNIDESIGN_TOKENS.light.rose,
    },
    evergreen: {
      accent: UNIDESIGN_TOKENS.light.evergreen,
      background: UNIDESIGN_TOKENS.light.secondaryContainer,
      foreground: UNIDESIGN_TOKENS.light.onSecondaryContainer,
      border: UNIDESIGN_TOKENS.light.evergreen,
    },
    neutral: {
      accent: UNIDESIGN_TOKENS.light.textSecondary,
      background: UNIDESIGN_TOKENS.light.surfaceSubtle,
      foreground: UNIDESIGN_TOKENS.light.text,
      border: UNIDESIGN_TOKENS.light.borderStrong,
    },
  },
  dark: {
    primary: {
      accent: UNIDESIGN_TOKENS.dark.primary,
      background: UNIDESIGN_TOKENS.dark.primaryContainer,
      foreground: UNIDESIGN_TOKENS.dark.onPrimaryContainer,
      border: UNIDESIGN_TOKENS.dark.primary,
    },
    success: {
      accent: UNIDESIGN_TOKENS.dark.success,
      background: UNIDESIGN_TOKENS.dark.emeraldSoft,
      foreground: UNIDESIGN_TOKENS.dark.onEmeraldSoft,
      border: UNIDESIGN_TOKENS.dark.success,
    },
    warning: {
      accent: UNIDESIGN_TOKENS.dark.warning,
      background: UNIDESIGN_TOKENS.dark.amberSoft,
      foreground: UNIDESIGN_TOKENS.dark.onWarning,
      border: UNIDESIGN_TOKENS.dark.warning,
    },
    danger: {
      accent: UNIDESIGN_TOKENS.dark.danger,
      background: UNIDESIGN_TOKENS.dark.coralSoft,
      foreground: UNIDESIGN_TOKENS.dark.onDanger,
      border: UNIDESIGN_TOKENS.dark.danger,
    },
    info: {
      accent: UNIDESIGN_TOKENS.dark.info,
      background: UNIDESIGN_TOKENS.dark.secondaryContainer,
      foreground: UNIDESIGN_TOKENS.dark.onSecondaryContainer,
      border: UNIDESIGN_TOKENS.dark.info,
    },
    indigo: {
      accent: UNIDESIGN_TOKENS.dark.indigo,
      background: UNIDESIGN_TOKENS.dark.indigoSoft,
      foreground: UNIDESIGN_TOKENS.dark.onIndigoSoft,
      border: UNIDESIGN_TOKENS.dark.indigo,
    },
    rose: {
      accent: UNIDESIGN_TOKENS.dark.rose,
      background: UNIDESIGN_TOKENS.dark.roseSoft,
      foreground: UNIDESIGN_TOKENS.dark.onRoseSoft,
      border: UNIDESIGN_TOKENS.dark.rose,
    },
    evergreen: {
      accent: UNIDESIGN_TOKENS.dark.secondary,
      background: UNIDESIGN_TOKENS.dark.secondaryContainer,
      foreground: UNIDESIGN_TOKENS.dark.onSecondaryContainer,
      border: UNIDESIGN_TOKENS.dark.secondary,
    },
    neutral: {
      accent: UNIDESIGN_TOKENS.dark.textSecondary,
      background: UNIDESIGN_TOKENS.dark.surfaceSubtle,
      foreground: UNIDESIGN_TOKENS.dark.text,
      border: UNIDESIGN_TOKENS.dark.borderStrong,
    },
  },
} as const;

export function getThemeTokens(mode: UniThemeMode): UniTokenLight | UniTokenDark {
  return mode === 'dark' ? UNIDESIGN_TOKENS.dark : UNIDESIGN_TOKENS.light;
}

export function getSemanticTonePalette(
  tone: UniSemanticTone,
  mode: UniThemeMode = 'light',
): UniTonePalette {
  return UNI_SEMANTIC_TONE_MAP[mode][tone];
}

export function buildToneInlineStyle(tone: UniSemanticTone): string {
  const vars = UNI_TONE_CSS_VARS[tone];
  return `--uni-tone-accent:${vars.accentVar};--uni-tone-bg:${vars.backgroundVar};--uni-tone-fg:${vars.foregroundVar};--uni-tone-border:${vars.borderVar};--uni-badge-bg:${vars.backgroundVar};--uni-badge-fg:${vars.foregroundVar};--uni-badge-border:${vars.borderVar};`;
}
