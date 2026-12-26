# P5 Visual Regression Specification

**Modules:** `visual_qa/baseline.py` (`VisualBaselineManager`) & `visual_qa/comparison.py` (`VisualComparisonEngine`)  
Separates capture from approval (`approve_baseline` writes `.approved.json` with SHA-256); computes Pillow pixel-diff (`warn_threshold=0.005`, `fail_threshold=0.02`) with optional `ignored_regions`; classifies `BASELINE_MISSING`, `VISUAL_PASS`, `VISUAL_WARN`, `VISUAL_FAIL`, `VISUAL_UNVERIFIED`.
