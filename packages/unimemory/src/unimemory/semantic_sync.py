"""
Atomic historical JSONL export/import synchronization for Tier 3 Semantic Graph.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from unimemory.db import db_transaction, delete_fts_entry, upsert_fts_entry


def export_semantic_jsonl(conn: sqlite3.Connection, out_path: Path | str) -> int:
    """Export semantic facts (with full bitemporal metadata) to deterministic JSONL."""
    rows = conn.execute(
        """
        SELECT fact_id, subject, predicate, object, confidence,
               valid_from, valid_to, is_current, tx_from, tx_to, provenance, authority
        FROM semantic_triplets
        ORDER BY valid_from ASC, fact_id ASC
        """
    ).fetchall()
    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    for r in rows:
        content_hash = hashlib.sha256(
            f"{r['subject']}|{r['predicate']}|{r['object']}".encode()
        ).hexdigest()[:16]
        rec = {
            "fact_id": r["fact_id"],
            "subject": r["subject"],
            "predicate": r["predicate"],
            "object": r["object"],
            "confidence": r["confidence"],
            "valid_from": r["valid_from"],
            "valid_to": r["valid_to"],
            "is_current": bool(r["is_current"]),
            "tx_from": r["tx_from"],
            "tx_to": r["tx_to"],
            "provenance": r["provenance"],
            "authority": r["authority"],
            "content_hash": content_hash,
        }
        lines.append(json.dumps(rec, ensure_ascii=False))
    p.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return len(lines)


def import_semantic_jsonl(conn: sqlite3.Connection, in_path: Path | str) -> dict[str, int]:
    """Atomically and idempotently merge JSONL semantic facts preserving historical timestamps."""
    p = Path(in_path)
    if not p.is_file():
        return {"imported": 0, "skipped_duplicates": 0}
    existing_keys: set[tuple[str, str, str | None]] = set()
    existing_hashes: set[str] = set()
    for r in conn.execute("SELECT subject, predicate, object, valid_from FROM semantic_triplets").fetchall():
        h = hashlib.sha256(f"{r['subject']}|{r['predicate']}|{r['object']}".encode()).hexdigest()[:16]
        existing_hashes.add(h)
        existing_keys.add((h, str(r["valid_from"]), None))

    imported = 0
    skipped = 0
    now_str = datetime.now(UTC).isoformat()
    with db_transaction(conn):
        for raw_line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw_line.strip()
            if not line:
                continue
            rec = json.loads(line)
            h = rec.get("content_hash") or hashlib.sha256(
                f"{rec['subject']}|{rec['predicate']}|{rec['object']}".encode()
            ).hexdigest()[:16]
            if h in existing_hashes:
                skipped += 1
                continue
            existing_hashes.add(h)

            valid_from = rec.get("valid_from") or now_str
            fact_id = rec.get("fact_id") or f"fact_{hashlib.sha256(f'{h}:{valid_from}'.encode()).hexdigest()[:12]}"
            valid_to = rec.get("valid_to")
            is_current = 1 if rec.get("is_current", True) else 0
            tx_from = rec.get("tx_from") or valid_from
            tx_to = rec.get("tx_to")
            provenance = rec.get("provenance") or "sync"
            authority = rec.get("authority") or "imported"

            conn.execute(
                """
                INSERT OR REPLACE INTO semantic_triplets (
                    fact_id, subject, predicate, object, confidence,
                    valid_from, valid_to, is_current, tx_from, tx_to, provenance, authority
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    fact_id,
                    rec["subject"],
                    rec["predicate"],
                    rec["object"],
                    float(rec.get("confidence", 1.0)),
                    valid_from,
                    valid_to,
                    is_current,
                    tx_from,
                    tx_to,
                    provenance,
                    authority,
                ),
            )
            if is_current:
                upsert_fts_entry(
                    conn,
                    doc_id=fact_id,
                    tier_name="semantic",
                    entity_key=rec["subject"],
                    content_text=f"{rec['subject']} {rec['predicate']} {rec['object']}",
                    project="GLOBAL",
                )
            else:
                delete_fts_entry(conn, doc_id=fact_id, tier_name="semantic")
            imported += 1

    return {"imported": imported, "skipped_duplicates": skipped}


__all__ = ["export_semantic_jsonl", "import_semantic_jsonl"]
