#!/usr/bin/env python3
"""Generate known-answer test packages from index.html in headless Chromium.

Opens the page exactly as a user would (file://, no server), builds each test
configuration through the page's own code (window.__kat), and writes every
package to OUT_DIR/<config name>/ together with the zip the download button
would produce and a summary.json of the page's own linear-range checks.

Usage:
  python tests/generate_packages.py [OUT_DIR]      # default: build/packages

Needs: pip install playwright && python -m playwright install chromium
"""
import base64
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
PAGE = ROOT / "index.html"

# (name, test id, global settings, overrides of the test defaults)
SMALL = {"I": 3, "H": 8, "fs": 1000}
LARGE = {"I": 16, "H": 32, "fs": 48000}
CONFIGS = [
    ("mac", "mac", SMALL, {}),
    ("mac-large", "mac", LARGE, {"unit": 21, "inputs": "3, 7, 12-13"}),
    ("state-update", "state", SMALL, {}),
    ("state-reset", "state", SMALL, {"mode": "reset", "amp": 0.03}),
    ("tanh", "tanh", SMALL, {}),
    ("sig-update", "sig", SMALL, {}),
    ("sig-reset", "sig", SMALL, {"mode": "reset"}),
    ("rstat", "rstat", SMALL, {}),
    ("rstat-large", "rstat", LARGE, {"unitA": 9, "unitB": 4, "inputs": "0, 15"}),
    ("rdyn-copy", "rdyn", SMALL, {}),
    ("rdyn-cascade", "rdyn", SMALL, {"mode": "cascade"}),
]

BUILD_JS = """
async ([id, g, over]) => {
  const k = window.__kat;
  k.setG(g); k.defaults(id); k.setPS(id, over);
  const R = k.build(id);
  if (R.err) return { err: R.err };
  const files = k.package(id);
  const b64 = u => { let s = ''; for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000)); return btoa(s); };
  const zipped = k.zip(files.map(f => ({ name: 'pkg/' + f.name, data: f.data })));
  return {
    ok: R.ok, checks: R.checks, obs: R.obs, cols: R.cols, version: k.version,
    files: files.map(f => typeof f.data === 'string' ? { name: f.name, text: f.data } : { name: f.name, b64: b64(f.data) }),
    zip: b64(zipped),
  };
}
"""


def open_page(p):
    """Launch Chromium on index.html; record console errors and any non-file request."""
    browser = p.chromium.launch()
    page = browser.new_page()
    log = {"errors": [], "external": []}
    page.on("console", lambda m: log["errors"].append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: log["errors"].append(str(e)))
    page.on("request", lambda r: log["external"].append(r.url) if not r.url.startswith(("file:", "data:", "blob:", "about:")) else None)
    page.goto(PAGE.as_uri())
    page.wait_for_function("() => window.__kat !== undefined")
    return browser, page, log


def generate(out_dir):
    from playwright.sync_api import sync_playwright

    out_dir = pathlib.Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = {}
    with sync_playwright() as p:
        browser, page, log = open_page(p)
        for name, tid, g, over in CONFIGS:
            res = page.evaluate(BUILD_JS, [tid, g, over])
            if "err" in res:
                raise RuntimeError("%s: %s" % (name, res["err"]))
            d = out_dir / name
            d.mkdir(parents=True, exist_ok=True)
            for f in res["files"]:
                fp = d / f["name"]
                fp.parent.mkdir(parents=True, exist_ok=True)
                if "text" in f:
                    fp.write_text(f["text"], encoding="utf-8", newline="")
                else:
                    fp.write_bytes(base64.b64decode(f["b64"]))
            (out_dir / (name + ".zip")).write_bytes(base64.b64decode(res["zip"]))
            summary[name] = {"test": tid, "globals": g, "overrides": over, "ok": res["ok"],
                             "checks": res["checks"], "observed_units": res["obs"],
                             "driven_inputs": res["cols"], "files": [f["name"] for f in res["files"]],
                             "generator_version": res["version"]}
        browser.close()
    summary["_page"] = {"console_errors": log["errors"], "external_requests": log["external"]}
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    s = generate(sys.argv[1] if len(sys.argv) > 1 else ROOT / "build" / "packages")
    for k, v in s.items():
        if not k.startswith("_"):
            print("%-14s %s  %s" % (k, "ok  " if v["ok"] else "WARN", v["checks"][0]))
    print("console errors:", len(s["_page"]["console_errors"]), " external requests:", len(s["_page"]["external_requests"]))
