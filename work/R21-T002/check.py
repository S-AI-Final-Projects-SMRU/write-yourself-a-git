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
        repo = Path(tmp) / "demo_repo"
        repo.mkdir()
        subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo, check=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)

        sub = repo / "nested"
        sub.mkdir()
        (repo / "root.txt").write_text("root\n", encoding="utf-8")
        (sub / "child.txt").write_text("child\n", encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-m", "initial tree"], cwd=repo, check=True, capture_output=True)

        tree_sha = run_cmd(["git", "rev-parse", "HEAD^{tree}"], repo)["stdout"].strip()
        git_nonrec = run_cmd(["git", "ls-tree", tree_sha], repo)
        git_rec = run_cmd(["git", "ls-tree", "-r", tree_sha], repo)

        wyag_nonrec = run_cmd([str(wyag_bin), "ls-tree", tree_sha], repo)
        wyag_rec = run_cmd([str(wyag_bin), "ls-tree", "-r", tree_sha], repo)
        missing_arg = run_cmd([str(wyag_bin), "ls-tree"], repo)
        invalid_tree = run_cmd([str(wyag_bin), "ls-tree", "0" * 40], repo)

        failures = []
        if wyag_nonrec["returncode"] != 0:
            failures.append(f"Expected exit 0 for ls-tree, got {wyag_nonrec['returncode']}")
        if wyag_rec["returncode"] != 0:
            failures.append(f"Expected exit 0 for ls-tree -r, got {wyag_rec['returncode']}")
        if not wyag_nonrec["stdout"].strip() or not wyag_rec["stdout"].strip():
            failures.append("Expected non-empty tree listing output")
        if missing_arg["returncode"] == 0:
            failures.append("Expected non-zero exit when tree argument is omitted")
        if invalid_tree["returncode"] == 0:
            failures.append("Expected non-zero exit for invalid/nonexistent tree reference")

        report = {
            "tools": tools,
            "inputs": {
                "tree_sha": tree_sha,
                "non_recursive_args": [str(wyag_bin), "ls-tree", tree_sha],
                "recursive_args": [str(wyag_bin), "ls-tree", "-r", tree_sha],
                "missing_tree_args": [str(wyag_bin), "ls-tree"],
                "invalid_tree_args": [str(wyag_bin), "ls-tree", "0" * 40],
            },
            "expected": {
                "non_recursive_returncode": 0,
                "recursive_returncode": 0,
                "git_non_recursive_stdout": git_nonrec["stdout"],
                "git_recursive_stdout": git_rec["stdout"],
                "missing_tree_nonzero": True,
                "invalid_tree_nonzero": True,
            },
            "actual": {
                "wyag_non_recursive": wyag_nonrec,
                "wyag_recursive": wyag_rec,
                "missing_tree": missing_arg,
                "invalid_tree": invalid_tree,
            },
            "failures": failures,
        }

        (out_dir / "versions.json").write_text(json.dumps(tools, indent=2) + "\n", encoding="utf-8")
        (out_dir / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

        if failures:
            print("FAILURES:", *failures, sep="\n - ")
            sys.exit(1)

        print("ALL R21-T002 CHECKS PASSED")
        sys.exit(0)


if __name__ == "__main__":
    main()
