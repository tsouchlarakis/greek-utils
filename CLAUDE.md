# greek-utils

<!-- onboard:agent-conventions -->

## Agent conventions

Written by `onboard repo` (ops `scripts/onboard.py`, template `config/onboard/agent-conventions.md`). Change the template there and re-run `onboard repo greek-utils`, rather than editing between the markers. Anything outside the markers is this repo's own and wins on specifics.

- Every implementation lane, including side trips into another repo, uses its own worktree from `origin/main` (`origin/dev` for kritika). Include this requirement in every lane brief. Shared primary checkouts are for deployment, onboarding and registry sync only. After the repo gate passes, push finished work to `main` (`dev` for kritika) without waiting to be asked.
- In lane briefs, tell multi-step build wrappers to call `buildlock run` separately for each independent `xcodebuild` or check script. Keep the orchestration shell outside the app lock so a waiting merge-queue gate can run between steps. Keep a single lock for operations that must run together.
- `onboard repo` installs a pre-commit worktree guard with a persisted 24-hour warning period, then refuses primary-checkout commits. Only deployment, onboarding and registry sync set `PRIMARY_CHECKOUT_COMMIT` to their matching tool name (`deploy_checkout`, `onboard`, `registry_sync`); lanes never set it. The refusal prints the worktree creation command.
- A primary checkout that jobs or apps run from (a repo in ops `config/deploy-risk.json`) is a live checkout: never `git pull`, `merge`, `rebase`, `checkout` or `reset` in it. It moves only through ops `scripts/deploy_checkout.py greek-utils`, which goes forward only and refuses unreviewed review-area commits. To read origin there, `git fetch` and `git log origin/main`. The live checkout guard records any other move as an Operations attention row.
- A new recurring job is not finished until it is registered: `onboard pipeline <id>` writes the Operations registry entry and the launchd plist, then runs the registry procedure.
- Lane evidence (recordings, frames, xcresults, logs) lives inside the lane's worktree or in `~/work-lanes/<lane>-evidence`, nowhere else. Evidence folders expire after 1 idle day (ops#853; ops `scripts/artifact_retention.py --evidence`, ops#390). What stays: files modified in the last 24 hours, contact sheets and the frames they link to, files whose name or path an open issue or PR cites, and files named for an open issue of the lane's repo (`782-fix.mp4`). Cite what must outlive the day in its issue, or put it in a contact sheet.
- A lane's worktree does not outlive the lane (ops#853). When a lane ends, run `~/git-doni/ops/scripts/agent_worktree_sweep.py --end <worktree>` from outside it. The hourly sweep then pushes any unlanded work (commits, tracked changes, untracked non-ignored files) to `backup/<repo>/<worktree>-<date>` on GitHub, confirms the SHA with `git ls-remote`, and removes the worktree; without `--end` it does the same after 24 idle hours. Ignored files (build output) are not saved. To resume, check out the backup branch in a new worktree.
<!-- /onboard:agent-conventions -->
