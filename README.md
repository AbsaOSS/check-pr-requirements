# Check PR Requirements

A configurable GitHub Action that validates pull request properties against a set of requirements. Each check can be independently enabled/disabled, making it easy to enforce only the rules that matter for your project.

## Available Checks

| Check | Default | Description |
|-------|---------|-------------|
| `check-title` | `true` | PR title matches an allowed format: [Conventional Commits](https://www.conventionalcommits.org/), issue-number prefix (`#123: Title`), or custom regex |
| `check-description` | `true` | PR body meets minimum length and contains required sections |
| `check-issue-reference` | `true` | PR references a GitHub issue (`#123`, `org/repo#123`, `Fixes #123`, issue URL) or Azure Boards work item (`AB#12345`) |
| `check-release-notes` | `false` | PR body contains release notes section (uses [AbsaOSS/release-notes-presence-check](https://github.com/AbsaOSS/release-notes-presence-check)); its result is part of the summary table and counts |
| `check-branch-name` | `false` | Source branch follows naming convention |
| `check-pr-size` | `false` | PR does not exceed maximum file change count and, optionally, changed line count |
| `check-label` | `false` | PR has required labels |
| `check-target-branch` | `false` | PR targets an allowed branch |

## Usage

```yaml
name: Check PR Requirements

on:
  pull_request:
    types: [opened, synchronize, reopened, edited, labeled, unlabeled]

permissions:
  contents: read
  pull-requests: write # PR comment on failure (comment-on-failure)

jobs:
  check-pr:
    runs-on: ubuntu-latest
    steps:
      - name: Check PR requirements
        uses: AbsaOSS/check-pr-requirements@40a8970bea7014f119ec34a044082ac304999873 # v0.4.0
        with:
          check-title: "true"
          check-description: "true"
          check-issue-reference: "true"
          check-release-notes: "true"
```

### Minimal Configuration

Only check what you need:

```yaml
- uses: AbsaOSS/check-pr-requirements@40a8970bea7014f119ec34a044082ac304999873 # v0.4.0
  with:
    check-title: "true"
    check-description: "false"
    check-issue-reference: "false"
```

## Inputs

### PR Data

PR data is read from the `pull_request` event by default, so these inputs are only needed to override it (e.g. on other event types).

| Input | Default | Description |
|-------|---------|-------------|
| `pr-title` | `github.event.pull_request.title` | Pull request title |
| `pr-body` | `github.event.pull_request.body` | Pull request body/description |
| `pr-branch` | `github.event.pull_request.head.ref` | Source branch name |
| `pr-author` | `github.event.pull_request.user.login` | PR author login (used with `skip-actors`) |
| `pr-number` | `github.event.pull_request.number` | Pull request number |
| `target-branch` | `github.event.pull_request.base.ref` | Target branch name |
| `files-changed` | `github.event.pull_request.changed_files` | Number of files changed |
| `additions` | `github.event.pull_request.additions` | Lines added (used with `max-lines-changed`) |
| `deletions` | `github.event.pull_request.deletions` | Lines deleted (used with `max-lines-changed`) |
| `labels` | PR label names joined with `,` | PR labels, separated by commas or line breaks |
| `github-token` | `github.token` | GitHub token (used by the release notes check, stacked PR detection and `comment-on-failure`) |

A check whose PR data is empty fails with a message naming the missing input.

### Check Configuration

| Input | Default | Description |
|-------|---------|-------------|
| `title-formats` | `conventional` | Comma-separated allowed title formats, pass if any matches: `conventional`, `issue-number` (`#123: Title` or `123 - Title`), `custom` |
| `title-types` | `feat,fix,docs,style,refactor,perf,test,build,ci,chore,revert` | Allowed conventional commit types (`conventional` format) |
| `title-scopes` | *(empty = any)* | Allowed scopes (`conventional` format), e.g. `api,ui,auth` |
| `title-pattern` | *(empty)* | Regex the title must match (`custom` format), e.g. `^\[[A-Z]+-[0-9]+\] .+` (matches `[PROJ-123] Title`) |
| `title-require-scope` | `false` | Require a scope in `conventional` titles, e.g. `feat(api): ...` |
| `title-max-length` | *(empty = unlimited)* | Maximum title length, applied to every format (e.g. `72` for squash-merge subjects) |
| `description-min-length` | `20` | Minimum description character count |
| `description-required-sections` | *(empty = none)* | Comma-separated headings that must appear in the PR body, e.g. `## Overview,## Release Notes` |
| `description-ignore-comments` | `false` | Ignore `<!-- -->` comments (PR template hints) for the length and section checks, so an untouched template fails |
| `description-require-section-content` | `false` | Each required section must be a heading line (matched ignoring case) with text under it before the next heading of the same or higher level; comments do not count |
| `issue-reference-require-keyword` | `false` | Only keyword references in the PR body count (`Fixes #123`, `Closes AB#12345`), matching what GitHub links; bare `#123` / `AB#123` / URLs and keywords in the title are rejected |
| `branch-pattern` | `^(feature\|bugfix\|hotfix\|release\|support\|chore\|docs\|ci\|dependabot)/[a-zA-Z0-9._/-]+$` | Full branch name regex override |
| `branch-require-ticket` | `false` | Require a ticket after the branch prefix (`feature/123-user-login`) |
| `branch-ticket-pattern` | `^[^/]+/[0-9]+-` | Regex the branch must match when `branch-require-ticket` is true. Override for non-numeric schemes, e.g. `^[^/]+/[A-Z]+-[0-9]+-` for `feature/PROJ-123-...` |
| `max-files-changed` | `50` | Maximum files changed |
| `max-lines-changed` | *(empty = no limit)* | Maximum changed lines (additions + deletions); the size check fails if either limit is exceeded |
| `required-labels` | *(empty = any label)* | Required label names, matched ignoring case, e.g. `bug,enhancement` |
| `allowed-target-branches` | repository default branch | Allowed target branches; glob patterns supported (`main,support/*`) |
| `allow-stacked-prs` | `true` | Also allow a target branch that is the head of another open PR in the same stack, looked up via the GitHub stacks API with `gh api` (needs `pull-requests: read` and the `gh` CLI, preinstalled on GitHub-hosted runners; self-hosted runners without `gh` reject stacked targets) |
| `annotations` | `true` | Emit an error (or warning) annotation per failed check, shown on the PR's Checks tab |
| `comment-on-failure` | `true` | Keep one PR comment with the summary and "How to fix" while checks fail; delete it once they pass or are bypassed by `skip-actors`/`skip-labels`. Requires `pull-requests: write` and the `gh` CLI (preinstalled on GitHub-hosted runners); on fork PRs the `pull_request` token is read-only, so the comment is skipped. A failure to comment never fails the job; set `false` to opt out |
| `skip-actors` | *(empty = no bypass)* | Comma-separated PR-author logins (ignoring case) that bypass **all** checks (needs `pr-author` wired), e.g. `dependabot[bot]` |
| `skip-labels` | *(empty = no bypass)* | Comma-separated PR labels (ignoring case) that bypass **all** checks (needs `labels` wired), e.g. `skip-checks,automated` |
| `warn-checks` | *(empty = all blocking)* | Comma-separated check ids whose failed results are warnings, e.g. `pr-size,label` |
| `release-notes-tag` | `## [Rr]elease [Nn]otes` | Release notes section header pattern |
| `release-notes-skip-labels` | `no RN` | Labels that skip release notes check |
| `release-notes-skip-placeholders` | `TBD` | Placeholders indicating missing notes |

Boolean inputs accept `true`/`false` in any letter case. List inputs (`labels`, `title-formats`, `title-types`, `title-scopes`, `description-required-sections`, `required-labels`, `allowed-target-branches`, `skip-actors`, `skip-labels`, `warn-checks`) are split on commas and line breaks, so a YAML block scalar with one item per line works; surrounding whitespace and empty items are dropped, and a value made only of separators counts as an empty list.

Invalid configuration (a non-boolean toggle, a non-numeric limit, an invalid regex, an unknown title format) is reported as `⚠️ Error` with the offending input named, and fails the job, so it is not mistaken for a problem with the PR. Every input of an enabled check is validated before the PR is evaluated, also when the PR data the check needs is empty, so a misconfigured option is reported even when the PR would not reach it; inputs of disabled checks are not validated. A check that fails because of an error in the action itself is also reported as `⚠️ Error`, with `internal error: ...` in the details and a "How to fix" entry that points at the job log and the issue tracker rather than the workflow file; the other checks still run. Neither kind of error is turned into a warning by `warn-checks`.

`title-pattern`, `branch-pattern` and `branch-ticket-pattern` are [Python regular expressions](https://docs.python.org/3/library/re.html#regular-expression-syntax), searched anywhere in the value (anchor with `^`/`$`). POSIX bracket classes such as `[[:alnum:]]` are not part of Python's syntax and are rejected as invalid configuration, with the Python equivalent named in the message (e.g. `[a-zA-Z0-9]`, `[0-9]`, `\s`). Whole numbers are read as decimal, so `010` means ten.

When `allow-stacked-prs` needs the stacks API and the lookup fails (no `gh`, no token, an API error or an unexpected response), the target branch failure ends with `(the stack of this PR could not be looked up)`, so it is not mistaken for a confirmed "not stacked".

### Runtime requirements

The action is written in Python and sets itself up: it installs [uv](https://docs.astral.sh/uv/) with `astral-sh/setup-uv` and runs on a uv-managed Python 3.14, which uv downloads when the runner has none. It works on Linux, macOS and Windows runners. It never takes code, configuration or an interpreter from the consumer's checkout: the Python steps run from the action's own directory, uv reads no project, config or `.env` file and ignores `VIRTUAL_ENV`, `CONDA_PREFIX` and any `.venv`, and the working directory is kept off the import path. Stacked PR detection and `comment-on-failure` also need the `gh` CLI, which is preinstalled on GitHub-hosted runners. It is looked up only in absolute `PATH` entries outside the workspace and the working directory (on Windows only `gh.exe`); when none is found, stacked targets are rejected with the "could not be looked up" note and the comment is skipped with a warning.

### Migrating from v0.4

- POSIX bracket classes in `title-pattern`, `branch-pattern` and `branch-ticket-pattern` (`[[:alnum:]]`, `[[:digit:]]`, ...) are now rejected as invalid configuration; replace them with the Python equivalent named in the error, e.g. `[a-zA-Z0-9]` for `[:alnum:]`.
- List inputs are also split on line breaks. Previously only the first line of a multi-line value was used; now every line counts.
- An enabled check reports invalid configuration even when its PR data is empty, and such an error is never downgraded by `warn-checks`.
- A failed stacks lookup is reported with `(the stack of this PR could not be looked up)` instead of as a plain "not in allowed list".
- Errors inside the action are reported as `internal error: ...` with their own "How to fix" entry instead of as invalid configuration.

## Outputs

| Output | Description |
|--------|-------------|
| `result` | `pass` or `fail` |
| `pass-count` | Number of checks passed |
| `fail-count` | Number of checks failed (excludes action configuration errors such as unknown `warn-checks` ids, which still set `result` to `fail`) |
| `warn-count` | Number of checks reported as warnings |
| `total-count` | Total checks executed |
| `failed-checks` | Comma-separated ids of failed checks, e.g. `title,pr-size` |
| `summary` | Markdown summary (the same text as the job summary) |
| `skipped` | `true` when all checks were bypassed by `skip-actors` or `skip-labels` |
| `skip-reason` | Why the checks were bypassed, e.g. `author dependabot[bot] matched skip-actors` |

### Bypass trust model

`skip-labels` lets anyone who can label PRs (triage access or higher) bypass **every** check. Use a dedicated label that is not applied by automation, and rely on branch protection reviews for PRs that carry it. `skip-actors` matches the PR author login, so wire `pr-author` to `github.event.pull_request.user.login`, not `github.actor` (the user who triggered the run).

### PR comment and concurrent runs

With `comment-on-failure`, the action looks up its comment by a hidden marker and then creates or updates it. Two runs for the same PR (e.g. a push right after a label change) can both miss the lookup and post a comment each; the action then keeps the oldest marker comment and deletes the others. To avoid the overlap altogether, let only the latest run per PR proceed:

```yaml
concurrency:
  group: check-pr-requirements-${{ github.event.pull_request.number }}
  cancel-in-progress: true
```

## Adding a New Check

A check lives in one module and implements the `Check` protocol in `checks/contract.py`; `checks/label.py` is a small example.

1. Create `src/check_pr_requirements/checks/my_check.py` with:
   - `INPUTS`, the `InputSpec`s of its configuration inputs with their defaults;
   - a frozen configuration dataclass whose `from_inputs(values)` parses those inputs and raises `ConfigError` for invalid values (reported as an error, never as a warning);
   - a check class with `from_inputs(values)`, `required_facts(pull_request)` (usually `NO_FACTS`), `evaluate(pull_request, facts)` returning `None` or a `Failure`, and `guidance()` returning the "How to fix" text, with input values wrapped in `Value` so they are shown as inert code spans. Checks perform no I/O;
   - `DEFINITION = CheckDefinition(check_id="my-check", name="My Check", inputs=INPUTS, configure=MyCheck.from_inputs)`.
2. Add `my_check.DEFINITION` to `REGISTRY` in `checks/registry.py`; its position sets the summary row order.
3. Add the `check-my-check` toggle and the configuration inputs to `action.yml`, with their `INPUT_*` mapping in the `Run PR checks` step and the same defaults (`tests/test_action_contract.py` checks they match).
4. Create `tests/checks/test_my_check.py` and document the inputs in this README.

The code is laid out as: `application.py` (the pipeline: read inputs, bypass, configure checks, gather facts, evaluate, apply `warn-checks`, publish), `configuration.py` (input parsing at the boundary), `models.py`, `errors.py`, `checks/` (contract, registry and one module per check), `adapters/` (`gh`, the stacks API, the PR comment, and the runner's files and log) and `reporting/` (the summary, the log report and workflow commands).

## Development

The project uses [uv](https://docs.astral.sh/uv/) and a Makefile (GNU Make, also on Windows):

```sh
make install   # uv sync: Python 3.14 and the development tools
make qa        # ruff format check, ruff check, mypy and pytest with the coverage gate; run before pushing
make audit     # check the locked dependencies for known vulnerabilities; queries OSV, so not part of qa
make help      # all targets, e.g. format, coverage, actionlint (needs docker), clean
```

The runtime uses the Python standard library only; `pyproject.toml` lists the development tools.

## Releasing

Run "Draft release" workflow to create a draft release. Review the proposed description and publish it.

## License

Apache License 2.0 — see [LICENSE](LICENSE).
