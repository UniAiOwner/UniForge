# P10.3 Responsive Component Engine

- Reuses all 7 P9 shared components (`PrimaryButton`, `TextInput`, `SummaryCard`, `NavDestinationBar`, `SearchField`, `EntityListItem`, `StateFeedbackViews`) emitted once in `components/`.
- Components adapt inside `AdaptiveLayoutScaffold` `widthIn(max = maxContentDp.dp)`, preserve `>=48dp` touch targets (`52dp` under `touch_exploration_enabled`), and render inside both primary and `supportingPane` containers.
