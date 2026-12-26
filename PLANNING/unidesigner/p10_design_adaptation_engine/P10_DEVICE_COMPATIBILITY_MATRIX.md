# P10 Device Compatibility Matrix

| Profile / Configuration | Verification Method | Result |
| :--- | :--- | :-: |
| Compact Portrait (`RMX3998`, `1080x2400px`) | Physical Device (`RMX3998`) | **PASS** (`Dashboard`, single-column) |
| Medium Landscape (`RMX3998`, rotated `user_rotation=1`) | Physical Device (`RMX3998`) | **PASS** (`NavigationRail` active, `0` crashes) |
| `2.0x` Font Scaling (`font_scale=2.0`) | Physical Device (`RMX3998`) | **PASS** (`Dashboard` readable, `0` crashes) |
| Dark Theme (`cmd uimode night yes`) | Physical Device (`RMX3998`) | **PASS** (`0` crashes) |
| Expanded Tablet (`1200x800dp`) | Unit + Generated Kotlin Inspection | **PASS (unit)** / **`UNVERIFIED` (physical tablet)** |
| Foldable Separating Hinge (`900x720dp`, `28dp` hinge) | Unit + Generated Kotlin Inspection | **PASS (unit)** / **`UNVERIFIED` (physical foldable)** |
