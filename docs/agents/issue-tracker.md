# Issue tracker: GitHub

Issues and specs for this repo live as GitHub issues in `Pixal-Byte/wiki-cli`. Use the `gh` CLI for all operations.

## Conventions

- **Create an issue:** `gh issue create --title "..." --body "..."`
- **Read an issue:** `gh issue view <number> --json number,title,body,labels,comments`
- **List issues:** `gh issue list --state open --json number,title,body,labels,comments --label "<label>"`
- **Comment on an issue:** `gh issue comment <number> --body "..."`
- **Apply or remove labels:** `gh issue edit <number> --add-label "..."` or `gh issue edit <number> --remove-label "..."`
- **Close an issue:** post the explanation with `gh issue comment <number> --body "..."`, then run `gh issue close <number>`
- **Create sub-issues:** use `gh issue create --parent <parent> ...` with gh 2.94+.
- **Add blocking dependencies:** use `gh issue edit <child> --add-blocked-by <blocker>` with gh 2.94+.

Infer the repository from `git remote -v`; `gh` does this automatically inside the clone. Before the first issue operation in a fork or uncertain checkout, confirm the target with `gh repo view --json nameWithOwner`.

## Pull requests as a triage surface

**PRs as a request surface: no.**

Set this to `yes` only if this repo explicitly treats external pull requests as feature requests.

## Publishing work

Create a GitHub issue when a skill says to publish to the issue tracker. Read the referenced ticket with `gh issue view` when a skill says to fetch a ticket.
