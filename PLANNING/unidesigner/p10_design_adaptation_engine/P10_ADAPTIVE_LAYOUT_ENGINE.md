# P10.2 Adaptive Layout Decision Engine

**Sources:** [layout_decision.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/src/uniforge/ui_designer/architecture/layout_decision.py), [adaptive_layout.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/src/uniforge/ui_designer/architecture/adaptive_layout.py)

- `AdaptiveLayoutDecisionEngine.decide(screen_type, profile)` deterministically produces `AdaptiveLayoutPlan` (`strategy`, `columns`, `max_content_width_dp`, `navigation_mode`, `pane_mode`, `component_variant`, `hinge_aware_split`, `hinge_gap_dp`, `touch_target_dp`, `reduced_motion`, `decision_rationale`).
- Kotlin `AdaptiveLayoutScaffold.kt` computes `WindowWidthBand` (`COMPACT`, `MEDIUM`, `EXPANDED`), `largeFont` (`LocalConfiguration.current.fontScale >= 1.5f`), `maxContentDp` (`600`/`720`/`1040`), `FoldPostureState`, and `supportingPane` at runtime without duplicating screens.
