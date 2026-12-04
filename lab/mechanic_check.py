#!/usr/bin/env python3
import sys
from pathlib import Path

def main(task_id: str, root: str) -> int:
    cwd = Path(root)
    sys.path.insert(0, str(cwd / "src"))
    import pytest
    from pytest_parallel.scheduling import FileUnit, Unit, assign_units, merge_units, validate_group_names, validate_weight
    if task_id == "m1-weight-zero":
        for bad in (0, 0.0, -1, float("nan"), float("inf")):
            try:
                validate_weight(bad, Path("x.py"))
            except pytest.UsageError:
                pass
            else:
                print(f"FAIL weight {bad!r} accepted")
                return 1
        print("OK positive and invalid weights correct" if validate_weight(1, Path("x.py")) == 1.0 else "FAIL positive weight rejected")
        return 0 if validate_weight(1, Path("x.py")) == 1.0 else 1
    if task_id == "m2-lpt-order":
        class Item:
            location = ("x", 0, "")
            def __init__(self, nodeid): self.nodeid = nodeid
        units = [Unit((Path(f"{i}.py"),), [Item(f"{i}.py::t")], weight, (), i) for i, weight in enumerate((1.0, 10.0, 5.0))]
        buckets = assign_units(units, 2, balance="count")
        got = [[u.weight for u in bucket] for bucket in buckets]
        ok = got == [[10.0], [1.0, 5.0]]
        print(("OK LPT assignment correct" if ok else f"FAIL bad buckets {got}"))
        return 0 if ok else 1
    if task_id == "m3-group-merge":
        files = [FileUnit(Path("a.py"), "a.py", groups={"a"}, weight=1, ordinal=0), FileUnit(Path("b.py"), "b.py", groups={"a", "b"}, weight=1, ordinal=1), FileUnit(Path("c.py"), "c.py", groups={"b"}, weight=1, ordinal=2)]
        units = merge_units(files)
        ok = len(units) == 1 and tuple(sorted(units[0].groups)) == ("a", "b")
        print(("OK transitive merge correct" if ok else f"FAIL bad merged units {units}"))
        return 0 if ok else 1
    if task_id == "m4-group-whitespace":
        try:
            validate_group_names(["  \t  "], Path("x.py"), "pytest_parallel_file_groups")
        except pytest.UsageError:
            pass
        else:
            print("FAIL whitespace-only group accepted")
            return 1
        ok = validate_group_names([" db "], Path("x.py"), "pytest_parallel_file_groups") == ["db"]
        print(("OK whitespace rejection and stripping correct" if ok else "FAIL valid spaced name not stripped"))
        return 0 if ok else 1
    print("FAIL unknown task")
    return 2

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1], sys.argv[2]))
