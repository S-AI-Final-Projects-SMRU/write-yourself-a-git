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

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        repo = tmp_path / "demo_repo"
        outside = tmp_path / "outside_dir"
        repo.mkdir()
        outside.mkdir()

        subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo, check=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)

        notes_file = repo / "notes.txt"
        spaced_file = repo / "spaced file name.txt"
        notes_file.write_text("alpha\n", encoding="utf-8")
        spaced_file.write_text("quoted path content\n", encoding="utf-8")

        subprocess.run(["git", "add", "notes.txt", "spaced file name.txt"], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-m", "initial commit with spaces"], cwd=repo, check=True, capture_output=True)

        # Stage an update to the space-containing filename and make an unstaged edit on notes.txt
        spaced_file.write_text("quoted path updated staged\n", encoding="utf-8")
        subprocess.run(["git", "add", "spaced file name.txt"], cwd=repo, check=True)
        notes_file.write_text("alpha\nunstaged line\n", encoding="utf-8")

        before_index = run_cmd(["git", "ls-files", "--stage"], repo)
        before_status = run_cmd(["git", "status", "--porcelain"], repo)

        git_tree = run_cmd(["git", "write-tree"], repo)
        wyag_ls_files = run_cmd([str(wyag_bin), "ls-files"], repo)
        outside_fail = run_cmd([str(wyag_bin), "ls-files"], outside)

        after_index = run_cmd(["git", "ls-files", "--stage"], repo)
        after_status = run_cmd(["git", "status", "--porcelain"], repo)

        failures = []
        if git_tree["returncode"] != 0:
            failures.append(f"Expected git write-tree exit 0, got {git_tree['returncode']}")
        if wyag_ls_files["returncode"] != 0:
            failures.append(f"Expected wyag ls-files exit 0, got {wyag_ls_files['returncode']}")
        if "spaced file name.txt" not in wyag_ls_files["stdout"]:
            failures.append("Expected 'spaced file name.txt' to be preserved in ls-files output")
        if before_index["stdout"] != after_index["stdout"] or before_status["stdout"] != after_status["stdout"]:
            failures.append("Expected index and status state to remain consistent")
        if outside_fail["returncode"] == 0:
            failures.append("Expected non-zero exit outside a Git repository")

        report = {
            "tools": tools,
            "inputs": {
                "notes_txt": "alpha\\nunstaged line\\n",
                "spaced_file": "spaced file name.txt",
                "ls_files_args": [str(wyag_bin), "ls-files"],
                "outside_repo_args": [str(wyag_bin), "ls-files"],
            },
            "expected": {
                "ls_files_returncode": 0,
                "preserves_spaced_path": "spaced file name.txt",
                "git_write_tree_returncode": 0,
                "outside_repo_nonzero": True,
            },
            "actual": {
                "before_index": before_index["stdout"],
                "before_status": before_status["stdout"],
                "git_write_tree": git_tree,
                "wyag_ls_files": wyag_ls_files,
                "after_index": after_index["stdout"],
                "after_status": after_status["stdout"],
                "outside_repo_check": outside_fail,
            },
            "failures": failures,
        }

        (out_dir / "versions.json").write_text(json.dumps(tools, indent=2) + "\n", encoding="utf-8")
        (out_dir / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

        if failures:
            print("FAILURES:", *failures, sep="\n - ")
            sys.exit(1)

        print("ALL R21-T004 CHECKS PASSED")
        sys.exit(0)


if __name__ == "__main__":
    main()
