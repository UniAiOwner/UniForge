# UniUiDesigner P12 — Consolidated Inherited & Residual Risk Register

| Risk ID | Severity | Disposition | Description | Closure Condition | Blocking P12? |
| :--- | :---: | :---: | :--- | :--- | :---: |
| `RISK-P11-FLAG-SECURE` | MEDIUM | `CARRIED_FORWARD` | Live `FLAG_SECURE` pixel screenshots on `RMX3998` cannot be captured without bypassing OS protection | Staging build or on-device instrumentation screenshot | No |
| `RISK-P10-P11-TALKBACK` | MEDIUM | `CARRIED_FORWARD` | Spoken TalkBack traversal, live IME keyboard occlusion, and Macrobenchmark remain unverified | Physical TalkBack + Macrobenchmark run | No |
| `RISK-P10-FOLDABLE` | LOW | `CARRIED_FORWARD` | Physical tablet and foldable hinge transitions not yet tested on physical hardware | Physical tablet/foldable device run | No |
| `RISK-P12-APP-CONTRACT-L11` | MEDIUM | `RESOLVED` | `ApplicationContract.to_udc_bundle()` omitted `L11` in `excluded_layers` for non-camera apps | Fixed in `application_contract.py` + verified by UniField pilot | Resolved |
