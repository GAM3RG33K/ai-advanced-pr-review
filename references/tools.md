# Tools for running tests and collecting evidence

Facts here were checked against official sources on **2026-12-16**. Versions and advisories go stale: before using any tool that is not already installed, run the safety gate in `SKILL.md` §7.2 again. This file tells you where to look, not what is safe today.

Order of preference never changes: project's own tooling → host-provided tools → operating system tools → a tool below → a script you write.

## Safety summary

| Rule | How |
|---|---|
| Official source only | Repository or docs linked below. Match the package name exactly |
| No `curl \| sh` | Use the package-manager route. If only a script exists: download, read, then ask |
| Pin exact version | `name@1.2.3`, a lockfile, `--locked`. Never `@latest` |
| Release-age cooldown | npm `min-release-age` (days) · pnpm `minimumReleaseAge` (minutes) · yarn `npmMinimalAgeGate` · uv `exclude-newer` · pip `--uploaded-prior-to` |
| Install scripts off where possible | npm/pnpm `--ignore-scripts` · yarn `enableScripts: false` · pip `--only-binary :all:` and `--require-hashes` with a hashed requirements file |
| Reproducible installs | `npm ci`, `pnpm install --frozen-lockfile`, `yarn install --immutable`, `uv sync --locked` |
| Advisory check | `scripts/check_tool.py`, the tool's Security tab, its latest release notes |
| Registry integrity | `npm audit signatures` (signatures and provenance). Necessary, not sufficient: compromised build pipelines have published signed malware |
| Local scope | Project dev dependency or a temp directory. No global installs, no `sudo`, no shell profile edits |

Why the cooldown matters: registry worms in 2025–2026 (self-propagating npm packages with `preinstall`/`postinstall` payloads, PyPI releases pushed from stolen maintainer tokens) were typically live for hours before removal. A version that has been public for several days and has no advisory is a much smaller risk than one published this morning.

Advisory lookups:

- OSV: `POST https://api.osv.dev/v1/query` with `{"package":{"name":"…","ecosystem":"npm"},"version":"…"}`. Ecosystem strings are case-sensitive: `npm`, `PyPI`, `Go`, `crates.io`, `Maven`, `RubyGems`, `Pub`, `GitHub Actions`. `scripts/check_tool.py` wraps this.
- GitHub Advisory Database: `gh api "/advisories?affects=<package>@<version>&ecosystem=npm"`. Ecosystem names differ from OSV: `pip`, `rust`, `rubygems`, `go`, `maven`, `pub`, `actions`. Add `type=malware` to look for malicious-package reports.
- Whole project: `osv-scanner` (Google; `brew install osv-scanner`, `winget install Google.OSVScanner`) scans lockfiles. Use it when you add a dev dependency.
- Binary-only tools, Homebrew taps and shell installers often have **no** OSV record. For those, the project's own Security advisories page and release notes are the check; record "not in OSV".

## Web UI

**Use first:** the project's existing e2e setup (Playwright, Cypress, WebdriverIO…) and any browser automation your host provides.

**Playwright** — Microsoft · https://github.com/microsoft/playwright · docs https://playwright.dev

- Install into the project or a temp directory: `npm install -D --ignore-scripts @playwright/test@<exact>` then `npx playwright install chromium` (downloads the browser build for that version).
- Known issue: CVE-2025-59288, browser download without certificate verification, fixed in 1.55.1. Use 1.55.1 or later.
- Evidence: `await page.screenshot({ path, fullPage: true })`; video with `use: { video: 'on' }`; trace with `use: { trace: 'on' }` (traces contain network payloads: do not share them unredacted).
- Run headed or headless against the dev server or preview URL. Use a fresh browser context per case so sessions do not leak between cases.

**No install available:** a Chromium-family browser already on the machine can take a screenshot from the command line: `"<chrome binary>" --headless=new --user-data-dir=<temp dir> --window-size=1280,900 --screenshot=<file> <url>`. Good for static states; no interaction.

## Mobile

**Use first:** the project's own integration tests (Flutter `integration_test`, Espresso, XCUITest, Detox) when they exist and run.

**Maestro** — mobile.dev · https://github.com/mobile-dev-inc/Maestro · docs https://docs.maestro.dev

- Package-manager install (macOS): `brew tap mobile-dev-inc/tap` then `brew install mobile-dev-inc/tap/maestro`. Needs Java 17+.
- The documented alternative is a `curl … | bash` installer. Do not pipe it. If Homebrew is not available, download the release archive from the GitHub releases page or read the installer first, and ask.
- No advisories on the repository's Security tab at the time of checking; not tracked in OSV.
- Flows are YAML: `launchApp`, `tapOn`, `inputText`, `assertVisible`, `extendedWaitUntil`, `scrollUntilVisible`, `takeScreenshot`, `startRecording` / `stopRecording`. Run with `maestro --device <serial> test flow.yaml`. `maestro hierarchy` prints what is on screen: use it to write selectors instead of guessing.
- Text selectors are regular expressions matched against the whole label; multi-line labels need `(?s)`. A loose pattern can hit the wrong element: prefer the most specific text on screen.
- Do not use Maestro's cloud upload for a client's build unless the developer asks.

