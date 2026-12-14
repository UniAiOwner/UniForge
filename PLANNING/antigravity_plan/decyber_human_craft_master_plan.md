# De-Cyber & Human-Craft UI Master Plan (UniForge + UniRetail)

**Status:** Proposed Plan — Awaiting Founder Approval (Zero Code Edits Yet)  
**Scope:**
- **Track A (Teach UniForge):** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge` (`design_intelligence`)
- **Track B (Polish UniRetail):** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniRetail` (UI polish only; zero business logic changes; `domain/receipt/` untouched)

---

## 1. Root Problem (Verified in UniRetail Code)
UniRetail currently exhibits classic "AI-generated cybergenic" visual tells:
- **Rainbow Accent Overload:** `CyberPurple` / `VibrantPurple` (`241` hits), `CashierEmeraldNeon` `#00E599` (`61` hits), `CyberCyan` (`31` hits), and `51` gradient brushes (`QuickActionsGrid` shows 6 competing gradient hues on 1 screen).
- **Heavy Specular / Shadow Overuse:** `NeuGlass.kt` dual shadows + white bevel rims + `34` `shadowElevation` blocks create "concept-shot" clutter instead of calm Square/Apple/Stripe counter clarity.
- **AI-Flavored Copy:** `"Hardware Command Center"`, `"Radar"` (`14` hits), `"Neural"`, `"Cortex"`, and emoji section headers (`🚀 GROWTH & CAMPAIGNS`).

---

## 2. Track A — Teach UniForge (Reusable Intelligence)
1. **Add `DQR-ANTI-CYBER-RESTRAINT` to `src/uniforge/ui_designer/design_intelligence/knowledge_corpus.py`:**
   - **Color Restraint:** Max `1` primary brand accent + `1` secondary accent per screen; `>= 85%` neutral surfaces; semantic green/amber/red reserved strictly for real status (Paid, Low Stock, Due).
   - **Ban Luminous Cyber-Neon & Multi-Rainbow Grids:** Flag `#00E599`-style neon mint and `> 2` gradient hues in a single Bento grid.
   - **Human Retail Copy Rule:** Prefer plain retail vocabulary (`Hardware & Printers`, `Stock Insights`, `Sales Summary`) over AI jargon (`Command Center`, `Radar`, `Neural`).
2. **Add `DesignPattern` (`pat_human_craft_restraint`) + Unit Tests (`tests/ui_designer/test_design_intelligence.py`):**
   - Verify rule presence, Ruff clean, and `pytest tests/ui_designer/ -q` passing.
3. **Persist in UniMemory (`unicortex-brain`):** Store the anti-cyber restraint invariant for all future apps.

---

## 3. Track B — Apply Human-Craft Polish to UniRetail (4 Waves)

### Wave 1 — Palette Restraint (`Color.kt`)
- Soften `CashierEmeraldNeon` (`#00E599`) in dark-mode badges/text to refined emerald (`#10B981`) so dark mode looks like Linear/Stripe instead of neon gaming UI.
- Keep all existing token names backward-compatible (no breaking renames).

### Wave 2 — Dashboard & More Hub De-Rainbow (`QuickActionsGrid.kt`, `MoreHubScreen.kt`, `MoreBentoTile.kt`, `TodaySalesHeroCard.kt`)
- Replace the 6-hue rainbow gradient icon circus on `QuickActionsGrid` and `MoreHubScreen` with a calm **Apple/Square POS hierarchy**:
  - **Primary CTA (`New Sale`):** Authoritative Emerald/Blue anchor.
  - **Secondary Operational Tiles (`Quick Scan`, `Khata`, `Cash Drawer`, `Add Stock`, `CRM`, `Repair`, `Trade-In`):** Clean neutral/subtle slate-tinted icon containers with restrained Royal Blue (`ElectricBluePrimary`) or Slate icons — using Rose/Amber/Emerald **only** where financial meaning exists (e.g., Khata Due = subtle Rose, Cash/Sale = Emerald).
- Tone down heavy `shadowElevation` (`3–6.dp` → `0–1.dp` + crisp `1.dp` hairline border).

### Wave 3 — `Add Stock` & `Billing` De-Purple (`MasterCatalogSelectorCard.kt`, `CustomItemDialog.kt`, `BillCartItemList.kt`, `DualImeiScannerCard.kt`)
- Shift the `74` `CyberPurple` focus borders, labels, and scanner icons in `addstock/` to unified `BrandBlue` (`ElectricBluePrimary`) & `CashierEmerald` (valid IMEI Luhn check), so `Add Stock` feels like the same unified app as `New Sale` and `Dashboard`.

### Wave 4 — Human Retail Copy (`HardwareHubTopBar.kt`, `MoreHubScreen.kt`, `CortexLearningRadarModal.kt`, etc.)
- `"Hardware Command Center"` → `"Hardware & Printers"`
- Emoji section prefixes (`🚀 GROWTH & CAMPAIGNS`) → clean crisp `"GROWTH & CAMPAIGNS"`
- `"Radar"` / `"Neural"` labels → `"Insights"` / `"Assistant"` (without changing ViewModel/domain symbol names).

---

## 4. Verification Strategy
- **UniForge Gate:** `pytest tests/ui_designer/ -q` + `ruff check`
- **UniRetail Gate:** `./gradlew :app:testDebugUnitTest :app:assembleDebug` + `adb install -r` on `RMX3998` + visual check of Dashboard, Add Stock, More Hub, and Hardware screen.
