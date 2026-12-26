# P8.4 REC — Residual Risk Register

| ID | Severity | Description | Status | Closure Requirement |
| :--- | :-: | :--- | :--- | :--- |
| `REC-R01` | `P0` | Physical printed pharmaceutical GS1 DataMatrix label scan not executed on `RMX3998` | **OPEN (`UNVERIFIED`)** | Scan genuine printed medicine DataMatrix label and compare decoded GTIN/batch/expiry/serial against printed values |
| `REC-R02` | `P1` | Interactive 2-denial `DENIED_PERMANENTLY` -> `"Open App Settings"` -> grant roundtrip not completed via ADB coordinates | **OPEN (`UNVERIFIED` on-device)** | Tap 2nd `"Don't allow"` manually -> tap `"Open App Settings"` -> grant Camera -> return to `UniMed` |
| `REC-R03` | `P2` | Live TalkBack spoken traversal & Macrobenchmark (`L13`/`L14`) | **OPEN (P8.3 retained)** | Execute physical TalkBack + benchmark suite |
| `REC-R04` | `P2` | Medicine master / inventory lookup integration | **OUT OF SCOPE** | Separate business-layer milestone (deferred beyond P8.4) |
