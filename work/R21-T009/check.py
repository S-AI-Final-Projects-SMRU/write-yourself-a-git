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
        repo = tmp_path / "log_repo"
        outside = tmp_path / "outside_dir"
        repo.mkdir()
        outside.mkdir()

        isolated_env = os.environ.copy()
        isolated_env["GIT_CONFIG_NOSYSTEM"] = "1"
        isolated_env["HOME"] = str(tmp_path / "fake_home")
        Path(isolated_env["HOME"]).mkdir(exist_ok=True)

        subprocess.run(["git", "init"], cwd=repo, env=isolated_env, check=True, capture_output=True)
        subprocess.run(["git", "config", "--local", "user.name", "Log Tester"], cwd=repo, env=isolated_env, check=True)
        subprocess.run(["git", "config", "--local", "user.email", "log@example.com"], cwd=repo, env=isolated_env, check=True)

        notes_file = repo / "notes.txt"
        spaced_file = repo / "spaced log entry.txt"
        notes_file.write_text("alpha\n", encoding="utf-8")
        spaced_file.write_text("log space v1\n", encoding="utf-8")

        subprocess.run(["git", "add", "notes.txt", "spaced log entry.txt"], cwd=repo, env=isolated_env, check=True)
        subprocess.run(["git", "commit", "-m", "base commit for log"], cwd=repo, env=isolated_env, check=True, capture_output=True)

        # One staged change and one unstaged change
        notes_file.write_text("alpha\nstaged line\n", encoding="utf-8")
        subprocess.run(["git", "add", "notes.txt"], cwd=repo, env=isolated_env, check=True)
        spaced_file.write_text("log space unstaged line\n", encoding="utf-8")

        before_head = run_cmd(["git", "rev-parse", "HEAD"], repo, env=isolated_env)
        before_index = run_cmd(["git", "ls-files", "--stage"], repo, env=isolated_env)
        git_log_oneline = run_cmd(["git", "log", "--oneline"], repo, env=isolated_env)

        wyag_log = run_cmd([str(wyag_bin), "log"], repo, env=isolated_env)
        outside_fail = run_cmd([str(wyag_bin), "log"], outside, env=isolated_env)
        bad_commit_fail = run_cmd([str(wyag_bin), "log", "nonexistent_ref_xyz"], repo, env=isolated_env)

        after_head = run_cmd(["git", "rev-parse", "HEAD"], repo, env=isolated_env)
        after_index = run_cmd(["git", "ls-files", "--stage"], repo, env=isolated_env)

        head_sha = before_head["stdout"].strip()
        failures = []
        if wyag_log["returncode"] != 0:
            failures.append(f"Expected wyag log exit 0, got {wyag_log['returncode']}")
        if "digraph wyaglog{" not in wyag_log["stdout"] or head_sha[:7] not in wyag_log["stdout"]:
            failures.append("Expected wyag log Graphviz output with commit short hash")
        if outside_fail["returncode"] == 0:
            failures.append("Expected non-zero exit when running wyag log outside a repository")
        if bad_commit_fail["returncode"] == 0:
            failures.append("Expected non-zero exit when running wyag log on unknown commit")
        if before_head["stdout"] != after_head["stdout"] or before_index["stdout"] != after_index["stdout"]:
            failures.append("Expected HEAD and index state to remain unchanged after wyag log")

        report = {
            "tools": tools,
            "inputs": {
                "notes_txt": "alpha\\nstaged line\\n (staged)",
                "spaced_file": "spaced log entry.txt (unstaged)",
                "log_args": [str(wyag_bin), "log"],
                "outside_repo_args": [str(wyag_bin), "log"],
                "bad_commit_args": [str(wyag_bin), "log", "nonexistent_ref_xyz"],
            },
            "expected": {
                "log_returncode": 0,
                "includes_head_short_sha": head_sha[:7],
                "outside_repo_nonzero": True,
                "bad_commit_nonzero": True,
                "state_unchanged": True,
            },
            "actual": {
                "before_head": head_sha,
                "before_index": before_index["stdout"],
                "git_log_oneline": git_log_oneline["stdout"],
                "wyag_log": wyag_log,
                "outside_repo_check": outside_fail,
                "bad_commit_check": bad_commit_fail,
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

        print("ALL R21-T009 CHECKS PASSED")
        sys.exit(0)


if __name__ == "__main__":
    main()
