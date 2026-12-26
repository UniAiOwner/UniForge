# P3 Security & Provenance Review

- **Untrusted Input Isolation:** HTML, SVG, URLs, and image metadata are treated strictly as untrusted data (`<= 512 KiB` docs, `<= 10 MiB` images).
- **Prompt-Injection Controls:** `_INJECTION_PATTERNS`, `<script>/<style>`, and hidden CSS blocks are stripped/quarantined to `T1_QUARANTINED` (`test_e02_research_quarantines_prompt_injection_and_rejects_unsafe_urls`).
- **URL & SVG Safety:** Only HTTPS + curated host allowlist permitted; SVG scripts & external `href`s rejected (`test_e04_visual_reference_png_svg_safety_and_non_pil_fallback`).
