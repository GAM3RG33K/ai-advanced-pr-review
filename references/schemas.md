# Data shapes

`scripts/build.py` validates these. Text fields accept only `` `code` `` and `**bold**`, blank-line paragraphs and `- ` lists; everything else is shown literally (no HTML).

Ids are unique across findings, tests and evidence. Convention: `F1…` findings, `T1…` test cases, `E1…` evidence.

## plan.json

```json
{
  "meta": {
    "title": "Short name of the change",
    "pr": { "repo": "org/repo", "number": 214, "url": "https://…", "head": "feat/x", "base": "main", "headSha": "3f9c2ab71d04" },
    "generatedAt": "2026-01-12",
    "planVersion": 1,
    "focus": ["what the developer asked to concentrate on"]
  },
  "cases": [
    {
      "id": "T1",
      "title": "The behaviour being proven",
      "kind": "change | regression | finding-check | edge | focus",
      "area": "Mobile app",
      "platform": "Android emulator",
      "why": "Which changed code, neighbour, finding or request this comes from",
      "steps": ["…", "…"],
      "expected": "Observable result, from intended behaviour",
      "tools": ["Maestro"],
      "needs": "Accounts, data, environment",
      "effect": "reads | writes",
      "environment": "required when effect is writes"
    }
  ]
}
```

## decisions.json (exported by the test plan page)

```json
{
  "type": "aapr-plan-decisions",
  "pr": { "repo": "org/repo", "number": 214, "headSha": "3f9c2ab71d04" },
  "planVersion": 1,
  "approvedAll": false,
  "focus": "free text from the developer",
  "cases": { "T1": { "decision": "approve | improve | bug | drop | undecided", "note": "" } },
  "addedCases": ["free text for a missing case"]
}
```

Check `pr.headSha` and `planVersion` against the plan you sent. If they differ, the decisions are for an older plan: say so and ask.

## report.json

```json
{
  "meta": {
    "title": "Short name of the change",
    "pr": { "repo": "", "number": 0, "url": "", "head": "", "base": "", "headSha": "" },
    "generatedAt": "YYYY-MM-DD",
    "reviewer": "who or what reviewed",
    "skillVersion": "1.0.0",
    "focus": [],
    "scope": { "files": 0, "additions": 0, "deletions": 0,
               "areas": [ { "name": "Backend", "files": 0, "additions": 0, "deletions": 0, "note": "" } ] },
    "environment": { "target": "Local | Preview | Staging", "build": "", "api": "", "devices": [], "data": "", "leftBehind": "" },
    "tools": [ { "name": "", "version": "", "source": "", "advisoryCheck": "" } ],
    "baseline": [ { "check": "Unit tests", "head": "", "base": "", "note": "" } ]
  },
  "summary": {
    "verdict": "approve | approve-with-changes | changes-required | blocked",
    "headline": "One sentence",
    "points": ["3 to 5 lines"],
    "notRun": ["platforms or cases not covered"]
  },
  "findings": [
    {
      "id": "F1",
      "severity": "high | medium | low | info",
      "area": "Backend",
      "title": "",
      "status": "read-only | confirmed-by-run | new-from-run | disproved",
      "where": { "path": "", "line": 0, "url": "permalink at headSha" },
      "body": "",
      "code": "optional snippet",
      "fix": "optional suggested fix",
      "comment": "optional exact PR comment text; built from title, body and fix when absent",
      "tests": ["T2"],
      "evidence": ["E5"]
    }
  ],
  "tests": [
    {
      "id": "T1",
      "title": "",
      "kind": "change | regression | finding-check | edge | focus",
      "origin": "generated | user",
      "status": "pass | fail | blocked | skipped",
      "reason": "required unless pass",
      "platform": "", "area": "",
      "steps": [], "expected": "", "actual": "",
      "findings": ["F1"], "evidence": ["E1"]
    }
  ],
  "evidence": [
    {
      "id": "E1",
      "type": "image | video | log",
      "source": "device | emulator | simulator | browser | desktop (image, video) · terminal | api (log)",
      "src": "evidence/T1-loans-list.png (relative to report.json; image and video)",
      "text": "log content (log only)",
      "caption": "What it shows and why it matters",
      "alt": "optional text alternative",
      "test": "T1",
      "platform": "",
      "layout": "wide (optional, for landscape captures)"
    }
  ]
}
```

Validation enforced by `build.py`:

- A `confirmed-by-run` or `new-from-run` finding must link a test or evidence.
- A `fail`, `blocked` or `skipped` test must give a reason.
- Every linked id must exist; media files must exist and be non-empty.
- Text that looks like a credential stops the build.
- Every evidence item needs a `source`. Images and videos must come from a real `device`, `emulator`, `simulator`, `browser` or `desktop` capture. Anything marked simulated, mock, preview or generated stops the build: such files must not exist.
- Warnings: `pass`/`fail` with no evidence, `high` finding never run, tool with no version or advisory check, plan with no regression case.

`--embed-media` inlines images and videos up to `--max-embed-mb` (default 8) as data URIs so the report is one file. Larger files stay as relative links: ship them next to the report.
