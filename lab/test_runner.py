import http.server
import json
import os
import shlex
import threading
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
        result = lab.run_pi("scout", 1, lab.PROFILES["baseline"], tmp_path, "prompt", tmp_path / "out", timeout_s=5)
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
        (condition / "attempts" / "s").mkdir(parents=True)
        (condition / "attempts" / "s" / "pi.jsonl").write_text("")
        (condition / "monitor.jsonl").write_text("")
        (condition / "server.log").write_text("")
        lab.write_json(condition / "results.json", {
            "run_id": run_id, "repetition": 1, "concurrency": 2, "verified_tasks_per_hour": throughput, "wall_start": 0.0,
            "batch_elapsed_seconds": 1.0, "agent_loop_elapsed_seconds": 1.0,
            "attempts": {"s": {"task": {"role": "scout"}, "outdir": str(tmp_path / "moved-checkout" / "attempts" / "s"),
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
lab.serving_profile = lambda: ("baseline", lab.PROFILES["baseline"])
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
        lab.run_condition(2, 1, "dead", lab.PROFILES["baseline"])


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


class CapturingServer(http.server.ThreadingHTTPServer):
    bodies: list[dict]


class Capture(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        self.server.bodies.append(json.loads(self.rfile.read(int(self.headers["content-length"]))))
        self.send_response(500)
        self.end_headers()

    def log_message(self, *args):
        pass


@pytest.mark.parametrize(("profile", "role", "kwargs"), [
    ("baseline", "mechanic", {"enable_thinking": True, "preserve_thinking": True}),
    ("low", "mechanic", {"enable_thinking": True, "preserve_thinking": True, "reasoning_effort": "low"}),
    ("low-scout-nothink", "scout", {"enable_thinking": False, "preserve_thinking": True}),
])
def test_pinned_pi_sends_the_profile_reasoning_controls(tmp_path, monkeypatch, profile, role, kwargs):
    server = CapturingServer(("127.0.0.1", 0), Capture)
    server.bodies = []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(lab, "BASE_URL", f"http://127.0.0.1:{server.server_address[1]}/v1")
    monkeypatch.setattr(lab, "ROOT", tmp_path)
    monkeypatch.setattr(lab, "WORK", tmp_path / "work")
    lab.write_pi_agents(lab.PROFILES[profile], workers=1)
    try:
        lab.run_pi(role, 1, lab.PROFILES[profile], tmp_path, "say hi", tmp_path / "out", timeout_s=60)
    finally:
        server.shutdown()
    body = server.bodies[0]
    assert body["chat_template_kwargs"] == kwargs
    assert body.get("thinking_budget") == (2048 if kwargs["enable_thinking"] else None)


def test_a_drifted_pi_install_refuses_to_start(tmp_path, monkeypatch):
    fake = tmp_path / "pi"
    fake.write_text("#!/bin/sh\necho 9.9.9\n")
    fake.chmod(0o755)
    monkeypatch.setattr(lab, "PI", fake)
    with pytest.raises(lab.UsageError, match="pins Pi"):
        lab.verify_stack()
