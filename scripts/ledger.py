#!/usr/bin/env python3
"""Ledger of everything one review run starts or creates, so cleanup removes that and nothing else.

Several reviews can run at once on one machine (other PRs, other projects, other agents).
Cleanup must never work from "what is running now" or from name patterns. It works from this
ledger: record each thing the moment you start or create it, and at the end remove only what
is recorded and can still be proven to be the same thing.

    python3 ledger.py --file <work>/ledger.json init --project /path/to/repo --pr 214
    python3 ledger.py --file <work>/ledger.json add process  --pid 4242 --note "web dev server" --port 5180
    python3 ledger.py --file <work>/ledger.json add emulator --serial emulator-5562 --pid 5310 --note "Pixel 8 API 35"
    python3 ledger.py --file <work>/ledger.json add worktree --path /tmp/run-ab12/base --note "base branch baseline"
    python3 ledger.py --file <work>/ledger.json add path     --path /tmp/run-ab12 --note "working folder"
    python3 ledger.py --file <work>/ledger.json add tab      --ref 1548130080 --note "dashboard, logged in as test admin"
    python3 ledger.py --file <work>/ledger.json add install  --ref "npm:@playwright/test@1.66.0" --path /tmp/run-ab12/node_modules
    python3 ledger.py --file <work>/ledger.json add remote   --ref "staging: 2 reminders on test account" --note "tell the developer"
    python3 ledger.py --file <work>/ledger.json keep --path /path/to/repo/pr-review/214-3f9c2ab/report.html
    python3 ledger.py --file <work>/ledger.json list        # inventory to show the developer before cleanup
    python3 ledger.py --file <work>/ledger.json verify      # which entries are still present and still ours

This script never stops or deletes anything. It records and checks; the agent acts, after the
developer confirms. Standard library only, no network.

A process entry stores the pid together with its start time and command line. `verify` reports
a process as "ours" only when all three still match, so a pid reused by another program, or a
same-named process started by someone else, is never mistaken for this run's.
"""
import argparse
import json
import os
import subprocess
import sys
import time
import uuid
from typing import NoReturn

KINDS = ["process", "emulator", "simulator", "worktree", "path", "tab", "install", "remote"]


def die(msg) -> NoReturn:
    sys.stderr.write("ledger.py: " + msg + "\n")
    sys.exit(2)


