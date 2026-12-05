"""Extract a verified completed-round review map snapshot from local vct.duckdb."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.normalization.vct_reference import VctReferenceNormalizer, extract_vct_reference_map_payload


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--duckdb-path",
        type=Path,
        default=REPO_ROOT / "data" / "raw" / "vct.duckdb",
    )
    parser.add_argument("--match-id", default="754730")
    parser.add_argument("--game-id", default="283266")
    parser.add_argument(
        "--output",
        type=Path,
        default=REPO_ROOT / "data" / "real_review" / "vct_reference_754730_283266.json",
    )
    args = parser.parse_args()

    payload = extract_vct_reference_map_payload(
        args.duckdb_path,
        match_id=args.match_id,
        game_id=args.game_id,
    )
    # Validate round-trip normalization strictly before writing
    match = VctReferenceNormalizer().normalize(payload)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(payload, indent=2, ensure_ascii=True) + "\n"
    args.output.write_text(serialized, encoding="utf-8")
    sha256 = hashlib.sha256(args.output.read_bytes()).hexdigest()
    print(
        json.dumps(
            {
                "output": str(args.output),
                "sha256": sha256,
                "match_id": match.match_id,
                "map_name": match.maps[0].map_name,
                "rounds": len(match.maps[0].rounds),
                "final_score": match.maps[0].final_score,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
