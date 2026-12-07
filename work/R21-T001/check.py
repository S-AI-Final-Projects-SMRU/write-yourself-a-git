import json
import os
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

        # Success case: stage file with a space in its name
        ref_before = run_cmd(["git", "status", "--porcelain"], ref_repo)
        wyag_before = run_cmd(["git", "status", "--porcelain"], test_repo)

        ref_add = run_cmd(["git", "add", "spaced file.txt"], ref_repo)
        wyag_add = run_cmd([str(wyag_bin), "add", "spaced file.txt"], test_repo)

        ref_after = run_cmd(["git", "status", "--porcelain"], ref_repo)
        wyag_after = run_cmd(["git", "status", "--porcelain"], test_repo)

        # Failure/edge case: missing file must fail with non-zero exit status
        missing_check = run_cmd([str(wyag_bin), "add", "does-not-exist.txt"], test_repo)

        # Failure/edge case: path outside worktree must fail with non-zero exit status
        outside_check = run_cmd([str(wyag_bin), "add", str(outside_file)], test_repo)

        failures = []
        if wyag_add["returncode"] != 0:
            failures.append(f"Expected exit 0 for valid add, got {wyag_add['returncode']}")
        if wyag_after["stdout"] != ref_after["stdout"]:
            failures.append(
                f"Index/worktree status mismatch: expected {ref_after['stdout']!r}, got {wyag_after['stdout']!r}"
            )
        if missing_check["returncode"] == 0:
            failures.append("Expected non-zero exit for missing file, got 0")
        if outside_check["returncode"] == 0:
            failures.append("Expected non-zero exit for path outside worktree, got 0")

        report = {
            "tools": tools,
            "inputs": {
                "notes.txt": "alpha\\nstaged change\\n (after initial commit of alpha\\n)",
                "spaced file.txt": "beta\\nunstaged change\\n (after initial commit of beta\\n)",
                "success_args": [str(wyag_bin), "add", "spaced file.txt"],
                "missing_args": [str(wyag_bin), "add", "does-not-exist.txt"],
                "outside_args": [str(wyag_bin), "add", str(outside_file)],
            },
            "expected": {
                "success_returncode": 0,
                "status_porcelain": ref_after["stdout"],
                "missing_returncode_nonzero": True,
                "outside_returncode_nonzero": True,
            },
            "actual": {
                "before_status_wyag": wyag_before["stdout"],
                "before_status_git": ref_before["stdout"],
                "success_add": wyag_add,
                "after_status_wyag": wyag_after["stdout"],
                "after_status_git": ref_after["stdout"],
                "missing_check": missing_check,
                "outside_check": outside_check,
            },
            "failures": failures,
        }

        (out_dir / "versions.json").write_text(json.dumps(tools, indent=2) + "\n", encoding="utf-8")
        (out_dir / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

        if failures:
            print("FAILURES:", *failures, sep="\n - ")
            sys.exit(1)

        print("ALL R21-T001 CHECKS PASSED")
        sys.exit(0)


if __name__ == "__main__":
    main()
