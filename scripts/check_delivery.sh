#!/bin/sh
set -eu
cd "$(git rev-parse --show-toplevel)"
base=$(git rev-parse HEAD)
tmp=$(mktemp -d)
tree="$tmp/sample"
cleanup() {
    git worktree remove "$tree"
    rmdir "$tmp"
}
git worktree add -q --detach "$tree" "$base"
trap cleanup EXIT
(
    cd "$tree"
    test -z "$(git branch --show-current)"
    for field in Release Objective 'Acceptance criteria' Dependencies 'Evidence required'; do
        grep -Fxq "### $field" .github/ISSUE_TEMPLATE/task.md
    done
    grep -Fxq '### Verification' .github/pull_request_template.md
    grep -Fq '(CONTRIBUTING.md)' README.md
    test -s CONTRIBUTING.md
    printf '\nSample  \n' >> README.md
    git add README.md
    if git -c core.whitespace=trailing-space diff --cached --check >/dev/null; then
        echo 'Invalid sample unexpectedly passed' >&2
        exit 1
    fi
    git restore --staged --worktree README.md
    printf '\nSample\n' >> README.md
    git add README.md
    git diff --cached --check
    test "$(git diff --cached --name-only)" = README.md
    git -c user.name=Fixture -c user.email=fixture@example.invalid commit -qm \
        'docs(ACC-004): verify sample change' -m 'Refs #4'
    git log -1 --format=%s | grep -Eq '^docs\(ACC-004\): .+'
    git log -1 --format=%b | grep -Fxq 'Refs #4'
    test "$(git rev-parse HEAD^)" = "$base"
)
test "$(git rev-parse HEAD)" = "$base"
echo 'PASS: templates, isolation, whitespace rejection, scoped commit and issue reference'
