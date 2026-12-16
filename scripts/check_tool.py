#!/usr/bin/env python3
"""Ask OSV (https://osv.dev) whether a specific tool version has known vulnerabilities.

    python3 check_tool.py npm @playwright/test 1.66.0
    python3 check_tool.py PyPI pip-audit 2.9.0
    python3 check_tool.py --purl pkg:npm/%40playwright/test@1.66.0

Run it before installing or running any tool that is not already part of the project.
Only the package name, ecosystem and version are sent; nothing about the project leaves the machine.

Exit codes: 0 no known vulnerability, 1 at least one found, 2 could not check
(treat 2 as "not verified", never as "clean").

OSV does not cover every install channel. Tools shipped only as a binary, a Homebrew tap
or a shell installer may have no OSV record: for those also read the project's own
security advisories page and release notes, and record the result as "not in OSV".
"""
import argparse
import json
import sys
import urllib.error
import urllib.request

API = "https://api.osv.dev/v1/query"
ECOSYSTEMS = ["npm", "PyPI", "Go", "crates.io", "Maven", "RubyGems", "Pub", "NuGet", "Packagist", "Hex", "GitHub Actions", "Homebrew"]


def query(body, timeout):
    vulns, token = [], None
    for _ in range(20):
        payload = dict(body)
        if token:
            payload["page_token"] = token
        req = urllib.request.Request(API, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json", "User-Agent": "ai-advanced-pr-review"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        vulns.extend(data.get("vulns") or [])
        token = data.get("next_page_token")
        if not token:
            break
    return vulns


def fixed_versions(vuln, name):
    out = []
    for affected in vuln.get("affected") or []:
        pkg = (affected.get("package") or {}).get("name")
        if name and pkg and pkg.lower() != name.lower():
            continue
        for rng in affected.get("ranges") or []:
            for event in rng.get("events") or []:
                if event.get("fixed"):
                    out.append(event["fixed"])
    return sorted(set(out))


def severity(vuln):
    db = vuln.get("database_specific") or {}
    if db.get("severity"):
        return str(db["severity"]).upper()
    return "MALWARE" if str(vuln.get("id", "")).startswith("MAL-") else "UNRATED"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("ecosystem", nargs="?", help="one of: " + ", ".join(ECOSYSTEMS))
    parser.add_argument("name", nargs="?")
    parser.add_argument("version", nargs="?")
    parser.add_argument("--purl", help="package URL with version, instead of the three positional arguments")
    parser.add_argument("--json", action="store_true", help="print machine-readable output")
    parser.add_argument("--timeout", type=float, default=15.0)
    args = parser.parse_args()

    if args.purl:
        body, label, name = {"package": {"purl": args.purl}}, args.purl, None
    elif args.ecosystem and args.name and args.version:
        if args.ecosystem not in ECOSYSTEMS:
            sys.stderr.write("check_tool.py: unknown ecosystem %r (case matters). Known: %s\n" % (args.ecosystem, ", ".join(ECOSYSTEMS)))
            sys.exit(2)
        body = {"package": {"name": args.name, "ecosystem": args.ecosystem}, "version": args.version}
        label, name = "%s %s@%s" % (args.ecosystem, args.name, args.version), args.name
    else:
        parser.print_usage(sys.stderr)
        sys.exit(2)

    try:
        vulns = query(body, args.timeout)
    except (urllib.error.URLError, OSError, ValueError) as exc:
        sys.stderr.write("check_tool.py: could not reach OSV for %s: %s\nResult: NOT VERIFIED. Do not record this tool as clean.\n" % (label, exc))
        sys.exit(2)

    rows = [{"id": v.get("id"), "aliases": v.get("aliases") or [], "severity": severity(v), "summary": (v.get("summary") or "").strip(), "fixed": fixed_versions(v, name), "withdrawn": bool(v.get("withdrawn"))} for v in vulns]
    rows = [r for r in rows if not r["withdrawn"]]
    if args.json:
        print(json.dumps({"query": label, "source": "osv.dev", "vulnerabilities": rows}, indent=2))
    elif not rows:
        print("%s: no known vulnerability in OSV for this exact version." % label)
        print("This says nothing about versions published in the last few days, or about tools OSV does not track.")
    else:
        print("%s: %d known vulnerabilit%s" % (label, len(rows), "y" if len(rows) == 1 else "ies"))
        for r in rows:
            cve = next((a for a in r["aliases"] if a.startswith("CVE-")), "")
            print("- %s %s[%s] %s" % (r["id"], (cve + " ") if cve else "", r["severity"], r["summary"] or "(no summary)"))
            print("  fixed in: %s" % (", ".join(r["fixed"]) if r["fixed"] else "no fixed version listed"))
        print("Use a version at or above every fix, or choose another tool. If any entry starts with MAL-, do not install it at all.")
    sys.exit(1 if rows else 0)


if __name__ == "__main__":
    main()
