from __future__ import annotations

import json
import re
import statistics
from datetime import datetime
from pathlib import Path

UNITS = {"K": 1 / 1024, "M": 1.0, "G": 1024.0}
COMPLETION = re.compile(r"^(\S+ \S+) - omlx\.server - INFO - Chat completion: .*?, (\d+) tokens in ([\d.]+)s .*?"
                        r"prompt: (\d+),.*?stream_model_ttft=([\d.]+)s")
MIN_DECODE_TOKENS = 32


def battery_percent(pmset_batt: str) -> int | None:
    match = re.search(r"(\d+)%;", pmset_batt)
    return int(match.group(1)) if match else None


def memory_summary(monitor: Path) -> dict:
    records = [json.loads(line) for line in monitor.read_text(encoding="utf-8").splitlines()]
    swap = [float(m.group(1)) for r in records if (m := re.search(r"used = ([\d.]+)M", r.get("swap", "")))]
    swapouts = [int(m.group(1)) for r in records if (m := re.search(r"Swapouts:\s+(\d+)", r.get("vm_stat", "")))]
    levels = [int(r["pressure_level"]) for r in records if r.get("pressure_level", "").isdigit()]
    footprints = [float(m.group(1)) * UNITS[m.group(2)] / 1024 for r in records
                  if (m := re.search(r"Footprint: ([\d.]+) ([KMG])B", r.get("server_footprint", "")))]
    battery = [p for r in records if (p := battery_percent(r.get("battery", ""))) is not None]
    rss = [r["server_rss_kb"] / 1024**2 for r in records if "server_rss_kb" in r]
    return {"samples": len(records),
            "peak_server_footprint_gib": max(footprints, default=None),
            "peak_server_rss_gib": max(rss, default=None),
            "swap_growth_mib": max(swap) - swap[0] if swap else None,
            "swapout_pages": swapouts[-1] - swapouts[0] if swapouts else None,
            "max_pressure_level": max(levels, default=None),
            "battery_percent_first_last": [battery[0], battery[-1]] if battery else None}


def inference_intervals(events: Path, offset: float) -> list[tuple[float, float]]:
    intervals = []
    start = None
    for line in events.read_text(encoding="utf-8").splitlines():
        event = json.loads(line) if line.startswith("{") else {}
        if event.get("type") == "turn_start":
            start = event["_elapsed"]
        elif event.get("type") == "message_end" and start is not None and event.get("message", {}).get("role") == "assistant":
            intervals.append((offset + start, offset + event["_elapsed"]))
            start = None
    return intervals


def overlap_seconds(intervals: list[tuple[float, float]]) -> dict[int, float]:
    edges = sorted([(start, 1) for start, _ in intervals] + [(end, -1) for _, end in intervals])
    seconds: dict[int, float] = {}
    active, previous = 0, 0.0
    for moment, delta in edges:
        if active:
            seconds[active] = round(seconds.get(active, 0.0) + moment - previous, 3)
        active, previous = active + delta, moment
    return seconds


def request_rates(server_log: Path, since: float, wall_seconds: float) -> dict:
    """Streamed chat completions logged at or after `since` (epoch seconds). Decode excludes time to first token and
    requests shorter than MIN_DECODE_TOKENS; aggregate is all generated tokens over `wall_seconds`."""
    requests = []
    for line in server_log.read_text(encoding="utf-8", errors="replace").splitlines():
        match = COMPLETION.match(line)
        if match and datetime.strptime(match.group(1), "%Y-%m-%d %H:%M:%S,%f").timestamp() >= since:
            tokens, total, prompt, ttft = int(match.group(2)), float(match.group(3)), int(match.group(4)), float(match.group(5))
            requests.append((tokens, total, prompt, ttft))
    decode = sorted(t / (total - ttft) for t, total, _, ttft in requests if t >= MIN_DECODE_TOKENS and total > ttft)
    ttfts = sorted(r[3] for r in requests)
    generated = sum(r[0] for r in requests)
    return {"requests": len(requests), "generated_tokens": generated, "prompt_tokens": sum(r[2] for r in requests),
            "aggregate_generated_tok_s": generated / wall_seconds if wall_seconds else None,
            "median_request_decode_tok_s": statistics.median(decode) if decode else None,
            "p10_request_decode_tok_s": decode[len(decode) // 10] if decode else None,
            "median_ttft_seconds": statistics.median(ttfts) if ttfts else None,
            "p90_ttft_seconds": ttfts[min(len(ttfts) - 1, len(ttfts) * 9 // 10)] if ttfts else None}
