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


def sanitize_result(res, replacements):
    cleaned = dict(res)
    for key in ("stdout", "stderr"):
        val = cleaned[key]
        for old, new in replacements.items():
            val = val.replace(old, new)
        cleaned[key] = val
    cleaned["cmd"] = [
        replacements.get(part, part) for part in cleaned["cmd"]
    ]
    return cleaned


def parse_wyag_status(stdout):
    staged = []
    unstaged = []
    section = None
    for line in stdout.splitlines():
        if line == "Changes to be committed:":
            section = "staged"
        elif line == "Changes not staged for commit:":
            section = "unstaged"
        elif line == "Untracked files:":
            section = "untracked"
        elif line.startswith("  modified: ") and section in ("staged", "unstaged"):
            path = line[len("  modified: "):]
            if section == "staged":
                staged.append(path)
            else:
                unstaged.append(path)
    return staged, unstaged


def parse_git_status_porcelain(stdout):
    staged = []
    unstaged = []
    for line in stdout.splitlines():
        if len(line) < 4:
            continue
        x, y, path = line[0], line[1], line[3:]
        if path.startswith('"') and path.endswith('"'):
            path = path[1:-1]
        if x == "M":
            staged.append(path)
        if y == "M":
            unstaged.append(path)
    return staged, unstaged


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

    cases_run = 0
    failures = []

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        repo = tmp_path / "status_repo"
        outside = tmp_path / "outside_dir"
        symlink_fixture = tmp_path / "symlink_repo"
        target_dir = tmp_path / "real_dir"
        repo.mkdir()
        outside.mkdir()
        symlink_fixture.mkdir()
        target_dir.mkdir()

        isolated_env = os.environ.copy()
        isolated_env["GIT_CONFIG_NOSYSTEM"] = "1"
        isolated_env["HOME"] = str(tmp_path / "fake_home")
        Path(isolated_env["HOME"]).mkdir(exist_ok=True)

        replacements = {
            str(wyag_bin): "./wyag",
            str(repo_root): ".",
            str(tmp_path.resolve()): "<TMP>",
            str(tmp_path): "<TMP>",
        }

        # Case 1: Repository native test suite (wyag-tests.sh via make test)
        cases_run += 1
        native_test = run_cmd(["make", "test"], repo_root, env=isolated_env)
        if native_test["returncode"] != 0:
            failures.append(f"make test failed with exit {native_test['returncode']}")
        if "R21-T008 focused status check" not in native_test["stdout"]:
            failures.append("Expected 'R21-T008 focused status check' in make test output")

        # Case 2: Valid repo with staged and unstaged changes + spaced filename, compared against git status
        cases_run += 1
        subprocess.run(["git", "init"], cwd=repo, env=isolated_env, check=True, capture_output=True)
        subprocess.run(["git", "config", "--local", "user.name", "Status Tester"], cwd=repo, env=isolated_env, check=True)
        subprocess.run(["git", "config", "--local", "user.email", "status@example.com"], cwd=repo, env=isolated_env, check=True)

        notes_file = repo / "notes.txt"
        spaced_file = repo / "spaced worktree.txt"
        notes_file.write_text("alpha\n", encoding="utf-8")
        spaced_file.write_text("space v1\n", encoding="utf-8")

        subprocess.run(["git", "add", "notes.txt", "spaced worktree.txt"], cwd=repo, env=isolated_env, check=True)
        subprocess.run(["git", "commit", "-m", "base commit"], cwd=repo, env=isolated_env, check=True, capture_output=True)

        notes_file.write_text("alpha\nstaged edit\n", encoding="utf-8")
        subprocess.run(["git", "add", "notes.txt"], cwd=repo, env=isolated_env, check=True)
        spaced_file.write_text("space unstaged edit\n", encoding="utf-8")

        before_head = run_cmd(["git", "rev-parse", "HEAD"], repo, env=isolated_env)
        before_index = run_cmd(["git", "ls-files", "--stage"], repo, env=isolated_env)
        git_status_out = run_cmd(["git", "status", "--short"], repo, env=isolated_env)
        wyag_status_out = run_cmd([str(wyag_bin), "status"], repo, env=isolated_env)

        if git_status_out["returncode"] != 0:
            failures.append(f"Expected git status exit 0, got {git_status_out['returncode']}")
        if wyag_status_out["returncode"] != 0:
            failures.append(f"Expected wyag status exit 0, got {wyag_status_out['returncode']}")

        git_staged, git_unstaged = parse_git_status_porcelain(git_status_out["stdout"])
        wyag_staged, wyag_unstaged = parse_wyag_status(wyag_status_out["stdout"])
        if sorted(wyag_staged) != sorted(git_staged):
            failures.append(f"Staged diff mismatch vs git status: wyag={wyag_staged} git={git_staged}")
        if sorted(wyag_unstaged) != sorted(git_unstaged):
            failures.append(f"Unstaged diff mismatch vs git status: wyag={wyag_unstaged} git={git_unstaged}")
        if wyag_staged != ["notes.txt"] or wyag_unstaged != ["spaced worktree.txt"]:
            failures.append(f"Unexpected status entries: staged={wyag_staged}, unstaged={wyag_unstaged}")

        # Case 3: Running wyag status outside a repository fails non-zero
        cases_run += 1
        outside_fail = run_cmd([str(wyag_bin), "status"], outside, env=isolated_env)
        if outside_fail["returncode"] == 0:
            failures.append("Expected non-zero exit when running wyag status outside a repo")
        if "No git directory." not in outside_fail["stderr"]:
            failures.append("Expected 'No git directory.' error message outside a repo")

        # Case 4: Symlink pointing to a directory on an indexed path fails wyag status
        cases_run += 1
        subprocess.run(["git", "init"], cwd=symlink_fixture, env=isolated_env, check=True, capture_output=True)
        subprocess.run(["git", "config", "--local", "user.name", "Sym Tester"], cwd=symlink_fixture, env=isolated_env, check=True)
        subprocess.run(["git", "config", "--local", "user.email", "sym@example.com"], cwd=symlink_fixture, env=isolated_env, check=True)
        sym_target = symlink_fixture / "target.txt"
        sym_target.write_text("initial\n", encoding="utf-8")
        subprocess.run(["git", "add", "target.txt"], cwd=symlink_fixture, env=isolated_env, check=True)
        subprocess.run(["git", "commit", "-m", "sym base"], cwd=symlink_fixture, env=isolated_env, check=True, capture_output=True)
        sym_target.unlink()
        os.symlink(target_dir, sym_target)
        symlink_fail = run_cmd([str(wyag_bin), "status"], symlink_fixture, env=isolated_env)
        if symlink_fail["returncode"] == 0:
            failures.append("Expected non-zero exit when indexed path is a symlink to a directory")
        if "IsADirectoryError" not in symlink_fail["stderr"]:
            failures.append("Expected IsADirectoryError when indexed path is a symlink to a directory")

        after_head = run_cmd(["git", "rev-parse", "HEAD"], repo, env=isolated_env)
        after_index = run_cmd(["git", "ls-files", "--stage"], repo, env=isolated_env)
        if before_head["stdout"] != after_head["stdout"] or before_index["stdout"] != after_index["stdout"]:
            failures.append("Expected HEAD and index to remain unchanged")

        if cases_run <= 0:
            failures.append("Zero test cases ran")

        report = {
            "cases_run": cases_run,
            "tools": tools,
            "comparison": {
                "git_status_short": git_status_out["stdout"],
                "wyag_status_stdout": wyag_status_out["stdout"],
                "git_staged": git_staged,
                "wyag_staged": wyag_staged,
                "git_unstaged": git_unstaged,
                "wyag_unstaged": wyag_unstaged,
                "matches_git_status": (
                    sorted(wyag_staged) == sorted(git_staged)
                    and sorted(wyag_unstaged) == sorted(git_unstaged)
                ),
            },
            "checks": {
                "native_make_test": {
                    "cmd": native_test["cmd"],
                    "returncode": native_test["returncode"],
                    "focused_test_recorded": "R21-T008 focused status check" in native_test["stdout"],
                },
                "wyag_status": sanitize_result(wyag_status_out, replacements),
                "outside_repo_fail": sanitize_result(outside_fail, replacements),
                "symlink_to_dir_fail": sanitize_result(symlink_fail, replacements),
            },
            "state_unchanged": (
                before_head["stdout"] == after_head["stdout"]
                and before_index["stdout"] == after_index["stdout"]
            ),
            "failures": failures,
        }

        (out_dir / "versions.json").write_text(json.dumps(tools, indent=2) + "\n", encoding="utf-8")
        (out_dir / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

        if failures:
            print("FAILURES:", *failures, sep="\n - ")
            sys.exit(1)

        print(f"ALL R21-T008 CHECKS PASSED ({cases_run} cases)")
        sys.exit(0)


if __name__ == "__main__":
    main()
