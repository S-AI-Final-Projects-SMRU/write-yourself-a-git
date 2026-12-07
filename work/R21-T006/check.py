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
        init_target = tmp_path / "fresh_init_repo"
        repo = tmp_path / "tracked_repo"
        blocking_file = tmp_path / "not_a_directory.txt"
        repo.mkdir()
        blocking_file.write_text("file blocking mkdir\n", encoding="utf-8")

        isolated_env = os.environ.copy()
        isolated_env["GIT_CONFIG_NOSYSTEM"] = "1"
        isolated_env["HOME"] = str(tmp_path / "fake_home")
        Path(isolated_env["HOME"]).mkdir(exist_ok=True)

        subprocess.run(["git", "init"], cwd=repo, env=isolated_env, check=True, capture_output=True)
        subprocess.run(["git", "config", "--local", "user.name", "Init Tester"], cwd=repo, env=isolated_env, check=True)
        subprocess.run(["git", "config", "--local", "user.email", "init@example.com"], cwd=repo, env=isolated_env, check=True)

        notes_file = repo / "notes.txt"
        spaced_file = repo / "spaced init note.txt"
        notes_file.write_text("alpha\n", encoding="utf-8")
        spaced_file.write_text("init space content\n", encoding="utf-8")

        subprocess.run(["git", "add", "notes.txt", "spaced init note.txt"], cwd=repo, env=isolated_env, check=True)
        subprocess.run(["git", "commit", "-m", "base commit"], cwd=repo, env=isolated_env, check=True, capture_output=True)

        # One staged change and one unstaged change
        notes_file.write_text("alpha\nstaged note\n", encoding="utf-8")
        subprocess.run(["git", "add", "notes.txt"], cwd=repo, env=isolated_env, check=True)
        spaced_file.write_text("init space unstaged edit\n", encoding="utf-8")

        before_index = run_cmd(["git", "ls-files", "--stage"], repo, env=isolated_env)
        before_head = run_cmd(["git", "rev-parse", "HEAD"], repo, env=isolated_env)

        init_ok = run_cmd([str(wyag_bin), "init", str(init_target)], tmp_path, env=isolated_env)
        invalid_init = run_cmd(
            [str(wyag_bin), "init", str(blocking_file / "subrepo")],
            tmp_path,
            env=isolated_env,
        )

        after_index = run_cmd(["git", "ls-files", "--stage"], repo, env=isolated_env)
        after_head = run_cmd(["git", "rev-parse", "HEAD"], repo, env=isolated_env)

        failures = []
        if init_ok["returncode"] != 0:
            failures.append(f"Expected wyag init exit 0, got {init_ok['returncode']}")
        if not (init_target / ".git" / "HEAD").is_file():
            failures.append("Expected initialized repository to create .git/HEAD")
        if invalid_init["returncode"] == 0:
            failures.append("Expected wyag init under a regular file to fail with non-zero exit")
        if before_index["stdout"] != after_index["stdout"] or before_head["stdout"] != after_head["stdout"]:
            failures.append("Expected tracked repository index and HEAD to remain untouched")

        report = {
            "tools": tools,
            "inputs": {
                "init_target": str(init_target),
                "notes_txt": "alpha\\nstaged note\\n (staged)",
                "spaced_file": "spaced init note.txt (unstaged)",
                "init_args": [str(wyag_bin), "init", str(init_target)],
                "invalid_init_args": [str(wyag_bin), "init", str(blocking_file / "subrepo")],
            },
            "expected": {
                "init_returncode": 0,
                "git_dir_created": True,
                "invalid_init_nonzero": True,
                "tracked_repo_unchanged": True,
            },
            "actual": {
                "before_head": before_head["stdout"].strip(),
                "before_index": before_index["stdout"],
                "wyag_init": init_ok,
                "git_dir_exists": (init_target / ".git").is_dir(),
                "invalid_init": invalid_init,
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

        print("ALL R21-T006 CHECKS PASSED")
        sys.exit(0)


if __name__ == "__main__":
    main()
