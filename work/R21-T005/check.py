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
        repo = tmp_path / "isolated_repo"
        stub_bin_dir = tmp_path / "stub_bin"
        outside = tmp_path / "outside_dir"
        repo.mkdir()
        stub_bin_dir.mkdir()
        outside.mkdir()

        # Create a stubbed external helper command inside isolated PATH
        stub_helper = stub_bin_dir / "stub_git_probe"
        stub_helper.write_text("#!/bin/sh\necho 'stubbed-ok'\n", encoding="utf-8")
        stub_helper.chmod(0o755)

        isolated_env = os.environ.copy()
        isolated_env["PATH"] = f"{stub_bin_dir}:{isolated_env.get('PATH', '')}"
        isolated_env["GIT_CONFIG_NOSYSTEM"] = "1"
        isolated_env["HOME"] = str(tmp_path / "fake_home")
        Path(isolated_env["HOME"]).mkdir(exist_ok=True)

        subprocess.run(["git", "init"], cwd=repo, env=isolated_env, check=True, capture_output=True)
        subprocess.run(["git", "config", "--local", "user.name", "Isolated Tester"], cwd=repo, env=isolated_env, check=True)
        subprocess.run(["git", "config", "--local", "user.email", "isolated@example.com"], cwd=repo, env=isolated_env, check=True)

        notes_file = repo / "notes.txt"
        spaced_file = repo / "spaced notes.txt"
        notes_file.write_text("alpha\n", encoding="utf-8")
        spaced_file.write_text("space file v1\n", encoding="utf-8")

        subprocess.run(["git", "add", "notes.txt", "spaced notes.txt"], cwd=repo, env=isolated_env, check=True)
        subprocess.run(["git", "commit", "-m", "initial commit"], cwd=repo, env=isolated_env, check=True, capture_output=True)

        # One staged change and one unstaged change
        notes_file.write_text("alpha\nstaged change\n", encoding="utf-8")
        subprocess.run(["git", "add", "notes.txt"], cwd=repo, env=isolated_env, check=True)
        spaced_file.write_text("space file unstaged edit\n", encoding="utf-8")

        before_tree = run_cmd(["git", "rev-parse", "HEAD^{tree}"], repo, env=isolated_env)
        before_index = run_cmd(["git", "ls-files", "--stage"], repo, env=isolated_env)
        before_refs = run_cmd(["git", "show-ref"], repo, env=isolated_env)

        stub_check = run_cmd(["stub_git_probe"], repo, env=isolated_env)
        wyag_status = run_cmd([str(wyag_bin), "status"], repo, env=isolated_env)
        missing_dep_check = run_cmd([str(wyag_bin), "status"], outside, env=isolated_env)

        after_tree = run_cmd(["git", "rev-parse", "HEAD^{tree}"], repo, env=isolated_env)
        after_index = run_cmd(["git", "ls-files", "--stage"], repo, env=isolated_env)
        after_refs = run_cmd(["git", "show-ref"], repo, env=isolated_env)

        failures = []
        if stub_check["returncode"] != 0 or stub_check["stdout"].strip() != "stubbed-ok":
            failures.append("Expected stubbed external command in isolated PATH to succeed")
        if wyag_status["returncode"] != 0:
            failures.append(f"Expected wyag status exit 0, got {wyag_status['returncode']}")
        if "spaced notes.txt" not in wyag_status["stdout"]:
            failures.append("Expected spaced filename 'spaced notes.txt' in wyag status output")
        if before_tree["stdout"] != after_tree["stdout"] or before_refs["stdout"] != after_refs["stdout"]:
            failures.append("Expected HEAD tree and refs to remain unchanged")
        if missing_dep_check["returncode"] == 0:
            failures.append("Expected non-zero exit when running outside a Git repository / missing repo")

        report = {
            "tools": tools,
            "inputs": {
                "notes_txt": "alpha\\nstaged change\\n (staged)",
                "spaced_file": "spaced notes.txt (unstaged)",
                "stub_command": ["stub_git_probe"],
                "wyag_args": [str(wyag_bin), "status"],
                "missing_repo_args": [str(wyag_bin), "status"],
            },
            "expected": {
                "stub_returncode": 0,
                "wyag_returncode": 0,
                "preserves_spaced_name": "spaced notes.txt",
                "state_unchanged": True,
                "missing_repo_nonzero": True,
            },
            "actual": {
                "before_tree": before_tree["stdout"].strip(),
                "before_refs": before_refs["stdout"],
                "before_index": before_index["stdout"],
                "stub_check": stub_check,
                "wyag_status": wyag_status,
                "after_tree": after_tree["stdout"].strip(),
                "after_refs": after_refs["stdout"],
                "after_index": after_index["stdout"],
                "missing_repo_check": missing_dep_check,
            },
            "failures": failures,
        }

        (out_dir / "versions.json").write_text(json.dumps(tools, indent=2) + "\n", encoding="utf-8")
        (out_dir / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

        if failures:
            print("FAILURES:", *failures, sep="\n - ")
            sys.exit(1)

        print("ALL R21-T005 CHECKS PASSED")
        sys.exit(0)


if __name__ == "__main__":
    main()
