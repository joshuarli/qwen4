from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

SOURCE_FILE = "src/pytest_parallel/scheduling.py"
TEST_FILE = "tests/test_partition.py"
CITATION = re.compile(r"((?:src|tests)/[\w./-]*?\.py)(?::(\d+))?")


@dataclass(frozen=True)
class Grader:
    task_python: Path
    mechanic_check: Path
    pristine: Path
    scratch: Path

    def scout(self, required: list[str], answer: str) -> dict:
        lower = answer.lower()
        missing = [token for token in required if token.lower() not in lower]
        citations = CITATION.findall(answer)
        invalid = sorted({
            f"{path}:{line}" if line else path
            for path, line in citations
            if not (self.pristine / path).is_file()
            or (line and int(line) > len((self.pristine / path).read_text(encoding="utf-8").splitlines()))
        })
        return {"accepted": not missing and bool(citations) and not invalid,
                "missing": missing, "invalid_citations": invalid, "kind": "scout-static"}

    def mechanic(self, task_id: str, cwd: Path, defective: Path, outdir: Path) -> dict:
        outdir.mkdir(parents=True, exist_ok=True)
        changed = changed_paths(cwd)
        unrelated = sorted(set(changed) - {SOURCE_FILE, TEST_FILE})
        checks = {"only_task_files_changed": not unrelated}
        checks["behavior"] = self._run([str(self.mechanic_check), task_id, str(cwd)], cwd, outdir / "behavior.log")
        original_tests = (defective / TEST_FILE).read_text(encoding="utf-8")
        test_file = cwd / TEST_FILE
        agent_tests = test_file.read_text(encoding="utf-8") if test_file.is_file() else ""
        checks["test_added"] = agent_tests != original_tests and assertion_count(agent_tests) >= assertion_count(original_tests)
        checks["pristine_tests_pass"] = self._pytest(cwd / "src", self.pristine / TEST_FILE, outdir / "pristine-tests")
        checks["agent_tests_pass"] = bool(agent_tests) and self._pytest(cwd / "src", test_file, outdir / "agent-tests")
        checks["agent_tests_fail_on_defect"] = bool(agent_tests) and not self._pytest(
            defective / "src", test_file, outdir / "agent-tests-on-defect")
        return {"accepted": all(checks.values()), "checks": checks, "changed": changed, "kind": "mechanic-external"}

    def _pytest(self, source: Path, test_file: Path, stage: Path) -> bool:
        shutil.rmtree(stage, ignore_errors=True)
        shutil.copytree(self.pristine, stage / "tree")
        shutil.rmtree(stage / "tree" / "src")
        shutil.copytree(source, stage / "tree" / "src")
        shutil.copyfile(test_file, stage / "tree" / TEST_FILE)
        return self._run(["-m", "pytest", "-p", "no:parallel", "-p", "no:cacheprovider", "-q", TEST_FILE],
                         stage / "tree", stage / "pytest.log")

    def _run(self, arguments: list[str], cwd: Path, log: Path) -> bool:
        env = dict(os.environ, PYTHONPATH="src", PYTHONDONTWRITEBYTECODE="1", TMPDIR=str(self.scratch))
        self.scratch.mkdir(parents=True, exist_ok=True)
        with log.open("w", encoding="utf-8") as stream:
            try:
                return subprocess.run([str(self.task_python), *arguments], cwd=cwd, env=env, stdout=stream,
                                      stderr=subprocess.STDOUT, timeout=120).returncode == 0
            except subprocess.TimeoutExpired:
                stream.write("\nevaluator timeout\n")
                return False


def assertion_count(source: str) -> int:
    return len(re.findall(r"\bassert\b|pytest\.raises", source))


def git(cwd: Path, *arguments: str) -> str:
    return subprocess.run(["git", "-c", "user.name=lab", "-c", "user.email=lab@invalid", "-c", "commit.gpgsign=false",
                           "-c", "core.hooksPath=/dev/null", *arguments],
                          cwd=cwd, check=True, text=True, stdout=subprocess.PIPE).stdout


def snapshot(cwd: Path) -> None:
    git(cwd, "init", "-q")
    git(cwd, "add", "-A")
    git(cwd, "commit", "-q", "-m", "snapshot")
    git(cwd, "tag", "snapshot")


def changed_paths(cwd: Path) -> list[str]:
    tracked = git(cwd, "diff", "--name-only", "snapshot").splitlines()
    untracked = git(cwd, "ls-files", "--others", "--exclude-standard").splitlines()
    return sorted({p for p in tracked + untracked if "__pycache__" not in p and ".pytest_cache" not in p})


def patch_text(cwd: Path) -> str:
    git(cwd, "add", "-A", "-N")
    return git(cwd, "diff", "snapshot")
