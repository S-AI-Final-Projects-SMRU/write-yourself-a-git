import json
import subprocess
import sys
import tempfile
from pathlib import Path


def run_cmd(cmd, cwd):
    proc = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True)
    return {
        "cmd": cmd,
        "returncode": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
    }


def main():
    repo_root = Path(__file__).resolve().parents[2]
    wyag_bin = repo_root / "wyag"
    out_dir = Path(__file__).resolve().parent

    tools = {
        "python3": run_cmd(["python3", "--version"], repo_root)["stdout"].strip(),
        "git": run_cmd(["git", "--version"], repo_root)["stdout"].strip(),
        "make": run_cmd(["make", "--version"], repo_root)["stdout"].splitlines()[0]
        if run_cmd(["make", "--version"], repo_root)["stdout"]
        else "",
        "emacs": run_cmd(["emacs", "--version"], repo_root)["stdout"].splitlines()[0]
        if run_cmd(["emacs", "--version"], repo_root)["stdout"]
        else "",
    }

    failures = []
    cases_run = 0

    # 1. Run native test suite (wyag-tests.sh)
    native_tests = run_cmd(["./wyag-tests.sh"], repo_root)
    cases_run += 1
    if native_tests["returncode"] != 0:
        failures.append(
            f"Native tests (./wyag-tests.sh) failed with exit {native_tests['returncode']}: {native_tests['stderr']}"
        )

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        ref_repo = tmp_path / "git_ref"
        test_repo = tmp_path / "wyag_test"
        outside_file = tmp_path / "outside.txt"
        outside_file.write_text("outside\n", encoding="utf-8")

        for r in (ref_repo, test_repo):
            r.mkdir()
            subprocess.run(["git", "init"], cwd=r, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.name", "Test User"], cwd=r, check=True)
            subprocess.run(
                ["git", "config", "user.email", "test@example.com"], cwd=r, check=True
            )
            (r / "notes.txt").write_text("alpha\n", encoding="utf-8")
            (r / "spaced file.txt").write_text("beta\n", encoding="utf-8")
            subprocess.run(["git", "add", "notes.txt"], cwd=r, check=True)
            subprocess.run(["git", "commit", "-m", "init"], cwd=r, check=True, capture_output=True)

            # One staged change and one unstaged change
            (r / "notes.txt").write_text("alpha\nstaged change\n", encoding="utf-8")
            (r / "spaced file.txt").write_text("beta\nunstaged change\n", encoding="utf-8")
            subprocess.run(["git", "add", "notes.txt"], cwd=r, check=True)

        # 2. Success case: stage file with a space in its name
        ref_stage_before = run_cmd(["git", "ls-files", "--stage"], ref_repo)
        wyag_stage_before = run_cmd(["git", "ls-files", "--stage"], test_repo)

        ref_add = run_cmd(["git", "add", "spaced file.txt"], ref_repo)
        wyag_add = run_cmd([str(wyag_bin), "add", "spaced file.txt"], test_repo)
        cases_run += 1

        ref_stage_after = run_cmd(["git", "ls-files", "--stage"], ref_repo)
        wyag_stage_after = run_cmd(["git", "ls-files", "--stage"], test_repo)
        ref_status_after = run_cmd(["git", "status", "--porcelain"], ref_repo)
        wyag_status_after = run_cmd(["git", "status", "--porcelain"], test_repo)

        # Assert exit status, output, and repository index state separately
        if wyag_add["returncode"] != 0:
            failures.append(f"Expected exit 0 for valid add, got {wyag_add['returncode']}")
        if wyag_add["stdout"] != ref_add["stdout"]:
            failures.append(
                f"Expected stdout {ref_add['stdout']!r} for valid add, got {wyag_add['stdout']!r}"
            )
        if wyag_stage_after["stdout"] != ref_stage_after["stdout"]:
            failures.append(
                f"Index stage mismatch: expected {ref_stage_after['stdout']!r}, got {wyag_stage_after['stdout']!r}"
            )
        if wyag_status_after["stdout"] != ref_status_after["stdout"]:
            failures.append(
                f"Status mismatch: expected {ref_status_after['stdout']!r}, got {wyag_status_after['stdout']!r}"
            )

        # 3. Failure case: missing file must fail with non-zero exit status and keep index unchanged
        missing_check = run_cmd([str(wyag_bin), "add", "does-not-exist.txt"], test_repo)
        wyag_stage_after_missing = run_cmd(["git", "ls-files", "--stage"], test_repo)
        cases_run += 1
        if missing_check["returncode"] == 0:
            failures.append("Expected non-zero exit for missing file, got 0")
        if wyag_stage_after_missing["stdout"] != wyag_stage_after["stdout"]:
            failures.append("Index changed after failed missing-file add")

        # 4. Failure case: path outside worktree must fail with non-zero exit status and keep index unchanged
        outside_check = run_cmd([str(wyag_bin), "add", str(outside_file)], test_repo)
        wyag_stage_after_outside = run_cmd(["git", "ls-files", "--stage"], test_repo)
        cases_run += 1
        if outside_check["returncode"] == 0:
            failures.append("Expected non-zero exit for path outside worktree, got 0")
        if wyag_stage_after_outside["stdout"] != wyag_stage_after["stdout"]:
            failures.append("Index changed after failed outside-worktree add")

        if cases_run == 0:
            failures.append("Zero test cases ran")

        report = {
            "cases_run": cases_run,
            "tools": tools,
            "inputs": {
                "notes.txt": "alpha\\nstaged change\\n (after initial commit of alpha\\n)",
                "spaced file.txt": "beta\\nunstaged change\\n (after initial commit of beta\\n)",
                "success_args": ["./wyag", "add", "spaced file.txt"],
                "missing_args": ["./wyag", "add", "does-not-exist.txt"],
                "outside_args": ["./wyag", "add", "<tmp>/outside.txt"],
            },
            "expected": {
                "native_tests_returncode": 0,
                "success_returncode": 0,
                "success_stdout": ref_add["stdout"],
                "ls_files_stage": ref_stage_after["stdout"],
                "status_porcelain": ref_status_after["stdout"],
                "missing_returncode_nonzero": True,
                "outside_returncode_nonzero": True,
            },
            "actual": {
                "native_tests_returncode": native_tests["returncode"],
                "before_ls_files_stage_wyag": wyag_stage_before["stdout"],
                "before_ls_files_stage_git": ref_stage_before["stdout"],
                "success_add_returncode": wyag_add["returncode"],
                "success_add_stdout": wyag_add["stdout"],
                "after_ls_files_stage_wyag": wyag_stage_after["stdout"],
                "after_ls_files_stage_git": ref_stage_after["stdout"],
                "after_status_wyag": wyag_status_after["stdout"],
                "after_status_git": ref_status_after["stdout"],
                "missing_returncode": missing_check["returncode"],
                "outside_returncode": outside_check["returncode"],
            },
            "failures": failures,
        }

        (out_dir / "versions.json").write_text(json.dumps(tools, indent=2) + "\n", encoding="utf-8")
        (out_dir / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

        if failures:
            print("FAILURES:", *failures, sep="\n - ")
            sys.exit(1)

        print(f"ALL R21-T001 CHECKS PASSED ({cases_run} cases)")
        sys.exit(0)


if __name__ == "__main__":
    main()
