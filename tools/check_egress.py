#!/usr/bin/env python3
"""CONSTRAINTS C-2, C-3, C-4, C-9: the app calls no outside host unless someone approved it.

Stdlib only, so it runs before `uv sync`. Exit 1 on any finding.
"""

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
URL = re.compile(r"https?://([A-Za-z0-9.-]+)")

# C-2 allow list. Each host needs a reason. Links the user clicks are fine; the CSP (connect-src, img-src
# 'self') stops the page from loading anything from them.
ALLOWED_HOSTS = {
    "wa.me": "WhatsApp link the user taps (COM-01); never fetched",
    "localhost": "examples and local tests",
    "127.0.0.1": "examples and local tests",
}
# Vendored libraries carry licence and docs URLs in comments; the CSP blocks any load from them at run time.
SKIP_DIRS = {"vendor", "__pycache__", "migrations"}
C2_PLACES = [ROOT / "tracker/templates", ROOT / "tracker/static", ROOT / "config"]

HTTP_MODULES = {
    "urllib.request",
    "http.client",
    "requests",
    "httpx",
    "aiohttp",
    "urllib3",
    "socket",
    "ftplib",
    "smtplib",
}
C3_ALLOWED = {ROOT / "tracker/delivery.py"}  # the only outbound path (ADR-007)

DENY_PACKAGES = re.compile(
    r'^name = "([^"]*(sentry|posthog|mixpanel|segment|analytics|datadog|newrelic|opentelemetry|bugsnag|rollbar|'
    r'honeybadger|amplitude|firebase|crashlytics|telemetry)[^"]*)"',
    re.M | re.I,
)


def files(base: Path, suffixes):
    for path in base.rglob("*"):
        if path.is_file() and path.suffix in suffixes and not SKIP_DIRS & set(path.relative_to(ROOT).parts):
            yield path


def main() -> int:
    problems = []
    for base in C2_PLACES:
        for path in files(base, {".html", ".js", ".mjs", ".css", ".py", ".json"}):
            for n, line in enumerate(path.read_text(errors="replace").splitlines(), 1):
                for host in URL.findall(line):
                    if host not in ALLOWED_HOSTS and not host.endswith(".example"):
                        problems.append(f"C-2 {path.relative_to(ROOT)}:{n}: outside host {host}")
    for path in [*files(ROOT / "tracker", {".py"}), *files(ROOT / "config", {".py"})]:
        if path in C3_ALLOWED:
            continue
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module] + [f"{node.module}.{a.name}" for a in node.names]
            for name in names:
                if name in HTTP_MODULES or name.split(".")[0] in HTTP_MODULES - {
                    "urllib.request",
                    "http.client",
                }:
                    problems.append(f"C-3 {path.relative_to(ROOT)}:{node.lineno}: imports {name}")
    lock = ROOT / "uv.lock"
    if lock.exists():
        for match in DENY_PACKAGES.finditer(lock.read_text()):
            problems.append(f"C-4 uv.lock: telemetry-like package {match.group(1)}")
    for compose in ROOT.glob("compose*.y*ml"):
        for n, line in enumerate(compose.read_text().splitlines(), 1):
            port = re.match(r'\s*-\s*"?(\S+:\d+(?::\d+)?)"?\s*$', line)
            if (
                port
                and re.match(r"[\d.]*:?\d+:\d+$", port.group(1))
                and not port.group(1).startswith("127.0.0.1:")
            ):
                problems.append(f"C-9 {compose.name}:{n}: port {port.group(1)} is not bound to 127.0.0.1")
    for p in problems:
        print(p)
    print(f"check_egress: {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
