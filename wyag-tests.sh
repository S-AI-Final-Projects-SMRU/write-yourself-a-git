#!/usr/bin/env bash

REPO_DIR="$(pwd)"
set -e

function step() {
    pos=$(caller)
    echo $pos $@
}

wyag=$(realpath ./wyag)

testdir=/tmp/wyag-tests
if [[ -e $testdir ]]; then
    rm -rf $testdir/*
else
    mkdir $testdir
fi
cd $testdir
step "working on $(pwd)"

step Create repos
"$wyag" init left
git init right > /dev/null

step status
cd left
git status > /dev/null
cd ../right
git status > /dev/null
cd ..

step hash-object
echo "Don't read me" > README
"$wyag" hash-object README > hash1
git hash-object README > hash2
cmp --quiet hash1 hash2

step hash-object -w
cd left
"$wyag" hash-object -w ../README > /dev/null
cd ../right
git hash-object -w ../README > /dev/null
cd ..
ls left/.git/objects/b1/7df541639ec7814a9ad274e177d9f8da1eb951 > /dev/null
ls right/.git/objects/b1/7df541639ec7814a9ad274e177d9f8da1eb951 > /dev/null

step cat-file
cd left
"$wyag" cat-file blob b17d > ../file1
cd ../right
git cat-file blob b17d > ../file2
cd ..
cmp file1 file2

step cat-file with long hash
cd left
"$wyag" cat-file blob b17df541639ec7814a9ad274e177d9f8da1eb951 > ../file1
cd ../right
git cat-file blob b17df541639ec7814a9ad274e177d9f8da1eb951 > ../file2
cd ..
cmp file1 file2

step "Create commit (git only, nothing is tested)" #@FIXME Add wyag commit
cd left
echo "Aleph" > hebraic-letter.txt
git add hebraic-letter.txt
GIT_AUTHOR_DATE="2010-01-01 01:02:03 +0100" \
               GIT_AUTHOR_NAME="wyag-tests.sh" \
               GIT_AUTHOR_EMAIL="wyag@example.com" \
               GIT_COMMITTER_DATE="2010-01-01 01:02:03 +0100" \
               GIT_COMMITTER_NAME="wyag-tests.sh" \
               GIT_COMMITTER_EMAIL="wyag@example.com" \
               git commit --no-gpg-sign -m "Initial commit" > /dev/null
cd ../right
echo "Aleph" > hebraic-letter.txt
git add hebraic-letter.txt
GIT_AUTHOR_DATE="2010-01-01 01:02:03 +0100" \
               GIT_AUTHOR_NAME="wyag-tests.sh" \
               GIT_AUTHOR_EMAIL="wyag@example.com" \
               GIT_COMMITTER_DATE="2010-01-01 01:02:03 +0100" \
               GIT_COMMITTER_NAME="wyag-tests.sh" \
               GIT_COMMITTER_EMAIL="wyag@example.com" \
               git commit --no-gpg-sign -m "Initial commit" > /dev/null

cd ..

step cat-file on commit object without indirection
cd left
"$wyag" cat-file commit HEAD > ../file1
cd ../right
git cat-file commit HEAD > ../file2
cd ..
cmp file1 file2

step cat-file on tree object redirected from commit
cd left
"$wyag" cat-file tree HEAD > ../file1
cd ../right
git cat-file tree HEAD > ../file2
cd ..
cmp file1 file2

step "Add some directories and commits (git only, nothing is tested)" #@FIXME Add wyag commit
cd left
mkdir a
echo "Alpha" > a/greek_letters
mkdir b
echo "Hamza" > a/arabic_letters
git add a/*
GIT_AUTHOR_DATE="2010-01-01 01:02:03 +0100" \
               GIT_AUTHOR_NAME="wyag-tests.sh" \
               GIT_AUTHOR_EMAIL="wyag@example.com" \
               GIT_COMMITTER_DATE="2010-01-01 01:02:03 +0100" \
               GIT_COMMITTER_NAME="wyag-tests.sh" \
               GIT_COMMITTER_EMAIL="wyag@example.com" \
               git commit --no-gpg-sign -m "Commit 2" > /dev/null
cd ../right
mkdir a
echo "Alpha" > a/greek_letters
mkdir b
echo "Hamza" > a/arabic_letters
git add a/*
GIT_AUTHOR_DATE="2010-01-01 01:02:03 +0100" \
               GIT_AUTHOR_NAME="wyag-tests.sh" \
               GIT_AUTHOR_EMAIL="wyag@example.com" \
               GIT_COMMITTER_DATE="2010-01-01 01:02:03 +0100" \
               GIT_COMMITTER_NAME="wyag-tests.sh" \
               GIT_COMMITTER_EMAIL="wyag@example.com" \
               git commit --no-gpg-sign -m "Commit 2" > /dev/null
cd ..

step ls-tree
cd left
"$wyag" ls-tree HEAD > ../file1
cd ../right
git ls-tree HEAD > ../file2
cd ..
cmp file1 file2

step checkout
# Git and Wyag syntax are different here
cd left
"$wyag" checkout HEAD ../temp1
mkdir ../temp2
cd  ../temp2
git --git-dir=../right/.git checkout .
cd ..
diff -r temp1 temp2
rm -rf temp1 temp2

step rev-parse
cd left
"$wyag" rev-parse HEAD  > ../file1
"$wyag" rev-parse 75ee4 >> ../file1
"$wyag" rev-parse 8a617  >> ../file1
#@FIXME Tags missing, branches missing, remotes missing
cd ../right
git rev-parse HEAD   > ../file2
git rev-parse 75ee4 >> ../file2
git rev-parse 8a617  >> ../file2
cd ..
cmp file1 file2

step "ls-files "
cd left
"$wyag" ls-files > ../file1
cd ../right
git ls-files > ../file2
cd ..
cmp file1 file2

gitignore_prepare() {
    mkdir -p a/b/c/
    echo "!*.txt" > a/b/c/.gitignore
    echo "*.txt" > a/b/.gitignore
    echo "*.org" > a/.gitignore
    git add -A
}

step "gitignore"
cd left
gitignore_prepare
"$wyag" check-ignore a/b/c/hello.txt > ../file1
"$wyag" check-ignore a/b/hello.txt >> ../file1
"$wyag" check-ignore a/hello.org >> ../file1
"$wyag" check-ignore hello.org >> ../file1
cd ../right
set +e # git will return with non-zero
gitignore_prepare
git check-ignore a/b/c/hello.txt > ../file2
git check-ignore a/b/hello.txt >> ../file2
git check-ignore a/hello.org >> ../file2
git check-ignore hello.org >> ../file2
set -e
cd ..
cmp file1 file2




step "tree-from-index-quoted"
R21_T004_TMP="$(mktemp -d)"
trap 'rm -rf "$R21_T004_TMP"' EXIT
mkdir -p "$R21_T004_TMP/fake_home" "$R21_T004_TMP/repo"
cat > "$R21_T004_TMP/fake_home/.gitconfig" <<'EOF'
[user]
    name = Test User
    email = test@example.com
EOF
(
  export HOME="$R21_T004_TMP/fake_home"
  export GIT_CONFIG_NOSYSTEM=1
  cd "$R21_T004_TMP/repo"
  git init -q
  printf 'alpha\n' > notes.txt
  printf 'spaced v1\n' > "spaced file name.txt"
  git add notes.txt "spaced file name.txt"
  GIT_AUTHOR_DATE="2010-01-01 01:02:03 +0100" \
  GIT_COMMITTER_DATE="2010-01-01 01:02:03 +0100" \
  git commit --no-gpg-sign -q -m "base"

  # Unstaged edit to notes.txt; stage spaced path + literal '*.txt' quoted
  printf 'alpha\nunstaged line\n' > notes.txt
  printf 'spaced v2\n' > "spaced file name.txt"
  "$wyag" add "spaced file name.txt"
  set +e
  "$wyag" add '*.txt' > /dev/null 2> "$R21_T004_TMP/missing_glob.err"
  rc_glob=$?
  set -e
  test "$rc_glob" -ne 0
  # Verify notes.txt unstaged edit was NOT staged by '*.txt'
  git diff --cached --name-only > "$R21_T004_TMP/cached_names"
  printf 'spaced file name.txt\n' > "$R21_T004_TMP/expected_cached"
  cmp "$R21_T004_TMP/cached_names" "$R21_T004_TMP/expected_cached"

  # Add a literal 'wild *.txt' file quoted and build the tree via wyag commit -> tree_from_index
  printf 'literal star\n' > 'wild *.txt'
  "$wyag" add 'wild *.txt'
  expected_tree="$(git write-tree)"
  "$wyag" commit -m "commit '*.txt' and spaced path"
  wyag_tree="$(git rev-parse 'HEAD^{tree}')"
  test "$wyag_tree" = "$expected_tree"
  "$wyag" ls-tree -r "$wyag_tree" > "$R21_T004_TMP/wyag_lstree"
  git ls-tree -r "$expected_tree" > "$R21_T004_TMP/git_lstree"
  cmp "$R21_T004_TMP/wyag_lstree" "$R21_T004_TMP/git_lstree"
)

step "add"
cd left
printf 'alpha\n' > notes.txt
printf 'beta\n' > "spaced file.txt"
"$wyag" add notes.txt > ../out1 2> ../err1
test ! -s ../out1
test ! -s ../err1
"$wyag" add "spaced file.txt" > ../out1 2> ../err1
test ! -s ../out1
test ! -s ../err1
git ls-files --stage > ../file1

set +e
"$wyag" add does-not-exist.txt > /dev/null 2>&1
rc_missing=$?
"$wyag" add /tmp/wyag-tests-outside-nonexistent.txt > /dev/null 2>&1
rc_outside=$?
set -e
test "$rc_missing" -ne 0
test "$rc_outside" -ne 0

cd ../right
printf 'alpha\n' > notes.txt
printf 'beta\n' > "spaced file.txt"
git add notes.txt
git add "spaced file.txt"
git ls-files --stage > ../file2
cd ..
cmp file1 file2


step "ls-tree-boundary"
cd left
printf 'alpha\n' > notes.txt
printf 'beta\n' > "spaced file.txt"
git add notes.txt "spaced file.txt"
git commit --no-gpg-sign -m "fixture commit" > /dev/null
# One staged change (notes.txt) and one unstaged change (spaced file.txt)
printf 'alpha\nstaged\n' > notes.txt
printf 'beta\nunstaged\n' > "spaced file.txt"
git add notes.txt
tree_hash=$(git write-tree)
"$wyag" ls-tree "$tree_hash" > ../file1
"$wyag" ls-tree -r "$tree_hash" >> ../file1

set +e
"$wyag" ls-tree > /dev/null 2> ../err_missing
rc_missing=$?
"$wyag" ls-tree 0000000000000000000000000000000000000000 > /dev/null 2> ../err_invalid
rc_invalid=$?
set -e
test "$rc_missing" -eq 2
grep -q "usage:" ../err_missing
test "$rc_invalid" -ne 0
! grep -q "Traceback (most recent call last):" ../err_invalid

cd ../right
printf 'alpha\n' > notes.txt
printf 'beta\n' > "spaced file.txt"
git add notes.txt "spaced file.txt"
git commit --no-gpg-sign -m "fixture commit" > /dev/null
printf 'alpha\nstaged\n' > notes.txt
printf 'beta\nunstaged\n' > "spaced file.txt"
git add notes.txt
ref_tree=$(git write-tree)
git ls-tree "$ref_tree" > ../file2
git ls-tree -r "$ref_tree" >> ../file2
cd ..
cmp file1 file2



step "show-ref-multi"
R21_T003_TMP="$(mktemp -d)"
trap 'rm -rf "$R21_T003_TMP"' EXIT
mkdir -p "$R21_T003_TMP/repo" "$R21_T003_TMP/outside"
(
  cd "$R21_T003_TMP/repo"
  git init -q
  git config user.name "wyag-tests.sh"
  git config user.email "wyag@example.com"
  printf 'alpha\n' > notes.txt
  printf 'beta\n' > "spaced file.txt"
  git add notes.txt "spaced file.txt"
  GIT_AUTHOR_DATE="2010-01-01 01:02:03 +0100" \
  GIT_COMMITTER_DATE="2010-01-01 01:02:03 +0100" \
  git commit --no-gpg-sign -q -m "base commit"
  git checkout -q -b feature-branch
  printf 'alpha\nstaged\n' > notes.txt
  git add notes.txt
  printf 'beta\nunstaged\n' > "spaced file.txt"
  GIT_AUTHOR_DATE="2010-01-01 01:02:04 +0100" \
  GIT_COMMITTER_DATE="2010-01-01 01:02:04 +0100" \
  git commit --no-gpg-sign -q -m "feature commit"
  git tag v1.0
  "$wyag" show-ref | LC_ALL=C sort > "$R21_T003_TMP/file1"
  git show-ref | LC_ALL=C sort > "$R21_T003_TMP/file2"
  cmp "$R21_T003_TMP/file1" "$R21_T003_TMP/file2"
)
set +e
(cd "$R21_T003_TMP/outside" && "$wyag" show-ref > /dev/null 2> "$R21_T003_TMP/outside.err")
rc_outside=$?
set -e
test "$rc_outside" -ne 0
grep -qiE "no git directory|not a git repository|repository" "$R21_T003_TMP/outside.err"



step "tree-to-dict-isolated"
R21_T005_TMP="$(mktemp -d)"
trap 'rm -rf "$R21_T005_TMP"' EXIT
mkdir -p "$R21_T005_TMP/fake_home" "$R21_T005_TMP/repo" "$R21_T005_TMP/stub_bin"
cat > "$R21_T005_TMP/stub_bin/stub_dep" <<'EOF'
#!/bin/sh
echo "stub-dep-invoked:$1"
EOF
chmod +x "$R21_T005_TMP/stub_bin/stub_dep"
(
  export HOME="$R21_T005_TMP/fake_home"
  export GIT_CONFIG_NOSYSTEM=1
  cd "$R21_T005_TMP/repo"
  git init -q
  git config --local user.name "Isolated Tester"
  git config --local user.email "isolated@example.com"
  printf 'alpha\n' > notes.txt
  printf 'space file v1\n' > "spaced notes.txt"
  git add notes.txt "spaced notes.txt"
  GIT_AUTHOR_DATE="2010-01-01 01:02:03 +0100" \
  GIT_COMMITTER_DATE="2010-01-01 01:02:03 +0100" \
  git commit --no-gpg-sign -q -m "base commit"
  printf 'alpha\nstaged change\n' > notes.txt
  git add notes.txt
  printf 'space file unstaged edit\n' > "spaced notes.txt"

  # Exercise stub command on PATH, then verify missing dependency when removed from PATH
  PY_DIR="$(dirname "$(command -v python3)")"
  PATH="$R21_T005_TMP/stub_bin:$PATH" stub_dep probe | grep -q "^stub-dep-invoked:probe$"
  set +e
  PATH="$PY_DIR:/usr/bin:/bin" stub_dep probe > /dev/null 2>&1
  rc_missing_dep=$?
  set -e
  test "$rc_missing_dep" -ne 0

  # Put a failing fake git on PATH to verify wyag status (and tree_to_dict) needs no external git
  cat > "$R21_T005_TMP/stub_bin/git" <<'EOF'
#!/bin/sh
echo "fake git should not be called by wyag" >&2
exit 42
EOF
  chmod +x "$R21_T005_TMP/stub_bin/git"
  PATH="$R21_T005_TMP/stub_bin:$PY_DIR:/usr/bin:/bin" "$wyag" status > "$R21_T005_TMP/wyag_status"
  grep -q "  modified: notes.txt" "$R21_T005_TMP/wyag_status"
  grep -q "  modified: spaced notes.txt" "$R21_T005_TMP/wyag_status"
  git status --short > "$R21_T005_TMP/git_status"
  grep -q '^M  notes.txt$' "$R21_T005_TMP/git_status"
  grep -q '^ M "spaced notes.txt"$' "$R21_T005_TMP/git_status"
  "$wyag" ls-tree HEAD > "$R21_T005_TMP/wyag_lstree"
  git ls-tree HEAD > "$R21_T005_TMP/git_lstree"
  cmp "$R21_T005_TMP/wyag_lstree" "$R21_T005_TMP/git_lstree"
)



step "init-characterization"
R21_T006_TMP="$(mktemp -d)"
trap 'rm -rf "$R21_T006_TMP"' EXIT
mkdir -p "$R21_T006_TMP/wyag_fresh" "$R21_T006_TMP/git_fresh" "$R21_T006_TMP/nonempty_dir"
(
  export HOME="$R21_T006_TMP/fake_home"
  export GIT_CONFIG_NOSYSTEM=1
  mkdir -p "$HOME"

  "$wyag" init "$R21_T006_TMP/wyag_fresh"
  git init -q -b master "$R21_T006_TMP/git_fresh"

  # Compare HEAD content and required .git directories/files with git init
  cmp "$R21_T006_TMP/wyag_fresh/.git/HEAD" "$R21_T006_TMP/git_fresh/.git/HEAD"
  for sub in objects refs/heads refs/tags; do
    test -d "$R21_T006_TMP/wyag_fresh/.git/$sub"
    test -d "$R21_T006_TMP/git_fresh/.git/$sub"
  done
  for f in HEAD config description; do
    test -f "$R21_T006_TMP/wyag_fresh/.git/$f"
    test -f "$R21_T006_TMP/git_fresh/.git/$f"
  done

  # Initialize on a non-empty worktree without .git: succeeds and preserves existing files
  printf 'alpha\n' > "$R21_T006_TMP/nonempty_dir/notes.txt"
  printf 'space\n' > "$R21_T006_TMP/nonempty_dir/spaced init note.txt"
  "$wyag" init "$R21_T006_TMP/nonempty_dir"
  test -f "$R21_T006_TMP/nonempty_dir/.git/HEAD"
  grep -q "^alpha$" "$R21_T006_TMP/nonempty_dir/notes.txt"

  # Re-initializing a non-empty .git directory fails with expected message
  set +e
  reinit_err="$("$wyag" init "$R21_T006_TMP/nonempty_dir" 2>&1)"
  rc_reinit=$?
  file_err="$("$wyag" init "$R21_T006_TMP/nonempty_dir/notes.txt" 2>&1)"
  rc_file=$?
  set -e
  test "$rc_reinit" -ne 0
  echo "$reinit_err" | grep -q "is not empty!"
  test "$rc_file" -ne 0
  echo "$file_err" | grep -q "is not a directory!"
)



step "cmd-status-usage-example"
R21_T007_TMP="$(mktemp -d)"
trap 'rm -rf "$R21_T007_TMP"' EXIT
mkdir -p "$R21_T007_TMP/repo" "$R21_T007_TMP/outside"
(
  export HOME="$R21_T007_TMP/fake_home"
  export GIT_CONFIG_NOSYSTEM=1
  mkdir -p "$HOME"
  cd "$R21_T007_TMP/repo"
  git init -q -b master
  git config --local user.name "Status Tester"
  git config --local user.email "status@example.com"
  printf 'alpha\n' > notes.txt
  printf 'status space v1\n' > "spaced status.txt"
  git add notes.txt "spaced status.txt"
  GIT_AUTHOR_DATE="2010-01-01 01:02:03 +0100" \
  GIT_COMMITTER_DATE="2010-01-01 01:02:03 +0100" \
  git commit --no-gpg-sign -q -m "initial commit"
  printf 'alpha\nstaged update\n' > notes.txt
  git add notes.txt
  printf 'status space unstaged update\n' > "spaced status.txt"

  git rev-parse HEAD > "$R21_T007_TMP/head_before"
  git ls-files --stage > "$R21_T007_TMP/idx_before"
  "$wyag" status > "$R21_T007_TMP/wyag_out"
  git rev-parse HEAD > "$R21_T007_TMP/head_after"
  git ls-files --stage > "$R21_T007_TMP/idx_after"
  cmp "$R21_T007_TMP/head_before" "$R21_T007_TMP/head_after"
  cmp "$R21_T007_TMP/idx_before" "$R21_T007_TMP/idx_after"

  cat > "$R21_T007_TMP/expected_wyag_out" <<'EOF'
On branch master.
Changes to be committed:
  modified: notes.txt

Changes not staged for commit:
  modified: spaced status.txt

Untracked files:
EOF
  cmp "$R21_T007_TMP/wyag_out" "$R21_T007_TMP/expected_wyag_out"

  git status --short > "$R21_T007_TMP/git_short"
  cat > "$R21_T007_TMP/expected_git_short" <<'EOF'
M  notes.txt
 M "spaced status.txt"
EOF
  cmp "$R21_T007_TMP/git_short" "$R21_T007_TMP/expected_git_short"
)
set +e
(cd "$R21_T007_TMP/outside" && "$wyag" status > /dev/null 2> "$R21_T007_TMP/outside.err")
rc_outside=$?
set -e
test "$rc_outside" -ne 0
grep -q "No git directory." "$R21_T007_TMP/outside.err"



step THIS WAS A TRIUMPH
step "I'M MAKING A NOTE HERE"
step "HUGE SUCCESS"

step "R21-T009 focused log check"
R21_T009_TMP="$(mktemp -d)"
R21_T010_TMP="$(mktemp -d)"
R21_T008_TMP="$(mktemp -d)"
trap 'rm -rf "$R21_T008_TMP" "$R21_T009_TMP" "$R21_T010_TMP"' EXIT
mkdir -p "$R21_T009_TMP/repo" "$R21_T009_TMP/outside"
(
  cd "$R21_T009_TMP/repo"
  git init -q
  git config user.name "Log Test"
  git config user.email "log@example.com"
  printf "alpha\n" > notes.txt
  printf "space v1\n" > "spaced log entry.txt"
  git add notes.txt "spaced log entry.txt"
  git commit -q -m "base commit for log"
  "$wyag" log > "$R21_T009_TMP/log_clean"
  git log --format="%h: %s" > "$R21_T009_TMP/git_labels"
  printf "alpha\nstaged\n" > notes.txt
  git add notes.txt
  printf "space unstaged\n" > "spaced log entry.txt"
  "$wyag" log > "$R21_T009_TMP/log_dirty"
  cmp "$R21_T009_TMP/log_clean" "$R21_T009_TMP/log_dirty"
  grep -F "$(cat "$R21_T009_TMP/git_labels")" "$R21_T009_TMP/log_dirty" > /dev/null
  if "$wyag" log nonexistent_ref_xyz > /dev/null 2>&1; then
    echo "Expected wyag log on unknown ref to fail" >&2
    exit 1
  fi
)
if (cd "$R21_T009_TMP/outside" && "$wyag" log > /dev/null 2>&1); then
  echo "Expected wyag log outside repo to fail" >&2
  exit 1
fi

step "R21-T010 focused object_read regression check"
mkdir -p "$R21_T010_TMP/repo"
(
  cd "$R21_T010_TMP/repo"
  git init -q
  git config user.name "Object Read Test"
  git config user.email "obj@example.com"
  printf "alpha\n" > notes.txt
  printf "space v1\n" > "spaced object.txt"
  git add notes.txt "spaced object.txt"
  GIT_AUTHOR_DATE="2020-01-01 00:00:00 +0000" \
  GIT_COMMITTER_DATE="2020-01-01 00:00:00 +0000" \
  git commit --no-gpg-sign -q -m "object_read baseline"
  blob_sha="$(git rev-parse HEAD:notes.txt)"
  "$wyag" cat-file blob "$blob_sha" > "$R21_T010_TMP/wyag_blob"
  git cat-file blob "$blob_sha" > "$R21_T010_TMP/git_blob"
  cmp "$R21_T010_TMP/wyag_blob" "$R21_T010_TMP/git_blob"
  bad_sha="$(python3 -c '
import hashlib, pathlib, zlib
raw = b"blob 999\x00alpha\n"
sha = hashlib.sha1(raw).hexdigest()
p = pathlib.Path(".git/objects", sha[:2], sha[2:])
p.parent.mkdir(parents=True, exist_ok=True)
p.write_bytes(zlib.compress(raw))
print(sha)
')"
  set +e
  err_out="$("$wyag" cat-file blob "$bad_sha" 2>&1)"
  rc=$?
  set -e
  if [ "$rc" -eq 0 ]; then
    echo "Expected malformed object length to fail" >&2
    exit 1
  fi
  echo "$err_out" | grep -q "bad length"
)

step "R21-T008 focused status check"
(cd "$R21_T008_TMP" && git init -q && git config user.name "Test" && git config user.email "test@example.com" && printf "alpha\n" > notes.txt && git add notes.txt && git commit -q -m "init" && printf "beta\n" >> notes.txt && "$REPO_DIR/wyag" status >/dev/null)
if (cd "$R21_T008_TMP/.." && "$REPO_DIR/wyag" status >/dev/null 2>&1); then
  echo "Expected wyag status outside repo to fail" >&2
  exit 1
fi
