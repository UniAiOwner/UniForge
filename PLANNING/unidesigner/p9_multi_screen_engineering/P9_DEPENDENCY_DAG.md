# P9 Dependency DAG

`ApplicationContract` (`core/application_contract.py`)
  -> `ScreenGraphEngine` (`architecture/screen_graph.py`)
  -> `TokenEngine` (`design_system/token_engine.py`)
  -> `AndroidComposeCompiler.compile_application` (`android/compiler.py`)
     -> `ThemeGenerator` + `ComponentCompiler` + `AdaptiveLayoutCompiler`
     -> `ScreenStateCompiler` + `ScreenGenerator` + `CameraGenerator` (UniMed-only)
     -> `NavigationCompiler` + `OsShellGenerator`
     -> `SafeSourceWriter` -> `AndroidEngine` + `LayerAuditEngine`

Zero circular imports; existing P1–P8 `compile()` path preserved unchanged.
