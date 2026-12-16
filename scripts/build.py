#!/usr/bin/env python3
"""Build the two HTML pages of ai-advanced-pr-review from JSON data.

    python3 build.py plan   --data plan.json   --out test-plan.html
    python3 build.py report --data report.json --out report.html [--embed-media] [--max-embed-mb 8]
    python3 build.py check  --data report.json            # validate only

Standard library only. Reads local files, writes one HTML file, makes no network calls.
Exit codes: 0 ok, 1 validation errors, 2 usage or file errors.
"""
import argparse
import base64
import json
import mimetypes
import os
import re
import sys
from typing import NoReturn

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "..", "assets")
TEMPLATES = {
    "plan": ("test-plan.template.html", "/*PLAN_DATA*/{}"),
    "report": ("report.template.html", "/*REPORT_DATA*/{}"),
}
SEVERITIES = {"high", "medium", "low", "info"}
FINDING_STATUS = {"confirmed-by-run", "new-from-run", "read-only", "disproved"}
TEST_STATUS = {"pass", "fail", "blocked", "skipped"}
KINDS = {"change", "regression", "finding-check", "edge", "focus"}
VERDICTS = {"approve", "approve-with-changes", "changes-required", "blocked"}
EVIDENCE_TYPES = {"image", "video", "log"}
MEDIA_SOURCES = {"device", "emulator", "simulator", "browser", "desktop"}
LOG_SOURCES = {"terminal", "api"}
MEDIA_EXT = {
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
    ".gif": "image/gif", ".svg": "image/svg+xml", ".mp4": "video/mp4", ".webm": "video/webm",
    ".mov": "video/quicktime",
}
# Shapes that look like credentials. A hit stops the build: evidence and text must be redacted first.
SECRET_PATTERNS = [
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "private key block"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "AWS access key id"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"), "GitHub token"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{40,}\b"), "GitHub fine-grained token"),
    (re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b"), "Slack token"),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{24,}\b"), "API secret key"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"), "JSON web token"),
    (re.compile(r"\b(?:mongodb(?:\+srv)?|postgres(?:ql)?|mysql|redis|amqp)://[^\s:/@]+:[^\s@]+@"), "connection string with password"),
]


def fail(msg, code=2) -> NoReturn:
    sys.stderr.write("build.py: " + msg + "\n")
    sys.exit(code)