def load(path):
    if not os.path.isfile(path):
        die("no ledger at %s (run init first)" % path)
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def save(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
    os.replace(tmp, path)


def proc_info(pid):
    """Return (start_time, command) for a live pid, or None."""
    try:
        out = subprocess.run(["ps", "-p", str(pid), "-o", "lstart=", "-o", "command="], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    line = out.stdout.strip()
    if out.returncode != 0 or not line:
        return None
    parts = line.split(None, 5)  # lstart is five fields: Wed Dec 16 17:17:45 2026
    if len(parts) < 6:
        return (" ".join(parts[:5]), "")
    return (" ".join(parts[:5]), parts[5])


def real(path):
    return os.path.realpath(os.path.abspath(os.path.expanduser(path)))


def inside(child, parent):
    child, parent = real(child), real(parent)
    return child == parent or child.startswith(parent.rstrip(os.sep) + os.sep)


def size_of(path):
    if os.path.isfile(path):
        return os.path.getsize(path)
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(root, name))
            except OSError:
                pass
    return total


def human(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return "%.0f %s" % (n, unit) if unit in ("B", "KB") else "%.1f %s" % (n, unit)
        n /= 1024.0


def cmd_init(args):
    if os.path.exists(args.file):
        die("ledger already exists at %s; one ledger per review run" % args.file)
    data = {"run": uuid.uuid4().hex[:8], "project": real(args.project) if args.project else None, "pr": args.pr,
            "created": time.strftime("%Y-%m-%dT%H:%M:%S"), "keep": [], "entries": []}
    os.makedirs(os.path.dirname(os.path.abspath(args.file)), exist_ok=True)
    save(args.file, data)
    print("run %s: ledger created at %s" % (data["run"], args.file))


def cmd_add(args):
    data = load(args.file)
    entry = {"id": len(data["entries"]) + 1, "kind": args.kind, "note": args.note or "", "added": time.strftime("%Y-%m-%dT%H:%M:%S"),
             "preexisting": bool(args.preexisting)}
    if args.pid is not None:
        info = proc_info(args.pid)
        if not info:
            die("pid %s is not running; record a process right after starting it" % args.pid)
        entry.update({"pid": args.pid, "started": info[0], "command": info[1]})
    if args.kind == "process" and args.pid is None:
        die("a process entry needs --pid")
    if args.kind in ("emulator", "simulator") and not args.serial:
        die("an %s entry needs --serial (device serial or UDID)" % args.kind)
    if args.kind in ("worktree", "path") and not args.path:
        die("a %s entry needs --path" % args.kind)
    if args.kind in ("tab", "install", "remote") and not args.ref:
        die("a %s entry needs --ref" % args.kind)
    if args.path:
        entry["path"] = real(args.path)
        for kept in data["keep"]:
            if inside(kept, entry["path"]):
                die("%s contains the kept report %s; never register a folder that holds the report" % (entry["path"], kept))
    for key in ("serial", "ref", "port"):
        if getattr(args, key) is not None:
            entry[key] = getattr(args, key)
    data["entries"].append(entry)
    save(args.file, data)
    print("recorded #%d %s %s" % (entry["id"], entry["kind"], entry.get("path") or entry.get("serial") or entry.get("ref") or entry.get("pid")))


def cmd_keep(args):
    data = load(args.file)
    path = real(args.path)
    for entry in data["entries"]:
        if entry.get("path") and inside(path, entry["path"]):
            die("%s is inside recorded entry #%d (%s); move the report out of anything that will be deleted" % (path, entry["id"], entry["path"]))
    if path not in data["keep"]:
        data["keep"].append(path)
    save(args.file, data)
    print("will always keep %s" % path)


def state(entry):
    """(status, detail). status: ours | gone | changed | check-by-hand | not-ours"""
    if entry.get("preexisting"):
        return "not-ours", "existed before this run: do not remove"
    if "pid" in entry:
        info = proc_info(entry["pid"])
        if not info:
            return "gone", "process has exited"
        if info[0] != entry.get("started") or info[1] != entry.get("command"):
            return "changed", "pid %s now belongs to a different process: do not touch" % entry["pid"]
        return "ours", "pid %s, started %s" % (entry["pid"], entry["started"])
    if "path" in entry:
        if not os.path.exists(entry["path"]):
            return "gone", "already removed"
        return "ours", human(size_of(entry["path"]))
    return "check-by-hand", "confirm with the tool that owns it"


def cmd_list(args, verify=False):
    data = load(args.file)
    rows = [(e, state(e)) for e in data["entries"]]
    if args.json:
        print(json.dumps({"run": data["run"], "project": data.get("project"), "pr": data.get("pr"), "keep": data["keep"],
                          "entries": [dict(e, status=s[0], detail=s[1]) for e, s in rows]}, indent=2))
        return
    print("Run %s%s%s" % (data["run"], " · " + data["project"] if data.get("project") else "", " · PR " + str(data["pr"]) if data.get("pr") else ""))
    if not rows:
        print("Nothing recorded.")
    for e, (status, detail) in rows:
        target = e.get("path") or e.get("serial") or e.get("ref") or ""
        extra = " port %s" % e["port"] if e.get("port") else ""
        print("#%-2d %-9s %-13s %s%s  %s  [%s]" % (e["id"], e["kind"], status, target, extra, e.get("note", ""), detail))
    for kept in data["keep"]:
        print("KEEP          %s  [%s]" % (kept, "present" if os.path.exists(kept) else "MISSING: build the report before cleanup"))
    if verify:
        bad = [k for k in data["keep"] if not os.path.exists(k)]
        if not data["keep"]:
            print("warning: no report registered with `keep`; register it before cleaning up")
        sys.exit(1 if bad else 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--file", required=True, help="ledger file for this review run")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init"); p.add_argument("--project"); p.add_argument("--pr")
    p = sub.add_parser("add"); p.add_argument("kind", choices=KINDS)
    p.add_argument("--pid", type=int); p.add_argument("--serial"); p.add_argument("--path"); p.add_argument("--ref")
    p.add_argument("--port", type=int); p.add_argument("--note")
    p.add_argument("--preexisting", action="store_true", help="it existed before this run and was only used: never remove")
    p = sub.add_parser("keep"); p.add_argument("--path", required=True)
    p = sub.add_parser("list"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("verify"); p.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.cmd == "init":
        cmd_init(args)
    elif args.cmd == "add":
        cmd_add(args)
    elif args.cmd == "keep":
        cmd_keep(args)
    else:
        cmd_list(args, verify=args.cmd == "verify")


if __name__ == "__main__":
    main()
