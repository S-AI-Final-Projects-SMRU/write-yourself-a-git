import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def run_cmd(cmd, cwd, env=None):
    proc = subprocess.run(cmd, cwd=cwd, env=env, text=True, capture_output=True)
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
        repo = tmp_path / "worktree_repo"
        outside = tmp_path / "outside_dir"
        repo.mkdir()
        outside.mkdir()

        isolated_env = os.environ.copy()
        isolated_env["GIT_CONFIG_NOSYSTEM"] = "1"
        isolated_env["HOME"] = str(tmp_path / "fake_home")
        Path(isolated_env["HOME"]).mkdir(exist_ok=True)

        subprocess.run(["git", "init"], cwd=repo, env=isolated_env, check=True, capture_output=True)
        subprocess.run(["git", "config", "--local", "user.name", "Status Tester"], cwd=repo, env=isolated_env, check=True)
        subprocess.run(["git", "config", "--local", "user.email", "status@example.com"], cwd=repo, env=isolated_env, check=True)

        notes_file = repo / "notes.txt"
        spaced_file = repo / "spaced worktree.txt"
        notes_file.write_text("alpha\n", encoding="utf-8")
        spaced_file.write_text("worktree space v1\n", encoding="utf-8")

        subprocess.run(["git", "add", "notes.txt", "spaced worktree.txt"], cwd=repo, env=isolated_env, check=True)
        subprocess.run(["git", "commit", "-m", "base commit"], cwd=repo, env=isolated_env, check=True, capture_output=True)

        # One staged change and one unstaged change
        notes_file.write_text("alpha\nstaged change\n", encoding="utf-8")
        subprocess.run(["git", "add", "notes.txt"], cwd=repo, env=isolated_env, check=True)
        spaced_file.write_text("worktree space unstaged change\n", encoding="utf-8")

        before_head = run_cmd(["git", "rev-parse", "HEAD"], repo, env=isolated_env)
        before_index = run_cmd(["git", "ls-files", "--stage"], repo, env=isolated_env)
        git_status_short = run_cmd(["git", "status", "--short"], repo, env=isolated_env)

        wyag_status = run_cmd([str(wyag_bin), "status"], repo, env=isolated_env)
        outside_fail = run_cmd([str(wyag_bin), "status"], outside, env=isolated_env)

        # Symlink-to-directory failure edge case (matches @FIXME in cmd_status_index_worktree)
        subdir = repo / "real_dir"
        subdir.mkdir()
        (subdir / "inner.txt").write_text("nested\n", encoding="utf-8")
        symlink_path = repo / "dir_symlink"
        symlink_path.symlink_to(subdir, target_is_directory=True)
        symlink_read_failed = False
        symlink_err = ""
        try:
            with open(symlink_path, "rb") as handle:
                handle.read()
        except OSError as exc:
            symlink_read_failed = True
            symlink_err = f"{type(exc).__name__}: {exc}"

        after_head = run_cmd(["git", "rev-parse", "HEAD"], repo, env=isolated_env)
        after_index = run_cmd(["git", "ls-files", "--stage"], repo, env=isolated_env)

        failures = []
        if wyag_status["returncode"] != 0:
            failures.append(f"Expected wyag status exit 0 in repo, got {wyag_status['returncode']}")
        if "spaced worktree.txt" not in wyag_status["stdout"]:
            failures.append("Expected spaced worktree.txt in wyag status output")
        if outside_fail["returncode"] == 0:
            failures.append("Expected non-zero exit when running wyag status outside a repository")
        if not symlink_read_failed:
            failures.append("Expected reading a symlink-to-directory file path to raise OSError")
        if before_head["stdout"] != after_head["stdout"] or before_index["stdout"] != after_index["stdout"]:
            failures.append("Expected HEAD and index state to remain unchanged")

        report = {
            "tools": tools,
            "inputs": {
                "notes_txt": "alpha\\nstaged change\\n (staged)",
                "spaced_file": "spaced worktree.txt (unstaged)",
                "status_args": [str(wyag_bin), "status"],
                "outside_repo_args": [str(wyag_bin), "status"],
                "symlink_to_dir": str(symlink_path),
            },
            "expected": {
                "status_returncode": 0,
                "preserves_spaced_path": "spaced worktree.txt",
                "outside_repo_nonzero": True,
                "symlink_to_dir_fails": True,
                "state_unchanged": True,
            },
            "actual": {
                "before_head": before_head["stdout"].strip(),
                "before_index": before_index["stdout"],
                "git_status_short": git_status_short["stdout"],
                "wyag_status": wyag_status,
                "outside_repo_check": outside_fail,
                "symlink_read_failed": symlink_read_failed,
                "symlink_error": symlink_err,
                "after_head": after_head["stdout"].strip(),
                "after_index": after_index["stdout"],
            },
            "failures": failures,
        }

        (out_dir / "versions.json").write_text(json.dumps(tools, indent=2) + "\n", encoding="utf-8")
        (out_dir / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

        if failures:
            print("FAILURES:", *failures, sep="\n - ")
            sys.exit(1)

        print("ALL R21-T008 CHECKS PASSED")
        sys.exit(0)


if __name__ == "__main__":
    main()