def load(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except OSError as exc:
        fail("cannot read %s: %s" % (path, exc))
    except ValueError as exc:
        fail("%s is not valid JSON: %s" % (path, exc))


def ids(items, label, errors):
    seen = {}
    for i, item in enumerate(items):
        ident = item.get("id") if isinstance(item, dict) else None
        if not ident or not isinstance(ident, str):
            errors.append("%s[%d] has no id" % (label, i))
        elif ident in seen:
            errors.append("%s id %s is used twice" % (label, ident))
        else:
            seen[ident] = item
    return seen


def need(item, fields, label, errors):
    for field in fields:
        if item.get(field) in (None, "", []):
            errors.append("%s %s is missing %s" % (label, item.get("id", "?"), field))


def one_of(item, field, allowed, label, errors, required=True):
    value = item.get(field)
    if value is None and not required:
        return
    if value not in allowed:
        errors.append("%s %s has %s=%r; allowed: %s" % (label, item.get("id", "?"), field, value, ", ".join(sorted(allowed))))


def refs(item, field, known, label, errors):
    for ref in item.get(field) or []:
        if ref not in known:
            errors.append("%s %s links to unknown %s %s" % (label, item.get("id", "?"), field, ref))


def validate_plan(data):
    errors, warnings = [], []
    cases = data.get("cases")
    if not isinstance(cases, list) or not cases:
        return ["plan has no cases"], warnings
    ids(cases, "case", errors)
    for case in cases:
        need(case, ["title", "steps", "expected", "why"], "case", errors)
        one_of(case, "kind", KINDS, "case", errors)
        one_of(case, "effect", {"reads", "writes"}, "case", errors)
        if case.get("effect") == "writes" and not case.get("environment"):
            errors.append("case %s writes data but names no environment" % case.get("id"))
    kinds = {c.get("kind") for c in cases}
    if "regression" not in kinds:
        warnings.append("no regression case: say why in the chat or add one")
    if not (data.get("meta") or {}).get("pr"):
        warnings.append("meta.pr is empty")
    return errors, warnings


def validate_report(data):
    errors, warnings = [], []
    summary = data.get("summary") or {}
    if summary.get("verdict") not in VERDICTS:
        errors.append("summary.verdict must be one of: " + ", ".join(sorted(VERDICTS)))
    if not summary.get("headline"):
        errors.append("summary.headline is missing")
    findings = data.get("findings") or []
    tests = data.get("tests") or []
    evidence = data.get("evidence") or []
    f_ids, t_ids, e_ids = ids(findings, "finding", errors), ids(tests, "test", errors), ids(evidence, "evidence", errors)
    for name in set(f_ids) & set(t_ids) | set(f_ids) & set(e_ids) | set(t_ids) & set(e_ids):
        errors.append("id %s is used in more than one list" % name)

    for f in findings:
        need(f, ["title", "body"], "finding", errors)
        one_of(f, "severity", SEVERITIES, "finding", errors)
        one_of(f, "status", FINDING_STATUS, "finding", errors)
        refs(f, "tests", t_ids, "finding", errors)
        refs(f, "evidence", e_ids, "finding", errors)
        if f.get("status") in ("confirmed-by-run", "new-from-run") and not (f.get("tests") or f.get("evidence")):
            errors.append("finding %s claims a real run but links no test or evidence" % f.get("id"))
        if f.get("status") == "read-only" and f.get("severity") == "high":
            warnings.append("finding %s is high severity but was never run: run it or say why not" % f.get("id"))
    for t in tests:
        need(t, ["title"], "test", errors)
        one_of(t, "status", TEST_STATUS, "test", errors)
        one_of(t, "kind", KINDS, "test", errors, required=False)
        refs(t, "findings", f_ids, "test", errors)
        refs(t, "evidence", e_ids, "test", errors)
        if t.get("status") in ("fail", "blocked", "skipped") and not t.get("reason"):
            errors.append("test %s is %s but gives no reason" % (t.get("id"), t.get("status")))
        if t.get("status") in ("pass", "fail") and not t.get("evidence"):
            warnings.append("test %s is %s with no evidence linked" % (t.get("id"), t.get("status")))
    for e in evidence:
        one_of(e, "type", EVIDENCE_TYPES, "evidence", errors)
        if e.get("kind") == "simulated" or e.get("source") in ("simulated", "mock", "preview", "generated"):
            errors.append("evidence %s is simulated: only real device, emulator, simulator, browser or desktop captures are allowed. Remove it and delete the file." % e.get("id"))
        else:
            one_of(e, "source", LOG_SOURCES | MEDIA_SOURCES if e.get("type") == "log" else MEDIA_SOURCES, "evidence", errors)
        if e.get("type") == "log":
            need(e, ["text"], "evidence", errors)
        else:
            need(e, ["src"], "evidence", errors)
        need(e, ["caption"], "evidence", errors)
        if e.get("test") and e["test"] not in t_ids:
            errors.append("evidence %s points at unknown test %s" % (e.get("id"), e["test"]))
    for tool in (data.get("meta") or {}).get("tools") or []:
        if not tool.get("version"):
            warnings.append("tool %s has no version recorded" % tool.get("name"))
        if not tool.get("advisoryCheck"):
            warnings.append("tool %s has no advisory check recorded" % tool.get("name"))
    return errors, warnings


def scan_secrets(data):
    text = json.dumps(data)
    return sorted({label for pattern, label in SECRET_PATTERNS if pattern.search(text)})


def embed_media(data, base_dir, max_bytes):
    notes = []
    for item in data.get("evidence") or []:
        src = item.get("src")
        if item.get("type") == "log" or not src or re.match(r"^(https?:|data:)", src):
            continue
        path = os.path.normpath(os.path.join(base_dir, src))
        ext = os.path.splitext(path)[1].lower()
        mime = MEDIA_EXT.get(ext) or mimetypes.guess_type(path)[0]
        if not os.path.isfile(path):
            notes.append("evidence %s: file not found: %s" % (item.get("id"), src))
            continue
        if not mime or not mime.startswith(("image/", "video/")):
            notes.append("evidence %s: unsupported media type for %s" % (item.get("id"), src))
            continue
        size = os.path.getsize(path)
        if size == 0:
            notes.append("evidence %s: %s is empty" % (item.get("id"), src))
            continue
        if size > max_bytes:
            notes.append("evidence %s: %s is %.1f MB, left as a link (ship the file next to the report)" % (item.get("id"), src, size / 1048576.0))
            continue
        with open(path, "rb") as fh:
            item["src"] = "data:%s;base64,%s" % (mime, base64.b64encode(fh.read()).decode("ascii"))
    return notes


def check_media(data, base_dir):
    notes = []
    for item in data.get("evidence") or []:
        src = item.get("src")
        if item.get("type") == "log" or not src or re.match(r"^(https?:|data:)", src):
            continue
        path = os.path.normpath(os.path.join(base_dir, src))
        if not os.path.isfile(path):
            notes.append("evidence %s: file not found: %s" % (item.get("id"), src))
        elif os.path.getsize(path) == 0:
            notes.append("evidence %s: %s is empty" % (item.get("id"), src))
    return notes


def render(kind, data, out_path):
    name, marker = TEMPLATES[kind]
    path = os.path.join(ASSETS, name)
    try:
        with open(path, encoding="utf-8") as fh:
            template = fh.read()
    except OSError as exc:
        fail("cannot read template %s: %s" % (path, exc))
    if marker not in template:
        fail("template %s has no %s marker" % (name, marker))
    # "</" must not appear inside a <script> block; "<!--" would open an HTML comment state.
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/").replace("<!--", "<\\!--")
    html = template.replace(marker, payload)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(html)
    return len(html.encode("utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("kind", choices=["plan", "report", "check"])
    parser.add_argument("--data", required=True, help="JSON file (see references/schemas.md)")
    parser.add_argument("--out", help="HTML file to write")
    parser.add_argument("--embed-media", action="store_true", help="inline images and small videos as data URIs (one portable file)")
    parser.add_argument("--max-embed-mb", type=float, default=8.0, help="largest single file to inline (default 8)")
    parser.add_argument("--allow-secret-shapes", action="store_true", help="build even if text looks like a credential (only after checking by hand)")
    args = parser.parse_args()

    data = load(args.data)
    kind = args.kind
    if kind == "check":
        kind = "plan" if "cases" in data and "findings" not in data else "report"
    errors, warnings = validate_plan(data) if kind == "plan" else validate_report(data)
    base_dir = os.path.dirname(os.path.abspath(args.data))

    secrets = scan_secrets(data)
    if secrets and not args.allow_secret_shapes:
        errors.append("text looks like it contains: %s. Redact it, then rebuild." % ", ".join(secrets))
    if kind == "report":
        media_notes = embed_media(data, base_dir, int(args.max_embed_mb * 1048576)) if (args.embed_media and args.kind != "check") else check_media(data, base_dir)
        for note in media_notes:
            (errors if "not found" in note or "is empty" in note else warnings).append(note)

    for w in warnings:
        sys.stderr.write("warning: " + w + "\n")
    if errors:
        for e in errors:
            sys.stderr.write("error: " + e + "\n")
        sys.exit(1)
    if args.kind == "check":
        print("ok: %s data is valid (%d warning%s)" % (kind, len(warnings), "" if len(warnings) == 1 else "s"))
        return
    if not args.out:
        fail("--out is required")
    size = render(kind, data, args.out)
    print("wrote %s (%.0f KB, %d warning%s)" % (args.out, size / 1024.0, len(warnings), "" if len(warnings) == 1 else "s"))


if __name__ == "__main__":
    main()
