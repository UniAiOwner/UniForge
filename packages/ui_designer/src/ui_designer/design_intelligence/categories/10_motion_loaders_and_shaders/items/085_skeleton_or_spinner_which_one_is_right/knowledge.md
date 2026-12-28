# Skeleton or Spinner? Which one is right?

- **Category**: `Motion Physics, 16 Smart Loaders & 3-Tier AGSL Shaders` (`10_motion_loaders_and_shaders`)
- **Creator**: `@yogesh_creatives`
- **Shortcode**: `Df-HD54z0eW` | **Source**: https://www.instagram.com/p/Df-HD54z0eW/
- **Reference Image**: `085_yogesh_creatives_Df-HD54z0eW.jpg`

![Skeleton or Spinner? Which one is right?](085_yogesh_creatives_Df-HD54z0eW.jpg)

## Original Caption / Context
> Skeleton or Spinner? Which one is right? 🤔
> 
> A skeleton screen shows the shape of the content first, so the wait feels shorter for the user. ⚡
> 
> But when you open an app like Swiggy, the app doesn’t know yet whether you’re logged in or not.
> ➡️ Logged in → Home screen
> ➡️ Not logged in → Login screen
> 
> If you use a skeleton here, it shows the home screen shape first, and then the login screen suddenly jumps in. That’s a fake promise to the user. ❌
> A spinner promises nothing. It just asks the user to wait, honestly. ✅
> 
> Simple rule:
> 🟣 Know the layout → Skeleton
> 🟠 Don’t know the layout → Spinner
> 
> A small design decision, but a big UX difference. 💡
> 
> 📌 Save this for your next app design.
> 📤 Share it with a UI/UX designer friend.
> 👉 Follow @yogesh_creatives for more design explained simply.
> 
> #uiux #uxdesign #uidesign #skeletonscreen #loadingstate

## Linked Evidence & Engineering Rules
- {'id': '164', 'creator': '@yogesh_creatives', 'shortcode': 'Df-HD54z0eW', 'type': 'video', 'contribution': 'Skeleton vs Spinner rule: never show Skeleton when auth/route outcome is unknown (fake promise).'}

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
