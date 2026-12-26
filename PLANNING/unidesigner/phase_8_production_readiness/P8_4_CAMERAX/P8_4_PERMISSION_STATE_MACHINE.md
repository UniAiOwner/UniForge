# P8.4.0 Permission State Machine

- **States:** `NOT_REQUESTED`, `RATIONALE_REQUIRED`, `REQUESTING`, `GRANTED`, `DENIED_CAN_ASK_AGAIN`, `DENIED_PERMANENTLY`, `REVOKED`, `UNAVAILABLE`.
- **Transitions:**
  - `NOT_REQUESTED` -> `RATIONALE_REQUIRED` (on user tap `"Scan GS1 Barcode"` before first request)
  - `RATIONALE_REQUIRED` -> `REQUESTING` (user taps `"Continue to Camera"`) or `NOT_REQUESTED` (cancel)
  - `REQUESTING` -> `GRANTED` | `DENIED_CAN_ASK_AGAIN` | `DENIED_PERMANENTLY`
  - `GRANTED` -> `REVOKED` (detected on `ON_RESUME` re-check when OS permission was revoked in background)
  - Any -> `UNAVAILABLE` (when device lacks camera hardware or `ProcessCameraProvider` unavailable)
- **Fail-Closed Guarantee:** CameraX binds **only** when state == `GRANTED`.
