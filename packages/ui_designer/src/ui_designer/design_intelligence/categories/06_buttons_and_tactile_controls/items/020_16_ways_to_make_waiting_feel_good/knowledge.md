# 16 Ways to Make Waiting Feel Good

- **Category**: `Buttons, 4-Signal FSM & Tactile Controls` (`06_buttons_and_tactile_controls`)
- **Creator**: `@uiximran`
- **Shortcode**: `DhcFn48gVcJ` | **Source**: https://www.instagram.com/p/DhcFn48gVcJ/
- **Reference Image**: `020_uiximran_DhcFn48gVcJ.jpg`

![16 Ways to Make Waiting Feel Good](020_uiximran_DhcFn48gVcJ.jpg)

## Original Caption / Context
> 16 Ways to Make Waiting Feel Good ⏳
> 
> Your loader is the most-watched screen in your app. Make it worth watching.
> 
> 16 loading states, all drawn in code:
> → Comet Ring, Liquid Fill, Odometer
> → Check Morph, Button Morph, Card Shuffle
> → Grid Ripple, Newton's Cradle and 8 more
> 
> Sound on 🔊 each one lights up on the beat.
> Save this for your next loading state 🔖
> Which number would you ship? 👇
> 
> #uidesign #microinteractions #motiondesign #loadinganimation #uianimation #uidesign #microinteractions #motiondesign #loadinganimation #uianimation #loader #spinner #skeletonloader #progressbar #loadingscreen #uxdesign #uiux #productdesign #interactiondesign #motiongraphics #appdesign #webdesign #interfacedesign #userinterface #uiinspiration #designinspiration #dailyui #darkui #creativecoding #javascript #htmlcanvas #frontend #webdeveloper #designsystem #uidesigner

## Linked Evidence & Engineering Rules
- {'caption_id': '129', 'creator': '@uiximran', 'source': '16 Loading States (Button Morph, Check Morph)', 'insight': 'In-button S1->S2 morph transitions keep user focus anchored on the trigger.'}
- {'caption_id': '093', 'creator': '@uiximran', 'source': '30 Micro-Interactions (Hold to Confirm)', 'insight': 'Hold-to-confirm and tactile completion ticks for S3 guarded actions.'}

### Category Rules Applied
- **BTN-01**: Every actionable trigger MUST implement the 4-Signal Button FSM: S0 (Press/Ripple/Scale-down <16ms immediate acknowledgment), S1 (Loading spinner or progress fill inside button >100ms with strict re-entry tap lock to prevent double billing), S2 (Success checkmark, 'Copied!', or Fly-to-cart confirmation), and S3 (Error 150ms horizontal shake, Hold-to-confirm, Cooldown timer, or 4s Undo toast for destructive/financial actions).
- **BTN-02**: High-priority tactile primary triggers (e.g., 'Confirm & Print', 'Charge / Pay') MAY use CRED NeoPOP bevel physics: crisp 2px solid border, 3dp hard bottom/right bevel offset (zero soft blur), and physical 3dp press-down translation (translationY += 3dp on S0) so the button visibly depresses into its shadow bed.
- **BTN-03**: Quantity and currency steppers (- / +) MUST render each button at minimum 48x48dp separated by an explicit >= 8dp non-interactive dead-zone gap (housing the tabular-figure count) so fast showroom thumb taps never accidentally decrement instead of increment.
- **BTN-04**: All toggles, switches, checkboxes, radio buttons, sliders, and focus rings MUST maintain >= 3.0:1 non-text contrast on their 1.0dp-1.5dp boundary stroke against adjacent surfaces. Pure shadow-only neumorphic controls without crisp borders are banned.
- **BTN-05**: Buttons MUST be >= 48dp tall with horizontal padding >= 2x vertical padding (e.g., 16dp vertical / 32dp horizontal), label text contrast >= 4.5:1 (APCA |Lc| >= 60-75), and explicit action-verb copy ('Save & Continue', 'Confirm & Print', 'Settle Due') instead of vague 'OK' or 'Submit'.

### Bans / Anti-Patterns
- Shadow-only neumorphic buttons, toggles, or sliders lacking >= 3.0:1 WCAG SC 1.4.11 boundary contrast.
- Buttons without S1 tap-lock during async POS/payment calls (causes duplicate charges/invoices).
- Adjacent - / + stepper buttons touching without an >= 8dp dead-zone gap or smaller than 48dp.
- Vague button labels such as 'OK', 'Yes', 'Submit', or 'Click Here'.
