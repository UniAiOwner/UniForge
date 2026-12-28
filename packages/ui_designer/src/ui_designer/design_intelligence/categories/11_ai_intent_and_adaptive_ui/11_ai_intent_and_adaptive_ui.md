# 11 — AI Intent Surfaces, UniOrb & Adaptive Experience Compiler

> **Source**: `UniUI 2.0` (`UNIUI_2_APPROVED_DESIGN.jpg`, `VISUAL_LAB.md`, `PROTOCOL_INTEROPERABILITY_REVIEW.md`) + `InstaVault 248` (`@ui.iliasmiah000`, `@ignat.designer`, `@ux_surgery`, `@2f.glass`).

---

## 1. `UniOrb` & `UniCortexIntentDock`

- **`UniOrb` 3D Iridescent Sphere**: Multi-stop sphere (`#7C3AED -> #EC4899 -> #F59E0B`), strictly isolated to the `UniCortex` intent surface. Core business KPIs, tables, and POS buttons **never** adopt violet/glow gradients.
- **Desktop (`1200dp+`)**: Persistent right-side `UniCortex` assistant panel with:
  - Segmented mode tabs: **`Ask | Analyse | Plan`**
  - `UniOrb` centerpiece + `"How can I help you today?"`
  - **4 Hinglish Quick-Prompt Chips** (Latin script only):
    - `"Aaj ki sales ka summary dikhao"`
    - `"Low stock items batao"`
    - `"Kaunse models zyada bik rahe hain?"`
    - `"Distributor dues ki status dikhao"`
  - Input dock: `"Ask anything..."` + voice mic + terracotta send CTA (`#D9531E`)
  - Footer status: `Experience Level: L0 · L1 · [L2 Adaptive] · L3`
- **Mobile (`360–599dp`)**: Collapses into a floating **`UniCortex — Ask anything...`** capsule above the bottom navigation bar, respecting `imePadding()` and `navigationBarsPadding()`.

---

## 2. Experience Compiler State Matrix (`L0 -> L3`)

| Level | Mode | Behavior | Safeguard & Reversibility |
| :--- | :--- | :--- | :--- |
| **L0** | `Stable` | Fixed deterministic dashboard & POS routes | 100% functional offline and without AI |
| **L1** | `Assisted` | Highlights low-stock/dues & suggests filters | Dismissible; zero layout takeover |
| **L2** | `Adaptive` | Bounded, reversible density & priority grouping | User preview + 1-tap `Undo` / `Reset` |
| **L3** | `Intelligent` | Typed `A2UI` catalog composition with provenance | Data-not-code only; no arbitrary executable UI |

---

## 3. `A2UI` Reversible Intent Action Cards & Calm Triage

- **5 Card States**: `draft` -> `awaiting_approval` -> `running` -> `success` / `failure`.
- **Human Approval Gate** (`[136]`, `[153]`): Show before/after impact (e.g., `"16 of 19 requests clear automatically"`) and require explicit tap before committing any stock, Khata, or GST mutation.
- **Calm Exception Triage** (`[150]`, `[242]`): Separate `Needs Action` from `AI Handled` so owners see only high-signal exceptions.

---

## 4. Verified Reference Images

- [UNIUI_2_APPROVED_DESIGN.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge%203.0/PLANNING/unidesigner/UNIUI_2_APPROVED_DESIGN.jpg) — UniUI 2.0 Desktop & Mobile North Star
- [013_ui.iliasmiah000_DhM_8_6hkIn.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/013_ui.iliasmiah000_DhM_8_6hkIn.jpg) — Policy Impact Replay
- [043_ux_surgery_DhajmeyPt38.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/043_ux_surgery_DhajmeyPt38.jpg) — Talk-to-Dashboard Intent
- [007_ignat.designer_DhVVkxCiERk.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing/007_ignat.designer_DhVVkxCiERk.jpg) — Signal Triage (`1,284 -> 3`)
- [099_ui.iliasmiah000_Dff4xY7hbYx.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing/099_ui.iliasmiah000_Dff4xY7hbYx.jpg) — Needs Action vs AI Handled
- [096_ui.iliasmiah000_Df1WDAnhbtx.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing/096_ui.iliasmiah000_Df1WDAnhbtx.jpg) — Human Approval Card


## Local Reference Images (`images/`)
- [UNIUI_2_APPROVED_DESIGN.jpg](images/UNIUI_2_APPROVED_DESIGN.jpg)
- [013_ui.iliasmiah000_DhM_8_6hkIn.jpg](images/013_ui.iliasmiah000_DhM_8_6hkIn.jpg)
- [043_ux_surgery_DhajmeyPt38.jpg](images/043_ux_surgery_DhajmeyPt38.jpg)
- [032_ui.iliasmiah000_DhdPC4Tj0T-.jpg](images/032_ui.iliasmiah000_DhdPC4Tj0T-.jpg)
- [053_uiuxcenter_DhYEj8kIDQx.jpg](images/053_uiuxcenter_DhYEj8kIDQx.jpg)
- [007_ignat.designer_DhVVkxCiERk.jpg](images/007_ignat.designer_DhVVkxCiERk.jpg)
- [053_2f.glass_Dg8IpYhJKJc.jpg](images/053_2f.glass_Dg8IpYhJKJc.jpg)
- [088_ui.iliasmiah000_Df8Nh5iBFPO.jpg](images/088_ui.iliasmiah000_Df8Nh5iBFPO.jpg)
- [096_ui.iliasmiah000_Df1WDAnhbtx.jpg](images/096_ui.iliasmiah000_Df1WDAnhbtx.jpg)
- [099_ui.iliasmiah000_Dff4xY7hbYx.jpg](images/099_ui.iliasmiah000_Dff4xY7hbYx.jpg)
