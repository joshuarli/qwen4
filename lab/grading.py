from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

SOURCE_FILE = "src/pytest_parallel/scheduling.py"
TEST_FILE = "tests/test_partition.py"
# Staged trees sit under lab/; without -c and --rootdir pytest adopts lab/pytest.ini and prefixes node ids with the stage path.
PYTEST_FLAGS = ("-c", "pyproject.toml", "--rootdir", ".", "-p", "no:parallel", "-p", "no:cacheprovider")
PASSED, TESTS_FAILED = 0, 1
SCOUT_WORDS = (200, 350)
SCOUT_LINE_CITATIONS = (3, 6)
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
        words = len(answer.split())
        line_citations = len({(path, line) for path, line in citations if line})
        return {"accepted": not missing and bool(citations) and not invalid,
                "missing": missing, "invalid_citations": invalid, "kind": "scout-static",
                "words": words, "line_citations": line_citations,
                "contract_met": SCOUT_WORDS[0] <= words <= SCOUT_WORDS[1] and SCOUT_LINE_CITATIONS[0] <= line_citations <= SCOUT_LINE_CITATIONS[1]}

    def mechanic(self, task_id: str, cwd: Path, defective: Path, outdir: Path) -> dict:
        outdir.mkdir(parents=True, exist_ok=True)
        changed = changed_paths(cwd)
        test_files = [path for path in changed if is_test_file(path) and (cwd / path).is_file()]
        unrelated = sorted(set(changed) - {SOURCE_FILE} - set(test_files))
        checks = {"only_task_files_changed": not unrelated}
        checks["behavior"] = self._run([str(self.mechanic_check), task_id, str(cwd)], cwd, outdir / "behavior.log")
        checks["no_assertions_removed"] = all(
            assertion_count((cwd / path).read_text(encoding="utf-8"))
            >= assertion_count((defective / path).read_text(encoding="utf-8"))
            for path in test_files if (defective / path).is_file())
        relevant = sorted({TEST_FILE, *test_files})
        agent_tests = {path: cwd / path for path in relevant}
        original_tests = {path: self.pristine / path for path in relevant if (self.pristine / path).is_file()}
        original_ids = self._collect(cwd / "src", original_tests, outdir / "collect-original")
        if original_ids is None:
            raise RuntimeError(f"original tests do not collect; see {outdir / 'collect-original'}")
        new_tests = sorted(set(self._collect(cwd / "src", agent_tests, outdir / "collect-agent") or ()) - set(original_ids))
        checks["test_added"] = bool(new_tests)
        checks["pristine_tests_pass"] = self._pytest(cwd / "src", original_tests, outdir / "pristine-tests") == PASSED
        checks["agent_tests_pass"] = self._pytest(cwd / "src", agent_tests, outdir / "agent-tests") == PASSED
        checks["new_tests_fail_on_defect"] = bool(new_tests) and self._pytest(
            defective / "src", agent_tests, outdir / "new-tests-on-defect", new_tests) == TESTS_FAILED
        return {"accepted": all(checks.values()), "checks": checks, "changed": changed, "new_tests": new_tests,
                "kind": "mechanic-external"}

    def _stage(self, source: Path, test_files: dict[str, Path], stage: Path) -> Path:
        shutil.rmtree(stage, ignore_errors=True)
        shutil.copytree(self.pristine, stage / "tree")
        shutil.rmtree(stage / "tree" / "src")
        shutil.copytree(source, stage / "tree" / "src")
        for path, content in test_files.items():
            shutil.copyfile(content, stage / "tree" / path)
        return stage / "tree"

    def _collect(self, source: Path, test_files: dict[str, Path], stage: Path) -> list[str] | None:
        tree = self._stage(source, test_files, stage)
        if not self._run(["-m", "pytest", *PYTEST_FLAGS, "--collect-only", "-q", *test_files], tree, stage / "collect.log"):
            return None
        return [line for line in (stage / "collect.log").read_text(encoding="utf-8").splitlines() if "::" in line]

    def _pytest(self, source: Path, test_files: dict[str, Path], stage: Path, selected: list[str] | None = None) -> int | None:
        tree = self._stage(source, test_files, stage)
        return self._returncode(["-m", "pytest", *PYTEST_FLAGS, "-q", *(selected or test_files)], tree, stage / "pytest.log")

    def _run(self, arguments: list[str], cwd: Path, log: Path) -> bool:
        return self._returncode(arguments, cwd, log) == PASSED

    def _returncode(self, arguments: list[str], cwd: Path, log: Path) -> int | None:
        env = dict(os.environ, PYTHONPATH=str(cwd.resolve() / "src"), PYTHONDONTWRITEBYTECODE="1", TMPDIR=str(self.scratch))
        self.scratch.mkdir(parents=True, exist_ok=True)
        with log.open("w", encoding="utf-8") as stream:
            try:
                return subprocess.run([str(self.task_python), *arguments], cwd=cwd, env=env, stdout=stream,
                                      stderr=subprocess.STDOUT, timeout=120).returncode
            except subprocess.TimeoutExpired:
                stream.write("\nevaluator timeout\n")
                return None


def is_test_file(path: str) -> bool:
    return path.startswith("tests/test_") and path.endswith(".py")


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
