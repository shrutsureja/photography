# Git workflow

- `main` is the only long-lived branch; there is no staging. Every change reaches main through a PR.
- Branches: `feat/`, `fix/`, `chore/`, `docs/` plus a short slug. One task per branch, in its own worktree.
- Commit subjects are imperative and say what changed. PRs state what, why, how it was verified, and what was
  **not** verified.
- Before a PR: `make check` passes. Review the diff with the `reviewer` agent when it touches access rules,
  biometric data, migrations or storage.
- The owner merges, or tells the boss session to. Squash merge, then delete the branch and worktree.
- No force pushes and no direct commits to main. The guard hook stops both.
