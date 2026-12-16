# test-ci-odoo

Sandbox for the Odoo PR policy CI (`.github/workflows/odoo-pr-policy.yml`).

Rules checked on every PR into `master` or `developer`:

1. **Manifest version bumped** – every module touched by the PR must raise
   `'version'` in `__manifest__.py` above the target branch (series `19.0`).
2. **Branch flow** – the PR branch must be cut from `master`, must not contain
   commits from `developer`, and may only merge in `master` (no merging other
   developers' branches). `master` / `developer` cannot be PR sources.

Flow: `master` → `feature/x` → PR into `developer` (test) and a separate PR
into `master` (release). Use `git pull --rebase`; don't use GitHub's
"Update branch" / "Resolve conflicts" on PRs into `developer`.
