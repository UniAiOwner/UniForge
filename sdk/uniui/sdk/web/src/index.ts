// Canonical @unidesign/web-sdk TypeScript contract matching UniUI KMP commonMain.

export * from './adapter.ts';
export * from './generated_contracts.ts';
export * from './tokens.ts';
export * from './components/index.ts';

export type UniStylePackId =
  | "pack_bento_grid"
  | "pack_tactile_25d"
  | "pack_liquid_glass"
  | "pack_minimal_editorial"
  | "pack_neo_brutalist"
  | "pack_m3_expressive";

export interface UniSlotSpec {
  id: string;
  spanWeight?: number;
  priority?: number;
}

export function formatPaiseINR(paise: bigint | number): string {
  const value = typeof paise === "bigint" ? paise : BigInt(Math.trunc(paise));
  const neg = value < 0n;
  const abs = neg ? -value : value;
  const rupees = abs / 100n;
  const rem = (abs % 100n).toString().padStart(2, "0");
  return `${neg ? "-" : ""}₹${rupees.toString()}.${rem}`;
}

export const UNI_STYLE_CSS_VARS = [
  "--uni-style-pack",
  "--uni-composition-mode",
  "--uni-elevation-mode",
  "--uni-primary",
  "--uni-on-primary",
  "--uni-surface",
  "--uni-on-surface",
  "--uni-outline",
  "--uni-radius-card",
  "--uni-border-width",
  "--uni-blur-radius",
  "--uni-shadow-offset",
  "--uni-touch-min",
] as const;
