# Issue tracker: GitHub

Issues and specs for this repo live as GitHub issues. Use the `gh` CLI for all operations.

## Conventions

- **Create an issue**: `gh issue create --title "..." --body "..."`. Use a heredoc for multi-line bodies.
- **Read an issue**: `gh issue view <number> --comments`, filtering comments by `jq` and also fetching labels.
- **List issues**: `gh issue list --state open --json number,title,body,labels,comments --jq '[.[] | {number, title, body, labels: [.labels[].name], comments: [.comments[].body]}]'` with appropriate `--label` and `--state` filters.
- **Comment on an issue**: `gh issue comment <number> --body "..."`
- **Apply / remove labels**: `gh issue edit <number> --add-label "..."` / `--remove-label "..."`
- **Close**: `gh issue close <number> --comment "..."`

Infer the repo from `git remote -v`; `gh` does this automatically when run inside a clone.

## Pull requests as a triage surface

**PRs as a request surface: no.** _(Set to `yes` if this repo treats external PRs as feature requests; `/triage` reads this flag.)_

When set to `yes`, PRs run through the same labels and states as issues, using the `gh pr` equivalents:

- **Read a PR**: `gh pr view <number> --comments` and `gh pr diff <number>` for the diff.
- **List external PRs for triage**: `gh pr list --state open --json number,title,body,labels,author,authorAssociation,comments` then keep only `authorAssociation` of `CONTRIBUTOR`, `FIRST_TIME_CONTRIBUTOR`, or `NONE` (drop `OWNER`/`MEMBER`/`COLLABORATOR`).
- **Comment / label / close**: `gh pr comment`, `gh pr edit --add-label`/`--remove-label`, `gh pr close`.

GitHub shares one number space across issues and PRs, so a bare `#42` may be either: resolve with `gh pr view 42` and fall back to `gh issue view 42`.

## When a skill says "publish to the issue tracker"

Create a GitHub issue.

## When a skill says "fetch the relevant ticket"

Run `gh issue view <number> --comments`.

## Wayfinding operations

Used by `/wayfinder`. The **map** is a single issue with **child** issues as tickets.

- **Map**: a single issue labelled `wayfinder:map`, holding the Notes / Decisions-so-far / Fog body. `gh issue create --label wayfinder:map`.
- **Child ticket**: an issue linked to the map as a GitHub sub-issue (`gh api` on the sub-issues endpoint). Where sub-issues aren't enabled, add the child to a task list in the map body and put `Part of #<map>` at the top of the child body. Labels: `wayfinder:<type>` (`research`/`prototype`/`grilling`/`task`). Once claimed, the ticket is assigned to the driving dev.
- **Blocking**: GitHub's **native issue dependencies**, the canonical, UI-visible representation. Add an edge with `gh api --method POST repos/<owner>/<repo>/issues/<child>/dependencies/blocked_by -F issue_id=<blocker-db-id>`, where `<blocker-db-id>` is the blocker's numeric **database id** (`gh api repos/<owner>/<repo>/issues/<n> --jq .id`, _not_ the `#number` or `node_id`). GitHub reports `issue_dependencies_summary.blocked_by` (open blockers only, the live gate). Where dependencies aren't available, fall back to a `Blocked by: #<n>, #<n>` line at the top of the child body. A ticket is unblocked when every blocker is closed.
- **Frontier query**: list the map's open children (`gh issue list --state open`, scoped to the map's sub-issues / task list), drop any with an open blocker (`issue_dependencies_summary.blocked_by > 0`, or an open issue in the `Blocked by` line) or an assignee; first in map order wins.
- **Claim**: `gh issue edit <n> --add-assignee @me`, the session's first write.
- **Resolve**: `gh issue comment <n> --body "<answer>"`, then `gh issue close <n>`, then append a context pointer (gist + link) to the map's Decisions-so-far.

## Where this runs: Mac and Claude cloud sessions

This repo is worked on from two places, and the conventions above must work in both.

- **Mac (local Claude Code)**: use the `gh issue` / `gh pr` commands above as written. They need `gh` installed (`brew install gh`) and signed in (`gh auth login`).
- **Claude cloud sessions**: GitHub's GraphQL API is blocked there, so `gh issue ...` and `gh pr ...` fail with "GraphQL is not available". Use the REST equivalents below through `gh api` instead. They also work on the Mac, so if in doubt, use these.

Rule: try the `gh issue` command first. If it fails with a GraphQL error, switch to the REST form for the rest of the session without asking.

### REST equivalents

Run inside the clone; `gh api` fills `{owner}/{repo}` from the git remote.

| Operation | REST command |
| --- | --- |
| Create an issue | `gh api repos/{owner}/{repo}/issues -f title="..." -f body="..." -f "labels[]=needs-triage"` |
| Read an issue | `gh api repos/{owner}/{repo}/issues/<n> --jq '{number,title,body,state,labels:[.labels[].name]}'` |
| Read its comments | `gh api repos/{owner}/{repo}/issues/<n>/comments --jq '[.[].body]'` |
| List open issues | `gh api "repos/{owner}/{repo}/issues?state=open&per_page=100" --jq '[.[] \| select(.pull_request == null) \| {number,title,body,labels:[.labels[].name]}]'` (add `&labels=<name>` to filter) |
| Comment | `gh api repos/{owner}/{repo}/issues/<n>/comments -f body="..."` |
| Add a label | `gh api repos/{owner}/{repo}/issues/<n>/labels -f "labels[]=<name>"` |
| Remove a label | `gh api -X DELETE repos/{owner}/{repo}/issues/<n>/labels/<name>` |
| Create a missing label | `gh api repos/{owner}/{repo}/labels -f name="<name>" -f color="ededed"` |
| Assign to yourself | `gh api repos/{owner}/{repo}/issues/<n>/assignees -f "assignees[]=$(gh api user --jq .login)"` |
| Close | comment first, then `gh api -X PATCH repos/{owner}/{repo}/issues/<n> -f state=closed` |
| Read a PR | `gh api repos/{owner}/{repo}/pulls/<n>`; diff with `gh api repos/{owner}/{repo}/pulls/<n> -H "Accept: application/vnd.github.diff"` |
| Open a PR | push the branch, then `gh api repos/{owner}/{repo}/pulls -f title="..." -f head="<branch>" -f base="main" -f body="..."` |

The sub-issue and dependency calls in "Wayfinding operations" already use `gh api` and work in both places.
