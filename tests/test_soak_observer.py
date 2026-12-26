"""Unit tests for UniForge Phase 9 Soak Observer."""

from __future__ import annotations

from pathlib import Path

from uniforge.soak_observer import run_daily_soak_check


def test_run_daily_soak_check_records_observation(tmp_path: Path) -> None:
    soak_root = tmp_path / "soak"
    keys_dir = tmp_path / "keys"

    entry = run_daily_soak_check(soak_root, day_index=0, keys_dir=keys_dir)
    assert entry["day_index"] == 0
    assert entry["doctor_healthy"] is True
    assert entry["dag_passed"] is True
    assert entry["backup_integrity_ok"] is True
    assert entry["checkpoint_next_step"] == "day_1_observation"
    assert (soak_root / "soak_observations.jsonl").is_file()
