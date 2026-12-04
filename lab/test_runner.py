import os
import subprocess

import pytest

import lab


def test_pi_attempt_does_not_wait_on_the_runner_stdin(tmp_path, monkeypatch):
    fake = tmp_path / "pi"
    fake.write_text("#!/bin/sh\ncat >/dev/null\necho '{\"type\":\"turn_start\"}'\n")
    fake.chmod(0o755)
    monkeypatch.setattr(lab, "PI", fake)
    read_end, write_end = os.pipe()
    saved = os.dup(0)
    os.dup2(read_end, 0)
    try:
        result = lab.run_pi("scout", 1, tmp_path, "prompt", tmp_path / "out", timeout_s=5)
    finally:
        os.dup2(saved, 0)
        for fd in (saved, read_end, write_end):
            os.close(fd)
    assert (result["timed_out"], result["turn_starts"]) == (False, 1)


def test_stop_handles_a_server_started_by_the_same_process(tmp_path, monkeypatch):
    monkeypatch.setattr(lab, "RUN", tmp_path)
    server = subprocess.Popen(["/bin/sleep", "60"], start_new_session=True)
    (tmp_path / "server.pid").write_text(f"{server.pid}\n")
    assert lab.cmd_stop(None) == 0
    assert not (tmp_path / "server.pid").exists()


def test_analysis_never_pools_a_labelled_adjustment_into_primary_conditions(tmp_path, monkeypatch):
    for run_id, accepted, throughput in (("primary", True, 30.0), ("adjust", False, 10.0)):
        condition = tmp_path / "results" / run_id / "rep1" / "c2"
        (condition / "attempts").mkdir(parents=True)
        (condition / "attempts" / "pi.jsonl").write_text("")
        (condition / "monitor.jsonl").write_text("")
        lab.write_json(condition / "results.json", {
            "run_id": run_id, "repetition": 1, "concurrency": 2, "verified_tasks_per_hour": throughput,
            "batch_elapsed_seconds": 1.0, "agent_loop_elapsed_seconds": 1.0,
            "attempts": {"s": {"task": {"role": "scout"}, "outdir": str(condition / "attempts"),
                               "pi": {"elapsed": 1.0, "dispatch_offset": 0.0}}},
            "evaluations": {"s": {"accepted": accepted}}})
    monkeypatch.setattr(lab, "RESULTS", tmp_path / "results")
    monkeypatch.setattr(lab, "ROOT", tmp_path)
    lab.cmd_analyze(None)
    runs = lab.read_json(tmp_path / "analysis" / "summary.json")["runs"]
    primary = runs["primary"]["conditions"]["2"]
    assert (primary["accepted"], primary["total"], primary["mean_verified_tasks_per_hour"]) == (1, 1, 30.0)
    assert runs["adjust"]["conditions"]["2"]["accepted"] == 0


def test_pool_jobs_reject_an_unknown_role_before_anything_runs(tmp_path):
    jobs = tmp_path / "jobs.tsv"
    jobs.write_text(f"# comment\nscout\t{tmp_path}\tfind it\nplanner\t{tmp_path}\tplan\n")
    with pytest.raises(SystemExit, match="jobs.tsv:3"):
        lab.read_jobs(jobs)
