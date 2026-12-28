# Same card on five backdrops: the CSS blur turns to grey mush

- **Category**: `Motion Physics, 16 Smart Loaders & 3-Tier AGSL Shaders` (`10_motion_loaders_and_shaders`)
- **Creator**: `@alexander.tiler`
- **Shortcode**: `DgONpXoN_mR` | **Source**: https://www.instagram.com/p/DgONpXoN_mR/
- **Reference Image**: `105_alexander.tiler_DgONpXoN_mR.jpg`

![Same card on five backdrops: the CSS blur turns to grey mush](105_alexander.tiler_DgONpXoN_mR.jpg)

## Original Caption / Context
> Same card on five backdrops: the CSS blur turns to grey mush, the liquid glass bends every single one.
> 
> Agentic Liquid Glass is a skill for Claude Code, so your AI agent builds real glass into your site: 2D glass for cards, buttons and bars with 7 presets, plus real 3D glass ray traced in the browser.
> 
> Right now it's just $19 (61% off).
> 
> Comment GLASS and I'll send you the link.
> 
> #liquidglass #css #webdesign

## Linked Evidence & Engineering Rules
- {'id': '044', 'creator': '@alexander.tiler', 'shortcode': 'DgONpXoN_mR', 'type': 'video', 'contribution': 'Proof that flat CSS blur turns to grey mush on varied backdrops while refractive Liquid Glass preserves edge clarity.'}

### Category Rules Applied
- **MOT-01**: Never use a generic spinner when state semantics or layout geometry are known. Select from 16 code-drawn loaders grouped into 3 functional classes: Determinate (Liquid Fill, Odometer), Transitional (Check Morph, Button Morph), and Indeterminate (Comet Ring, Elastic Dots, Skeleton Sweep, Halftone Blob, Tilted Orbit, Pulse Bars, Hourglass Flip, Infinity Trace, Card Shuffle, Grid Ripple, Thinking Text, Newton's Cradle). Never show Skeleton Sweep when auth/route destination is unknown (fake layout promise).
- **MOT-02**: All UI transitions MUST use physics-based critically or near-critically damped springs rather than linear/arbitrary Bezier curves, split into two channels: Spatial springs (position, bounds, morphing — stiffness 380-500, dampingRatio 0.80-0.85, gesture-interruptible) and Effects springs (opacity, color, tint, elevation — stiffness 800-1200, dampingRatio 1.0 critically damped with zero overshoot).
- **MOT-03**: Every actionable button implements a 4-signal state machine: S0 Press/Ripple (<16ms tactile response), S1 Loading Inside (Progress fill / Button Morph >100ms, locks duplicate taps), S2 Success (Check Morph / Copied! / Fly-to-cart), and S3 Error/Caution (150ms horizontal shake / Hold-to-confirm / 4s Undo cooldown).
- **MOT-04**: Mobile/tablet Tile-Based Deferred Rendering (TBDR) GPUs at 120Hz allow only 8.33ms total frame time (CPU + GPU). Offscreen blur passes, multi-pass shadow stacks, and per-frame Paint/Path/Brush allocations inside Compose Canvas cause frame drops and thermal throttling.
- **MOT-05**: Render optical glass strictly by Android API tier: Tier 1 (API 33+): single-pass AGSL RuntimeShader with SDF Snell refraction + Fresnel rim, capped at max 2 glass surfaces per viewport; Tier 2 (API 31-32): RenderEffect.createBlurEffect(24dp) + ColorMatrix saturation boost (1.15x-1.25x) + 1dp Fresnel border, max 1 glass surface; Tier 3 (API <=30): zero live blur, opaque tonal matte (92-96% alpha) + 1dp hairline border (>=3.0:1 WCAG SC 1.4.11).

### Bans / Anti-Patterns
- Ban >2 live glass/AGSL surfaces per viewport on API 33+ or >1 on API 31-32.
- Ban live RenderEffect or AGSL blur on scrolling list/grid cards (floating chrome only).
- Ban Skeleton Sweep loaders when navigation target (e.g. Login vs Home) is not yet known.
- Ban un-boosted grey-mush CSS/backdrop blur without saturation compensation or Fresnel edge.
