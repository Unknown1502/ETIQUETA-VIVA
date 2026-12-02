"""Review-service settings. Everything environment-specific is explicit and injectable; there are no default accounts or secrets."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


@dataclass
class Settings:
    data_dir: Path  # holds review.db, snapshots/, published/
    guide_dir: Path  # directory with entries.json (+ verification.json) for the EPA Guide
    g1_results: Path | None = None  # reports/g1/FINAL-G1-RESULTS.json, shown read-only on the dashboard
    clock: Callable[[], str] = utc_now
    session_ttl_s: int = 8 * 3600
    max_failed_logins: int = 5
    lockout_s: int = 15 * 60
    max_upload_bytes: int = 50 * 1024 * 1024
    secure_cookies: bool = True  # set False only for plain-http local development
    argon2_time_cost: int = 3
    argon2_memory_kib: int = 64 * 1024
    allowed_origins: tuple[str, ...] = ()  # exact Origin values accepted on unsafe requests besides the request's own host
    extra: dict[str, str] = field(default_factory=dict)
    # Restricted reviewer import read by /api/source-candidates/import-accepted (read only). Tests inject a synthetic file here.
    accepted_candidates_path: Path = field(
        default_factory=lambda: Path(__file__).resolve().parents[2] / "data" / "review-candidates" / "087290-00035-20220824.json")
    # Restricted statement-level evidence (N2): both language crops and full bilingual pages. Read only; reviewer roles only.
    source_evidence_dir: Path = field(default_factory=lambda: Path(__file__).resolve().parents[2] / "data" / "source-evidence")

    @property
    def db_path(self) -> Path:
        return self.data_dir / "review.db"

    @property
    def snapshot_dir(self) -> Path:
        return self.data_dir / "snapshots"

    @property
    def published_dir(self) -> Path:
        return self.data_dir / "published"
