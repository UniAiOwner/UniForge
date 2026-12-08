# UniVerify: Sovereign Verification & Proof Gate

UniVerify is the fail-closed mathematical gatekeeper of the UniCortex Cognitive Architecture.

## 4 Verification Levels
1. **Level 1 (Constitutional Invariant Guard)**:
   - Scans for forbidden `@Suppress` annotations (Constitutional Law-000: Zero Shortcuts).
   - Blocks floating-point `Double`/`Float` currency in payment/ledger/pricing logic (Law ACC-001 Integer Paise).
   - Scans for hardcoded secrets, API keys, tokens, and private keys.
   - Blocks unsafe dynamic code execution (`eval`, `exec`, unwhitelisted `shell=True`, destructive calls).
2. **Level 2 (Formal Z3 SMT Prover)**:
   - Formally proves integer paise financial balance without rounding drift.
   - Formally proves double-entry Khata balance: `Sum(Debit) == Sum(Credit)`.
   - Formally proves dynamic row anti-starvation invariants for Material 3 Adaptive layouts.
3. **Level 3 (Deterministic Physical Artifact Scorer)**:
   - Grounded in `arXiv:2611.21407`.
   - Scores outputs and patches from 0.0 to 1.0 based on syntax balance, invariant assertions, test evidence, and literature grounding.
   - Gate Threshold: Strict `>= 0.75` required to pass.
4. **Level 4 (Test Harness Runner)**:
   - Headless test execution and empirical diagnostic reporting.

## CLI Commands
```bash
# Run all 4 verification levels on a file or diff
univerify gate <file_or_patch>

# Prove integer paise calculation with Z3 SMT
univerify prove-paise 1500 --multiplier 10 --addition 500

# Prove double-entry debit/credit equality
univerify prove-ledger "15000,5000" "20000"

# Score physical artifact against 2026 SOTA benchmarks
univerify score <file_path>

# Run comprehensive system verification
univerify doctor
```
