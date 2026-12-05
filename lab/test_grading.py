from pathlib import Path

import pytest

import lab
from grading import SOURCE_FILE, TEST_FILE, snapshot

NEW_TEST = """

def test_zero_weight_is_rejected():
    from pytest_parallel.scheduling import validate_weight

    with pytest.raises(pytest.UsageError):
        validate_weight(0.0, Path('z.py'))
"""


@pytest.fixture
def attempt(tmp_path: Path):
    (tmp_path / "pytest.ini").write_text("[pytest]\naddopts = -p no:pytest_parallel.plugin\n")
    cwd = tmp_path / "work"
    lab.copy_fixture(cwd, "m1-weight-zero")
    return cwd, tmp_path / "attempts" / "m1" / "evaluation"


def grade(cwd: Path, outdir: Path) -> dict:
    task = next(t for t in lab.tasks_manifest() if t["id"] == "m1-weight-zero")
    return lab.evaluate_task(task, cwd, {"final_text": ""}, outdir)


def fix(cwd: Path) -> None:
    lab.replace_once(cwd / SOURCE_FILE, "weight < 0.0", "weight <= 0.0")


def test_fix_with_regression_test_is_accepted_into_a_fresh_output_directory(attempt):
    cwd, outdir = attempt
    fix(cwd)
    with (cwd / TEST_FILE).open("a") as stream:
        stream.write(NEW_TEST)
    result = grade(cwd, outdir)
    assert result["accepted"], result


def test_fix_without_regression_test_is_rejected(attempt):
    cwd, outdir = attempt
    fix(cwd)
    assert grade(cwd, outdir)["checks"]["test_added"] is False


def test_gutted_tests_and_unrelated_edits_are_rejected(attempt):
    cwd, outdir = attempt
    fix(cwd)
    (cwd / TEST_FILE).write_text("def test_nothing():\n    pass\n")
    (cwd / "README.md").write_text("rewritten\n")
    result = grade(cwd, outdir)
    assert not result["accepted"]
    assert not result["checks"]["only_task_files_changed"]
    assert not result["checks"]["no_assertions_removed"]


def test_agent_git_commands_cannot_reach_the_experiment_repository(tmp_path: Path):
    snapshot_dir = tmp_path / "w"
    snapshot_dir.mkdir()
    (snapshot_dir / "a.txt").write_text("a\n")
    snapshot(snapshot_dir)
    assert (snapshot_dir / ".git").is_dir()


def test_scout_citation_must_resolve_in_the_snapshot():
    lab.prepare_fixture()
    required = ["merge_units"]
    good = lab.grader().scout(required, "merge_units in src/pytest_parallel/scheduling.py:80")
    bad = lab.grader().scout(required, "merge_units in src/pytest_parallel/groups.py")
    beyond = lab.grader().scout(required, "merge_units in src/pytest_parallel/scheduling.py:99999")
    assert good["accepted"]
    assert bad["invalid_citations"] == ["src/pytest_parallel/groups.py"]
    assert not beyond["accepted"]


def test_long_context_lanes_are_distinct_real_source():
    contexts = lab.longctx_inputs(4)
    assert len({c[:2000] for c in contexts}) == 4
    assert all(len(c) == lab.LONGCTX_CHARS for c in contexts)


def test_regression_test_may_live_in_any_existing_test_file(attempt):
    cwd, outdir = attempt
    fix(cwd)
    with (cwd / "tests/test_campaign.py").open("a") as stream:
        stream.write(NEW_TEST.replace("Path('z.py')", "__import__('pathlib').Path('z.py')"))
    result = grade(cwd, outdir)
    assert result["accepted"], result


def test_weakening_another_test_file_is_rejected(attempt):
    cwd, outdir = attempt
    fix(cwd)
    with (cwd / TEST_FILE).open("a") as stream:
        stream.write(NEW_TEST)
    (cwd / "tests/test_campaign.py").write_text("def test_nothing():\n    pass\n")
    assert not grade(cwd, outdir)["accepted"]


def test_a_new_test_that_also_passes_on_the_defect_is_rejected(attempt):
    cwd, outdir = attempt
    fix(cwd)
    with (cwd / TEST_FILE).open("a") as stream:
        stream.write(NEW_TEST.replace("test_zero_weight_is_rejected", "test_positive_weight_is_kept")
                     .replace("with pytest.raises(pytest.UsageError):\n        validate_weight(0.0, Path('z.py'))",
                              "assert validate_weight(2.0, Path('z.py')) == 2.0"))
    result = grade(cwd, outdir)
    assert result["new_tests"] == [f"{TEST_FILE}::test_positive_weight_is_kept"]
    assert (result["checks"]["test_added"], result["checks"]["new_tests_fail_on_defect"]) == (True, False)


def test_regression_test_may_live_in_a_new_test_file(attempt):
    cwd, outdir = attempt
    fix(cwd)
    (cwd / "tests/test_weight_zero.py").write_text("from pathlib import Path\n\nimport pytest\n" + NEW_TEST)
    result = grade(cwd, outdir)
    assert result["accepted"], result
    assert result["new_tests"] == ["tests/test_weight_zero.py::test_zero_weight_is_rejected"]


def test_an_uncollectable_test_file_adds_no_tests(attempt):
    cwd, outdir = attempt
    fix(cwd)
    with (cwd / TEST_FILE).open("a") as stream:
        stream.write(NEW_TEST + "\ndef broken(:\n")
    result = grade(cwd, outdir)
    assert (result["accepted"], result["new_tests"]) == (False, [])


def test_regrade_rebuilds_the_attempt_from_its_recorded_patch(attempt, tmp_path, monkeypatch):
    cwd, _ = attempt
    fix(cwd)
    (cwd / "tests/test_weight_zero.py").write_text("from pathlib import Path\n\nimport pytest\n" + NEW_TEST)
    condition = tmp_path / "results" / "r" / "rep1" / "c2"
    (condition / "attempts" / "m1-weight-zero").mkdir(parents=True)
    (condition / "attempts" / "m1-weight-zero" / "patch.diff").write_text(lab.patch_text(cwd))
    task = next(t for t in lab.tasks_manifest() if t["id"] == "m1-weight-zero")
    lab.write_json(condition / "results.json", {
        "tasks": 1, "accepted": 0, "batch_elapsed_seconds": 1800, "verified_tasks_per_hour": 0,
        "attempts": {"m1-weight-zero": {"task": task, "pi": {"final_text": ""}}},
        "evaluations": {"m1-weight-zero": {"accepted": False}}})
    monkeypatch.setattr(lab, "RESULTS", tmp_path / "results")
    monkeypatch.setattr(lab, "WORK", tmp_path / "work-root")
    assert lab.cmd_regrade(lab.build_parser().parse_args(["regrade", "r"])) == 0
    summary = lab.read_json(condition / "results.json")
    assert (summary["accepted"], summary["verified_tasks_per_hour"]) == (1, 2.0)
    assert summary["evaluations"]["m1-weight-zero"]["new_tests"] == ["tests/test_weight_zero.py::test_zero_weight_is_rejected"]
