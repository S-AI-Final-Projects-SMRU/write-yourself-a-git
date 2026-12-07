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


def snapshot_state(repo):
    refs = run_cmd(["git", "show-ref"], repo)["stdout"]
    ls_files = run_cmd(["git", "ls-files", "--stage"], repo)["stdout"]
    status = run_cmd(["git", "status", "--porcelain"], repo)["stdout"]
    notes_content = (repo / "notes.txt").read_text(encoding="utf-8")
    spaced_content = (repo / "spaced note.txt").read_text(encoding="utf-8")
    return {
        "refs": refs,
        "index_stage": ls_files,
        "status_porcelain": status,
        "notes_txt": notes_content,
        "spaced_note_txt": spaced_content,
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
        repo = tmp_path / "demo_repo"
        outside = tmp_path / "outside_dir"
        repo.mkdir()
        outside.mkdir()

        subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo, check=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)

        (repo / "notes.txt").write_text("alpha\n", encoding="utf-8")
        (repo / "spaced note.txt").write_text("beta initial\n", encoding="utf-8")
        subprocess.run(["git", "add", "notes.txt", "spaced note.txt"], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-m", "initial commit"], cwd=repo, check=True, capture_output=True)

        # Create one staged change and one unstaged change
        (repo / "notes.txt").write_text("alpha\nstaged line\n", encoding="utf-8")
        subprocess.run(["git", "add", "notes.txt"], cwd=repo, check=True)
        (repo / "spaced note.txt").write_text("beta unstaged edit\n", encoding="utf-8")

        before_state = snapshot_state(repo)
        git_show_ref = run_cmd(["git", "show-ref"], repo)
        wyag_show_ref = run_cmd([str(wyag_bin), "show-ref"], repo)
        after_state = snapshot_state(repo)
        outside_fail = run_cmd([str(wyag_bin), "show-ref"], outside)

        failures = []
        if wyag_show_ref["returncode"] != 0:
            failures.append(f"Expected exit 0 for wyag show-ref, got {wyag_show_ref['returncode']}")
        if not wyag_show_ref["stdout"].strip():
            failures.append("Expected non-empty ref output from wyag show-ref")
        if before_state != after_state:
            failures.append("Expected repository refs, index, and worktree state to remain unchanged after show-ref")
        if outside_fail["returncode"] == 0:
            failures.append("Expected non-zero exit when running show-ref outside a Git repository")

        report = {
            "tools": tools,
            "inputs": {
                "success_args": [str(wyag_bin), "show-ref"],
                "outside_repo_args": [str(wyag_bin), "show-ref"],
                "files": {
                    "notes.txt": "alpha\\nstaged line\\n (staged)",
                    "spaced note.txt": "beta unstaged edit\\n (unstaged)",
                },
            },
            "expected": {
                "returncode": 0,
                "git_show_ref_stdout": git_show_ref["stdout"],
                "state_unchanged": True,
                "outside_repo_nonzero": True,
            },
            "actual": {
                "before_state": before_state,
                "wyag_show_ref": wyag_show_ref,
                "after_state": after_state,
                "outside_repo_check": outside_fail,
            },
            "failures": failures,
        }

        (out_dir / "versions.json").write_text(json.dumps(tools, indent=2) + "\n", encoding="utf-8")
        (out_dir / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

        if failures:
            print("FAILURES:", *failures, sep="\n - ")
            sys.exit(1)

        print("ALL R21-T003 CHECKS PASSED")
        sys.exit(0)


if __name__ == "__main__":
    main()
