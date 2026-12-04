import os
import shlex
import signal
import subprocess
import sys
import time
from pathlib import Path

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
    with pytest.raises(lab.UsageError, match="jobs.tsv:3"):
        lab.read_jobs(jobs)


INTERRUPT_HARNESS = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import lab
tmp = Path(sys.argv[2])
lab.PI, lab.ROOT, lab.WORK = tmp / "pi", tmp / "root", tmp / "work"
lab.server_pid = lambda: 1
sys.argv = ["lab", "pool", str(tmp / "jobs.tsv"), "--concurrency", "1"]
raise SystemExit(lab.main())
"""


def test_interrupt_stops_the_running_agent_and_starts_no_further_job(tmp_path):
    fake = tmp_path / "pi"
    fake.write_text(f"#!/bin/sh\necho $$ >> '{tmp_path}/started'\nexec sleep 60\n")
    fake.chmod(0o755)
    (tmp_path / "jobs.tsv").write_text(f"scout\t{tmp_path}\tone\nscout\t{tmp_path}\ttwo\n")
    runner = subprocess.Popen([sys.executable, "-c", INTERRUPT_HARNESS, str(Path(lab.__file__).parent), str(tmp_path)],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    started = tmp_path / "started"
    deadline = time.monotonic() + 20
    while not (started.exists() and started.read_text().strip()) and time.monotonic() < deadline:
        time.sleep(0.05)
    runner.send_signal(signal.SIGINT)
    _, stderr = runner.communicate(timeout=20)
    agents = [int(line) for line in started.read_text().split()]
    assert runner.returncode == -signal.SIGINT, stderr
    assert "interrupted" in stderr and "Traceback" not in stderr
    assert len(agents) == 1
    with pytest.raises(ProcessLookupError):
        os.kill(agents[0], 0)


def test_a_dead_server_fails_the_condition_with_its_reason(tmp_path, monkeypatch):
    monkeypatch.setattr(lab, "RESULTS", tmp_path / "results")
    monkeypatch.setattr(lab, "WORKSPACES", tmp_path / "workspaces")
    monkeypatch.setattr(lab, "server_pid", lambda: None)
    monkeypatch.setattr(lab, "monitor_system", lambda stop, path: stop.wait())
    with pytest.raises(RuntimeError, match="serving process died"):
        lab.run_condition(2, 1, "dead")


def test_every_documented_example_parses():
    parser = lab.build_parser()
    for command in lab.COMMANDS:
        assert parser.parse_args(shlex.split(command.example)[1:]).command == command.name


def test_bare_invocation_prints_help_and_a_bad_jobs_file_is_a_usage_error(tmp_path):
    script = str(Path(lab.__file__))
    bare = subprocess.run([sys.executable, script], capture_output=True, text=True)
    missing = subprocess.run([sys.executable, script, "pool", str(tmp_path / "none.tsv")], capture_output=True, text=True)
    assert bare.returncode == 0 and "lab pool jobs.tsv" in bare.stdout
    assert missing.returncode == 2 and "Traceback" not in missing.stderr
