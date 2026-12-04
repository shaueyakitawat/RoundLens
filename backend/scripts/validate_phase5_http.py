"""Exercise the synthetic API over HTTP with a fresh cache and no model credentials."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

import httpx

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    with tempfile.TemporaryDirectory(prefix="roundlens-phase5-") as directory:
        env = dict(os.environ)
        env.pop("GEMINI_API_KEY", None)
        env.update(
            EXPLANATION_CACHE_DIR=directory,
            EXPLANATION_RUNTIME_GENERATION_ENABLED="false",
            API_RATE_LIMIT="1",
            API_MAX_CONCURRENT_GENERATIONS="1",
        )
        proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--app-dir", "backend", "--host", "127.0.0.1", "--port", str(port)],
            cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        try:
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=5) as client:
                for _ in range(100):
                    try:
                        health = client.get("/health")
                        break
                    except httpx.ConnectError:
                        if proc.poll() is not None:
                            raise RuntimeError("Uvicorn exited before readiness")
                        time.sleep(0.1)
                else:
                    raise RuntimeError("Uvicorn readiness timed out")
                assert health.status_code == 200
                assert health.json()["repository_ready"] and health.json()["permitted_dataset_count"] == 9
                assert health.json()["runtime_generation_enabled"] is False
                files = list(Path(directory).glob("*.json"))
                assert len(files) == 11
                for url in ("/openapi.json", "/docs", "/api/v1/matches", "/api/v1/demo", "/api/v1/evaluation"):
                    assert client.get(url).status_code == 200, url
                matches = client.get("/api/v1/matches").json()
                assert len(matches) == 9 and all(m["is_synthetic"] for m in matches)
                demo = client.get("/api/v1/demo").json()
                assert demo["is_synthetic"] and "SYNTHETIC" in demo["source_label"]
                mid, mp = demo["default_match_id"], demo["default_map_id"]
                root = f"/api/v1/matches/{mid}/maps/{mp}/rounds"
                assert client.get(f"/api/v1/matches/{mid}").status_code == 200
                assert len(client.get(root).json()["rounds"]) == 10
                assert client.get(f"{root}/1").status_code == 200
                for num in (1, 3):
                    base = f"{root}/{num}"
                    events = client.get(f"{base}/events").json()
                    assert events["cursor_applied"] == 0 and events["events"] == []
                    assert len(events["current_player_states"]) == 10
                    assert events["current_active_player_counts"] and events["current_surviving_player_counts"]
                    step = client.get(f"{base}/events", params={"cursor": 1}).json()
                    assert len(step["events"]) == 1
                    assert step["events"][0]["player_states"]
                    assert client.get(f"{base}/analysis").json()["winner_team_id"] is None
                    assert client.post(f"{base}/explanation", json={}).json()["delivery_status"] == "UNAVAILABLE"
                    analysis = client.get(f"{base}/analysis", params={"playback_context": "ROUND_COMPLETE"}).json()
                    assert analysis["availability_status"] == "READY" and analysis["winner_team_id"]
                    if num == 3:
                        assert any(f.get("supporting_event_ids") for f in analysis["contextual_facts"])
                    started = time.perf_counter()
                    response = client.post(f"{base}/explanation", json={"playback_context": "BUY_PHASE"})
                    elapsed_ms = (time.perf_counter() - started) * 1000
                    assert response.status_code == 200
                    explanation = response.json()
                    if num == 1:
                        assert explanation["delivery_status"] == "SILENT_NORMAL_ROUND" and not explanation["explanation"]
                    else:
                        assert analysis["round_classification"] == "UPSET"
                        assert explanation["delivery_status"] == "READY" and explanation["cache_hit"]
                        assert explanation["generation_source"] == "AI_NARRATIVE_PLAN"
                        latency_ms = round(elapsed_ms, 2)
                # Verify Round 7 resurrection transition + after_cursor incremental slice
                r7_tot = client.get(f"{root}/7/events").json()["total_competitive_events"]
                r7_all = client.get(f"{root}/7/events", params={"cursor": r7_tot}).json()
                rev_pos = next(i + 1 for i, e in enumerate(r7_all["events"]) if e["event_type"] == "PLAYER_REVIVED")
                r7_inc = client.get(f"{root}/7/events", params={"cursor": rev_pos, "after_cursor": rev_pos - 1}).json()
                assert len(r7_inc["events"]) == 1 and r7_inc["events"][0]["event_type"] == "PLAYER_REVIVED"
                r7_pid = r7_inc["events"][0]["target_player_id"]
                assert r7_inc["current_player_states"][r7_pid] == "ALIVE"
                # Verify concurrent cached explanation hits do not hit false 429 despite API_RATE_LIMIT=1
                with ThreadPoolExecutor(max_workers=6) as pool:
                    concurrent_resps = [
                        fut.result(timeout=5)
                        for fut in [
                            pool.submit(client.post, f"{root}/3/explanation", json={"playback_context": "BUY_PHASE"})
                            for _ in range(10)
                        ]
                    ]
                assert all(r.status_code == 200 and r.json()["cache_hit"] is True for r in concurrent_resps)
                outcome = client.post("/api/v1/matches/match:SYNTH_4A_NC_OUTCOME_ONLY/maps/map:val:synth-4a-outcome-only/rounds/6/explanation", json={"playback_context": "ROUND_COMPLETE"})
                assert outcome.json()["delivery_status"] == "ABSTAINED"
                assert client.get("/api/v1/matches/112138727088677911").status_code == 403
                oversized = client.post(f"{root}/3/explanation", content=iter([b"x" * 5000, b"x" * 5000]))
                assert oversized.status_code == 413 and oversized.headers["x-request-id"] == oversized.json()["request_id"]
                print(json.dumps({"health": "ready", "synthetic_datasets": len(matches), "fresh_cache_artifacts": len(files), "normal": "SILENT_NORMAL_ROUND", "outcome_only": "ABSTAINED", "upset": "AI_NARRATIVE_PLAN cache hit", "cached_explanation_http_ms": latency_ms, "concurrent_cached_ok": len(concurrent_resps), "resurrection_after_cursor_ok": True, "chunked_oversize": 413, "runtime_generation": False}, indent=2))
        finally:
            proc.terminate()
            proc.wait(timeout=5)


if __name__ == "__main__":
    main()
