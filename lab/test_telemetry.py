import json

from telemetry import memory_summary, overlap_seconds


def test_overlap_counts_only_time_with_concurrent_requests():
    assert overlap_seconds([(0.0, 4.0), (2.0, 6.0), (8.0, 9.0)]) == {1: 5.0, 2: 2.0}


def test_memory_summary_reports_new_swap_not_preexisting(tmp_path):
    records = [{"swap": f"total = 9.00M  used = {used}M", "pressure_level": level, "server_footprint": f"x Footprint: {size}"}
               for used, level, size in ((100.0, "1", "2048 MB"), (164.0, "2", "30 GB"))]
    path = tmp_path / "m.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records))
    summary = memory_summary(path)
    assert (summary["swap_growth_mib"], summary["max_pressure_level"], summary["peak_server_footprint_gib"]) == (64.0, 2, 30.0)
