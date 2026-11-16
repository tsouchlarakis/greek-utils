# greek-utils

<!-- onboard:agent-conventions -->

## Agent conventions

Written by `onboard repo` (ops `scripts/onboard.py`, template `config/onboard/agent-conventions.md`). Change the template there and re-run `onboard repo greek-utils`, rather than editing between the markers. Anything outside the markers is this repo's own and wins on specifics.

- Every implementation lane, including side trips into another repo, uses its own worktree from `origin/main` (`origin/dev` for kritika). Include this requirement in every lane brief. Shared primary checkouts are for deployment, onboarding and registry sync only. After the repo gate passes, push finished work to `main` (`dev` for kritika) without waiting to be asked.
- `onboard repo` installs a pre-commit worktree guard with a persisted 24-hour warning period, then refuses primary-checkout commits. Only deployment, onboarding and registry sync set `PRIMARY_CHECKOUT_COMMIT` to their matching tool name (`deploy_checkout`, `onboard`, `registry_sync`); lanes never set it. The refusal prints the worktree creation command.
- A primary checkout that jobs or apps run from (a repo in ops `config/deploy-risk.json`) is a live checkout: never `git pull`, `merge`, `rebase`, `checkout` or `reset` in it. It moves only through ops `scripts/deploy_checkout.py greek-utils`, which goes forward only and refuses unreviewed review-area commits. To read origin there, `git fetch` and `git log origin/main`. The live checkout guard records any other move as an Operations attention row.
- Stage only the files you touched, by name, never `git add -A` or `git add .`. Uncommitted files you did not write belong to another session: leave them alone, and if they block a rebase, `git stash push -u -- <paths>` and pop them afterward.
- Never force-push, `git reset --hard`, or otherwise discard work without asking.
- Track follow-up work as a GitHub issue in this repo, triaged when you open it: exactly one `type:*` label and exactly one of `agent-ok` or `needs-human`.
- A new recurring job is not finished until it is registered: `onboard pipeline <id>` writes the Operations registry entry and the launchd plist, then runs the registry procedure.
- Approved UI mockups live in `docs/mockups/` and are the spec; see KB work.md rule 27.
<!-- /onboard:agent-conventions -->
