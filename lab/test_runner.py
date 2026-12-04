import os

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