**Android: adb and the emulator** — Google · https://developer.android.com/tools/adb

- Already present with the Android SDK. List devices with `adb devices`; always pass `-s <serial>` so you never act on someone else's device.
- Screenshot: `adb -s <serial> exec-out screencap -p > file.png`.
- Recording: `adb -s <serial> shell screenrecord --time-limit 60 /sdcard/clip.mp4`, then `adb pull`. No audio.
- Emulator console recording: `adb -s <serial> emu screenrecord start <file>.webm` / `stop` (saved under the AVD's `console_out` folder).
- If `screencap` returns black frames on an emulator using host GPU, the emulator console can capture the composed frame: `adb -s <serial> emu screenrecord screenshot <dir>`. This subcommand is not in the public documentation: check `adb emu help` on the installed version, and look at the result.
- Start your own emulator on a free port (`emulator -avd <name> -port <free even port>`), record its serial and pid in the ledger, and stop it with `adb -s <serial> emu kill`. Never `adb kill-server`: it disconnects every other session's devices. Host GPU (`-gpu host`) is closer to a real device for media work; software rendering can make codecs stall.
- Do not use `-read-only` on a nearly full disk (it copies the image), and do not reinstall over an app on a device you did not start.

**iOS simulator** — Apple, ships with Xcode

- `xcrun simctl list devices`, `xcrun simctl boot <udid>`, `xcrun simctl install <udid> <app>`, `xcrun simctl launch <udid> <bundle id>`.
- Screenshot: `xcrun simctl io <udid> screenshot file.png`. Video: `xcrun simctl io <udid> recordVideo file.mov`, stop with Ctrl-C (send SIGINT, not SIGKILL, or the file is unreadable).
- Flag spellings have changed across Xcode versions: confirm with `xcrun simctl io help`.

## HTTP API and backend

**Use first:** the project's test runner and any existing API test collection.

**curl** — ships with the OS. Capture status, headers and body separately: `curl -sS -D headers.txt -o body.json -w '%{http_code}\n' …`. Never record the `Authorization` or `Cookie` header in evidence; pass tokens from an environment variable, not on a command line that ends up in a log.

**Hurl** — Orange · https://github.com/Orange-OpenSource/hurl · https://hurl.dev

- `brew install hurl`, `winget install hurl`, `cargo install --locked hurl`, or `npm install -D @orangeopensource/hurl`.
- Plain-text request/assert files; good when a case is a sequence of calls with captures.
- Use **8.1.0 or later**: 8.0.x had a file-root sandbox escape and a parser denial of service (GHSA-pc59-r9f8-hc89, GHSA-r4v8-53wq-5hp2), and several HTML-report XSS advisories. One advisory about auth headers leaking across redirects has conflicting fix information: do not send credentials with `--location` to hosts you do not control, and do not publish Hurl's own HTML report; put results in this skill's report instead.

**Database effects:** verify through the API or the UI. If you must look at a database, use a read-only query against a local or scratch database the developer pointed you to. Never ask for or read production connection strings.

## CLI and TUI

- A transcript is usually enough: run the command, save stdout/stderr and the exit code as a `log` item.
- **asciinema** — https://github.com/asciinema/asciinema · `brew install asciinema`, `apt install asciinema`. Records a terminal session to a text-based cast file. No advisories at the time of checking.
- **vhs** — Charm · https://github.com/charmbracelet/vhs · `brew install vhs`, `winget install charmbracelet.vhs`. Scripted terminal recordings to GIF/MP4; needs ffmpeg. Pin a version that is not brand new.

## Desktop apps

Use the host's computer-use or accessibility tooling if it has one. Capture **one window**, not the whole screen (`screencapture -l <window id>` on macOS): full-screen captures pick up unrelated private content.

## Video handling

**ffmpeg** — https://ffmpeg.org (source only; binaries come from your package manager). Decoders are a regular source of CVEs: use a current release from the package manager and only feed it files you recorded yourself.

- Trim: `ffmpeg -ss 00:00:03 -to 00:00:18 -i in.mov -c copy out.mp4`
- Shrink for embedding: `ffmpeg -i in.mov -vf scale=-2:960 -c:v libx264 -crf 28 -an out.mp4`
- Convert `.webm` or `.mov` to `.mp4` when the report must play everywhere.

Keep clips under a minute and under the embed limit, or ship them beside the report.

## When nothing fits: write a script

Allowed building blocks: the shell, Python or Node standard library, `curl`, `adb`, `xcrun simctl`, an installed browser in headless mode, the project's own CLI. Keep the script in `flows/`, make it idempotent, make it print what it is doing, and have it fail loudly. Record it in `meta.tools` with version `script`. Do not add a dependency to save twenty lines.

## Checklist before the first case runs

- [ ] The build under test is this PR's head (verified, not assumed)
- [ ] Target environment is not production
- [ ] Devices, browsers and servers in use are ones you started, each recorded in this run's ledger with its exact pid, serial or tab id
- [ ] Ports, device, browser context and working folder are unique to this run
- [ ] Test account supplied by the developer; no secrets in flows or logs
- [ ] Every new tool: official source, exact version, advisory result recorded
- [ ] A first screenshot was taken **and looked at**
- [ ] Enough free disk for the build and recordings
