"""Phase R5 Tests: Bounded Self-Learning Strictly Post-QA."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ui_designer.design_intelligence.decision_engine import (
    DesignDecisionEngine,
    MMRCandidate,
    cosine_similarity_6d,
    mmr_rerank_candidates,
    score_vector_to_tuple,
)
from ui_designer.design_intelligence.style_gate import (
    ProjectStyleContract,
    StylePackId,
    load_style_lock,
    save_style_lock,
)
from ui_designer.intelligence.design_learning import (
    _LOCKED_STYLE_KEYS,
    _SAFE_AUTONOMOUS_KEYS,
    DesignLearningEngine,
    compute_proof_hash,
    guard_autonomous_tuning,
)
from ui_designer.intelligence.pattern_sanitizer import (
    LayoutAestheticScore,
    PatternSanitizer,
    compute_6d_aesthetic_score,
)


def _make_verified_proof(
    *,
    verdict: str = "PASS",
    gates: dict[str, str] | None = None,
    style_lock_hash: str | None = None,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "status": verdict,
        "verdict": verdict,
        "style_pack_id": "pack_bento_grid",
        "gates": gates
        if gates is not None
        else {
            "gate1": "PASS",
            "gate2": "PASS" if verdict == "PASS" else "BLOCKED",
            "gate3": "PASS",
            "gate4": "PASS",
        },
        "verified_at": "2026-12-27T14:00:00+00:00",
    }
    if style_lock_hash is not None:
        payload["style_lock_hash"] = style_lock_hash
    payload["proof_hash"] = compute_proof_hash(payload)
    return payload


def test_r5_stale_unverified_and_hash_mismatched_proofs_cannot_update_posterior(
    tmp_path: Path,
) -> None:
    engine = DesignLearningEngine()
    key_args = {
        "pattern_id": "bento_kpi_card",
        "target": "android",
        "viewport_class": "mobile_compact",
    }

    # 1. STALE proof must be rejected
    stale_path = tmp_path / ".unigov" / "ui_qa_proof.json"
    stale_path.parent.mkdir(parents=True, exist_ok=True)
    stale_proof = _make_verified_proof(verdict="PASS")
    stale_proof["status"] = "STALE"
    stale_path.write_text(json.dumps(stale_proof), encoding="utf-8")

    res_stale = engine.record_qa_outcome(proof_path=stale_path, **key_args)
    assert res_stale.accepted is False
    assert "STALE" in res_stale.reason
    assert engine.get_posterior(**key_args).alpha == 1.0
    assert engine.get_posterior(**key_args).beta == 1.0

    # 2. Missing Gate 4 must be rejected
    incomplete_proof = _make_verified_proof(
        verdict="PASS",
        gates={"gate1": "PASS", "gate2": "PASS", "gate3": "PASS"},
    )
    res_incomplete = engine.record_qa_outcome(proof_data=incomplete_proof, **key_args)
    assert res_incomplete.accepted is False
    assert engine.get_posterior(**key_args).updates == 0

    # 3. Tampered proof_hash must be rejected
    tampered = _make_verified_proof(verdict="PASS")
    tampered["proof_hash"] = "0" * 64
    res_tampered = engine.record_qa_outcome(proof_data=tampered, **key_args)
    assert res_tampered.accepted is False
    assert "mismatch" in res_tampered.reason.lower()

    # 4. expected_proof_hash mismatch must be rejected
    valid_proof = _make_verified_proof(verdict="PASS")
    res_exp_mismatch = engine.record_qa_outcome(
        proof_data=valid_proof,
        expected_proof_hash="f" * 64,
        **key_args,
    )
    assert res_exp_mismatch.accepted is False

    # 5. expected_style_lock_hash mismatch must be rejected
    locked_proof = _make_verified_proof(verdict="PASS", style_lock_hash="abc123")
    res_lock_mismatch = engine.record_qa_outcome(
        proof_data=locked_proof,
        expected_style_lock_hash="def456",
        **key_args,
    )
    assert res_lock_mismatch.accepted is False
    assert engine.get_posterior(**key_args).alpha == 1.0
    assert engine.get_posterior(**key_args).beta == 1.0


def test_r5_verified_pass_and_blocked_update_bayesian_posterior_and_6d_vector(
    tmp_path: Path,
) -> None:
    engine = DesignLearningEngine()
    pack = PatternSanitizer.sanitize_and_score(
        "expressive_modern",
        "Expressive Bento",
        "Shop: Gupta Telecom | Price: ₹1,999 | Phone: +91 9876543210",
        extra_forbidden_literals=["Gupta Telecom"],
        score_vector=compute_6d_aesthetic_score(touch_target_dp=52.0, contrast_ratio_val=7.0),
    )
    post = engine.ingest_sanitized_pattern(
        pack,
        target="android",
        viewport_class="mobile_compact",
    )
    assert post.score_vector == pack.score_vector
    assert post.alpha == 1.0
    assert post.beta == 1.0

    proof_path = tmp_path / ".unigov" / "ui_qa_proof.json"
    proof_path.parent.mkdir(parents=True, exist_ok=True)
    pass_proof = _make_verified_proof(verdict="PASS")
    proof_path.write_text(json.dumps(pass_proof), encoding="utf-8")

    r1 = engine.record_qa_outcome(
        pattern_id="expressive_modern",
        target="android",
        viewport_class="mobile_compact",
        proof_path=proof_path,
        expected_proof_hash=str(pass_proof["proof_hash"]),
    )
    assert r1.accepted is True
    assert r1.posterior is not None
    assert r1.posterior.alpha == 2.0
    assert r1.posterior.beta == 1.0
    assert r1.posterior.posterior_mean == pytest.approx(2.0 / 3.0)

    blocked_proof = _make_verified_proof(
        verdict="BLOCKED",
        gates={"gate1": "PASS", "gate2": "BLOCKED", "gate3": "PASS", "gate4": "PASS"},
    )
    r2 = engine.record_qa_outcome(
        pattern_id="expressive_modern",
        target="android",
        viewport_class="mobile_compact",
        proof_data=blocked_proof,
    )
    assert r2.accepted is True
    assert r2.posterior is not None
    assert r2.posterior.alpha == 2.0
    assert r2.posterior.beta == 2.0
    assert r2.posterior.posterior_mean == pytest.approx(0.5)

    # Separate (target, viewport_class) key remains untouched at Beta(1, 1)
    other = engine.get_posterior("expressive_modern", "web", "desktop_web")
    assert (other.alpha, other.beta) == (1.0, 1.0)


def test_r5_mmr_reranker_prevents_mode_collapse_onto_identical_6d_vectors() -> None:
    vec_cluster = LayoutAestheticScore(
        s_fitts=0.9,
        s_hier=0.9,
        s_grid=0.9,
        s_a11y=0.9,
        s_load=0.1,
        s_motion=0.1,
        composite_score=0.6333,
    )
    vec_diverse = LayoutAestheticScore(
        s_fitts=0.1,
        s_hier=0.1,
        s_grid=0.2,
        s_a11y=0.2,
        s_load=0.95,
        s_motion=0.95,
        composite_score=0.4167,
    )
    assert cosine_similarity_6d(score_vector_to_tuple(vec_cluster), score_vector_to_tuple(vec_diverse)) < 0.35

    candidates = [
        MMRCandidate(candidate_id="dup_1", posterior_mean=0.95, score_vector=vec_cluster),
        MMRCandidate(candidate_id="dup_2", posterior_mean=0.94, score_vector=vec_cluster),
        MMRCandidate(candidate_id="dup_3", posterior_mean=0.93, score_vector=vec_cluster),
        MMRCandidate(candidate_id="diverse_1", posterior_mean=0.88, score_vector=vec_diverse),
    ]
    ranked = mmr_rerank_candidates(candidates, lambda_param=0.6, top_k=2)
    assert [c.candidate_id for c in ranked] == ["dup_1", "diverse_1"]

    # Also verify DesignDecisionEngine.recommend_directions_post_qa integrates posteriors
    learner = DesignLearningEngine()
    pass_proof = _make_verified_proof(verdict="PASS")
    for _ in range(10):
        learner.record_qa_outcome(
            pattern_id="EDITORIAL",
            target="android",
            viewport_class="mobile_compact",
            proof_data=pass_proof,
        )
    recs = DesignDecisionEngine().recommend_directions_post_qa(
        domain="retail",
        learning_engine=learner,
        target="android",
        viewport_class="mobile_compact",
        mmr_lambda=0.65,
        top_k=4,
    )
    assert len(recs) == 4
    assert recs[0].profile.value == "EDITORIAL"
    assert "mmr_score" in recs[0].metadata


def test_r5_locked_style_fields_are_strictly_immutable_against_learning(
    tmp_path: Path,
) -> None:
    contract = ProjectStyleContract(
        project_name="showroom_pos",
        style_pack_id=StylePackId.TACTILE_25D,
        brand_seed="#0F766E",
        a11y_floor="aaa_52dp",
        numeric_precision="financial_tabular",
    )
    lock_path = save_style_lock(tmp_path, contract, invalidate_qa=False)
    before_bytes = lock_path.read_text(encoding="utf-8")

    engine = DesignLearningEngine()
    for locked_key in sorted(_LOCKED_STYLE_KEYS):
        with pytest.raises(PermissionError):
            guard_autonomous_tuning({locked_key: "mutated"})
        with pytest.raises(PermissionError):
            engine.apply_autonomous_hints({locked_key: "mutated"}, style_lock_path=lock_path)
        with pytest.raises(PermissionError):
            DesignDecisionEngine().recommend_directions_post_qa(
                domain="retail",
                style_lock=contract,
                autonomous_hints={locked_key: "mutated"},
            )

    with pytest.raises(PermissionError):
        guard_autonomous_tuning({"unknown_key": 123})

    # Safe autonomous hints succeed without touching .unigov/ui_style_lock.json
    assert "density_hint" in _SAFE_AUTONOMOUS_KEYS
    applied = engine.apply_autonomous_hints(
        {"density_hint": "compact", "layout_hint": "pos_split"},
        style_lock_path=lock_path,
    )
    assert applied == {"density_hint": "compact", "layout_hint": "pos_split"}
    assert lock_path.read_text(encoding="utf-8") == before_bytes
    reloaded = load_style_lock(tmp_path)
    assert reloaded is not None
    assert reloaded.style_pack_id == StylePackId.TACTILE_25D
    assert reloaded.brand_seed == "#0F766E"
    assert reloaded.a11y_floor == "aaa_52dp"
    assert reloaded.numeric_precision == "financial_tabular"
