# E04 Visual Reference Intelligence Engine

- **Module:** `src/uniforge/ui_designer/intelligence/visual_reference.py` (`VisualReferenceEngine`)
- **Supported Formats:** `.png`, `.jpg`/`.jpeg`, `.svg` (`<= 10 MiB`, `<= 4096x4096` pixels).
- **Safety:** Rejects SVG `<script>`, `on*=`, `javascript:`, and external `href` references; sets `PIL.Image.MAX_IMAGE_PIXELS`.
- **Deterministic Fallback:** Uses Pillow (`13.0.0`) color histogram + geometric region zones, or PNG header fallback when PIL is absent; explicitly records `No OCR or VLM semantic understanding executed` in `limitations`.
