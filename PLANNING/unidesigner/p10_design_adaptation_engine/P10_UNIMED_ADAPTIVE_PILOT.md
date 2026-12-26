# P10.7 UniMed Adaptive Application Pilot

- Compiled from the single P9 9-screen `ApplicationContract` (`build_unimed_application_contract()`) — zero device-specific screen duplication.
- All 9 screens (`Dashboard`, `Medicine Search`, `Inventory`, `Purchase`, `Sales`, `Customers`, `Suppliers`, `Reports`, `Settings`) inherit `AdaptiveLayoutScaffold` (`supportingPane` on `EXPANDED`), `NavigationRail` on `>=600dp`, `ThemeModePreference` + `dynamicColor` fallback, `heading()` semantics, and `CameraScannerPane` / `Gs1DataMatrixParser` / `FLAG_SECURE`.
