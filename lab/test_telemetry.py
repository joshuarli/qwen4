import json

from datetime import datetime

from telemetry import memory_summary, overlap_seconds, request_rates


def test_overlap_counts_only_time_with_concurrent_requests():
    assert overlap_seconds([(0.0, 4.0), (2.0, 6.0), (8.0, 9.0)]) == {1: 5.0, 2: 2.0}


def test_memory_summary_reports_new_swap_not_preexisting(tmp_path):
    records = [{"swap": f"total = 9.00M  used = {used}M", "pressure_level": level, "server_footprint": f"x Footprint: {size}"}
               for used, level, size in ((100.0, "1", "2048 MB"), (164.0, "2", "30 GB"))]
    path = tmp_path / "m.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records))
    summary = memory_summary(path)
    assert (summary["swap_growth_mib"], summary["max_pressure_level"], summary["peak_server_footprint_gib"]) == (64.0, 2, 30.0)


def test_memory_summary_exposes_a_battery_draining_while_on_adapter(tmp_path):
    line = " -InternalBattery-0 (id=1)\t{}%; charging; present: true"
    path = tmp_path / "m.jsonl"
    path.write_text("".join(json.dumps({"battery": line.format(p)}) + "\n" for p in (40, 22, 7)))
    assert memory_summary(path)["battery_percent_first_last"] == [40, 7]


def test_request_rates_exclude_ttft_short_requests_and_earlier_warmup(tmp_path):
    line = ("{} - omlx.server - INFO - Chat completion: model=m, {} tokens in {}s (1.0 tok/s), prompt: {}, finish_reason=stop, "
            "max_tokens=8192, request_max_tokens=8192, stream_model_ttft={}s, stream_visible_ttft={}s")
    log = tmp_path / "server.log"
    log.write_text("\n".join([
        line.format("2026-12-04 10:00:00,000", 500, 3.0, 10, 1.0, 1.0),
        "2026-12-04 10:00:05,000 - omlx.scheduler - INFO - Prefix cache restore",
        line.format("2026-12-04 10:00:10,000", 100, 6.0, 2000, 2.0, 2.0),
        line.format("2026-12-04 10:00:20,000", 4, 1.5, 3000, 1.0, 1.0),
    ]) + "\n")
    since = datetime(2026, 12, 4, 10, 0, 1).timestamp()
    rates = request_rates(log, since, wall_seconds=26.0)
    assert (rates["requests"], rates["generated_tokens"], rates["prompt_tokens"]) == (2, 104, 5000)
    assert (rates["median_request_decode_tok_s"], rates["aggregate_generated_tok_s"]) == (25.0, 4.0)
