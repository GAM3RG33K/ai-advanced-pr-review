# ai-advanced-pr-review

An open-source **AI agent skill** that reviews a pull request and then proves the review by running the change: it isolates what really changed, reviews it, writes test cases from the PR's own context, lets you approve or correct the test plan, runs the cases against the real app with safe tools, and hands back **one tabbed HTML report** with the findings, the test results and the evidence.

Compatible with Claude Code, OpenCode, Cursor, Codex, Windsurf, GitHub Copilot, Cline, Aider and other AI coding agents via the [skills CLI](https://skills.sh).

## Install

### Recommended: one command with the skills CLI

Install from your project root (project-scoped):

```sh
npx skills add GAM3RG33K/ai-advanced-pr-review
```

Or install globally so it is available in every project:

```sh
npx skills add GAM3RG33K/ai-advanced-pr-review -g
```

Non-interactive install targeting specific agents:

```sh
npx skills add GAM3RG33K/ai-advanced-pr-review -g -a claude-code -a cursor -y
```

Restart your agent after installing.

### Manual installation (alternative)

<details>
<summary><strong>Claude Code / Claude-compatible agents</strong></summary>

```sh
git clone https://github.com/GAM3RG33K/ai-advanced-pr-review.git
ln -s "$(pwd)/ai-advanced-pr-review" ~/.claude/skills/ai-advanced-pr-review
```

</details>

<details>
<summary><strong>OpenCode</strong></summary>

```sh
ln -s "$(pwd)/ai-advanced-pr-review" ~/.config/opencode/skill/ai-advanced-pr-review
```

</details>

<details>
<summary><strong>Cursor (project)</strong></summary>

```sh
mkdir -p .cursor/skills
ln -s "$(pwd)/ai-advanced-pr-review" .cursor/skills/ai-advanced-pr-review
```

</details>

Requirements: `git` and Python 3.8+ (standard library only) for the two bundled scripts. Everything else is detected per project.

## Use it

```
Review and test PR #214.
Review this branch against main and show me the test plan first.
Test this PR on Android and web; focus on the checkout retry path.
Backmerge main into this branch, then review and test it.
```

## What happens

1. **Triage.** Finds the PR, its base and head commit, what kind of project this is, which surfaces the PR touches, and what it can actually run here (tools, devices, environments, test accounts).
2. **Isolate the change.** Three-dot diff, grouped by area, feature separated from unrelated riders.
3. **Review by reading.** Baseline checks on head and base, then findings with severity, file and line. Each is labelled *from reading, not run*.
4. **Your focus.** One question: what should testing concentrate on or avoid?
5. **Test cases from the PR.** Changed behaviour, regression checks on neighbouring flows and contracts, a case for every serious finding, edge cases the diff introduces, and whatever you asked for.
6. **You approve the plan.** An HTML page lists every case. Approve all, or per case: *Approve*, *Improve test* (with a note), *It is a bug, fix the code* (the agent will not bend the test to fit the bug), or *Drop*. Add focus notes or missing cases. Copy the decisions back to the agent.
7. **Run for real.** Project tooling first, then host tools, OS tools, vetted tools, or a small script. Real build, real backend, non-production only. Screenshots, video and logs per case, every image looked at.
8. **Reconcile.** Findings become *confirmed by a real run*, *found during the run*, or *disproved* (kept, marked withdrawn).
9. **Report.** One self-contained HTML file.
10. **Optional, with your yes:** comments on the PR, placed on the right line.

11. **Clean up, after asking.** Shows what this run started or created (servers, emulators, tabs, watchers, worktrees, builds, test files), and removes it once you confirm.

It never changes product code unless you ask for a fix, and never pushes or posts without permission.

**Real captures only.** Screenshots and videos come from a real device, emulator/simulator or browser tab. Simulated images (widget or golden renders, component previews, mock-ups, generated pictures) are never created, saved or accepted; the build rejects them.

**Safe to run in parallel.** Each run keeps a ledger of exactly what it spawned (pid with start time, device serial, tab id, path). Cleanup works only from that ledger, one exact item at a time, so a second review of another PR or project on the same machine is never touched. No `pkill`, no kill-by-port, no close-all.

**The report always stays.** `report.html` is written to `<project>/pr-review/<pr>-<sha>/` and survives every cleanup. It is kept out of git through `.git/info/exclude` unless you ask to commit it.

## The report

A summary header (verdict, one-line headline, counts for findings, tests and evidence, scope, environment, tools with versions and advisory results) and three tabs:

| Tab | Content |
|---|---|
| **Review** (default) | Finding by finding: severity, file and line, what is wrong, suggested fix, how it is known, linked test cases and evidence, a copy-ready PR comment, a note box for the agent |
| **Test cases** | Every case with pass / fail / blocked / skipped, the reason, steps, expected against actual |
| **Evidence** | Real screenshots, videos and logs grouped by test case, each tagged with where it was captured (device, emulator, simulator, browser, terminal, API) |

The same file works as a Claude artifact, a ChatGPT canvas or asset, or a plain HTML file opened from disk: no network requests, no external fonts or scripts, light and dark, keyboard-navigable tabs, printable.

Try it with the bundled sample data (it has log evidence only; images and videos exist only for real runs):

```sh
python3 scripts/build.py plan   --data examples/plan.sample.json   --out out/test-plan.html
python3 scripts/build.py report --data examples/report.sample.json --out out/report.html --embed-media
```

## Tool safety

Running tests means running other people's code. The skill's gate for anything not already installed:

- Official source only, exact package name, **exact pinned version** (never `@latest`), preferably a release that has been public for a few days.
- Package manager over shell installer; never pipe a URL into a shell.
- **Advisory check before use**: `scripts/check_tool.py` queries [OSV](https://osv.dev) for the exact version, plus the tool's own security advisories and release notes. A hit means a fixed version or a different tool.
- Local, minimal install: project dev dependency or temp directory, install scripts off where possible, no `sudo`, no global changes.
- Asks before installing, and records name, version, source and advisory result in the report.

```sh
python3 scripts/check_tool.py npm @playwright/test 1.66.0
python3 scripts/check_tool.py PyPI some-tool 2.3.1
```

`references/tools.md` lists vetted options per platform (Playwright, Maestro, adb, simctl, curl, Hurl, asciinema, vhs, ffmpeg) with install and capture commands and the known advisories at the time of writing. It is a starting point; the check is repeated at run time.

## Files

- `SKILL.md` — the skill itself (loaded by your agent when installed)
- `assets/test-plan.template.html` — test plan review page
- `assets/report.template.html` — final report page
- `scripts/build.py` — validates the data and builds either page (no network)
- `scripts/check_tool.py` — OSV advisory lookup for a tool version
- `scripts/ledger.py` — per-run record of what was spawned; drives cleanup
- `references/schemas.md` — data shapes for plan, decisions and report
- `references/tools.md` — tool catalogue and safety notes
- `examples/` — sample plan and report
- `LICENSE` — MIT

## Why another review skill?

Most review prompts stop at reading the diff. The review this skill was extracted from taught three things:

1. **A confident reading can be wrong.** A high-severity finding was posted, then disproved the first time the app was actually run. Every finding now says how it is known.
2. **Previews are not the product.** Screenshots from widget tests with sample data looked fine; the real run found defects they could not show.
3. **The plan is the contract.** Agreeing what will be proven, and letting the developer say "that is a bug, not a wrong test", is what makes the result trustworthy.

## Version history

- **v1.1.0**: real captures only (no simulated images); report always kept in the project; per-run ledger for parallel-safe, confirmed cleanup.
- **v1.0.0**: first release.

## License

MIT. Copyright Harshvardhan Joshi.
