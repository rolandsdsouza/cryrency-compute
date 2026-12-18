# Open the completed project without overwriting local work

Both demonstrations are on `main`. If an existing checkout contains local changes or divergent commits, use a separate directory for the completed version. The simplest option is the [fresh clone in the setup guide](../README.md#setup-in-vs-code).

## Inspect an existing checkout

From the original project directory, confirm that the remote belongs to the intended repository. Avoid sharing remote URLs that contain credentials.

```sh
git status --short --branch
git remote
git fetch origin
git log --oneline --left-right --graph main...origin/main
```

The log compares committed changes. Uncommitted edits remain in the original worktree. If the remote is missing or points to an unrelated repository, use a fresh clone instead.

## Test main in a separate directory

Choose an unused path for the new worktree.

```sh
git worktree add --detach ../cryrency-review origin/main
cd ../cryrency-review
```

Follow the [Python environment setup](../README.md#2-create-the-python-environment) and the [local experiment instructions](../README.md#run-the-payment-experiment). Detached mode is sufficient for testing. The original checkout and branch are unchanged.

## Keep personal work separate

If you want to continue experimenting, create a new branch from the review worktree before editing.

```sh
git switch -c local-experiment
```

Review individual changes before copying them into this checkout. If two repositories have separate histories, importing the old history can expose personal commit metadata. Keep keys, personal input files, generated reports and local blockchain state out of Git. No forced update or reset is required.
