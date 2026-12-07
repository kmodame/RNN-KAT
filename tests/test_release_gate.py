"""Release gate for the GRU known-answer test generator.

Run:  pytest -v tests/
Set REQUIRE_TORCH=1 (as CI does) to fail, rather than skip, when PyTorch is missing.

What it checks:
  1. The page loads offline: no console errors, no request leaves file://.
  2. Every configuration passes the page's own linear-range / method checks at its defaults.
  3. Package contents: weights.npz has PyTorch's shapes, the CSVs reproduce it bit for bit,
     the zip the download button builds is valid.
  4. run_test.py: torch.nn.GRU loaded from weights.npz reproduces expected_h.csv (PASS),
     and a captured file with a small error is rejected (FAIL).
  5. fit_tau.py recovers the programmed w and b from the expected sigmoid records.
  6. UI: dragging across the Bode plot moves the frequency cursor over many tones.
"""
import csv
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import zipfile

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import generate_packages as gp  # noqa: E402

NAMES = [c[0] for c in gp.CONFIGS]
SIG = [c[0] for c in gp.CONFIGS if c[1] == "sig"]


def torch_available():
    try:
        import torch  # noqa: F401
        return True
    except ImportError:
        return False


needs_torch = pytest.mark.skipif(not torch_available() and os.environ.get("REQUIRE_TORCH") != "1",
                                 reason="PyTorch not installed (set REQUIRE_TORCH=1 to make this an error)")


@pytest.fixture(scope="session")
def pkgs(tmp_path_factory):
    out = tmp_path_factory.mktemp("packages")
    return out, gp.generate(out)


def run(script, cwd, *args):
    return subprocess.run([sys.executable, script, *args], cwd=cwd, capture_output=True, text=True, timeout=600)


def test_page_loads_offline(pkgs):
    page = pkgs[1]["_page"]
    assert page["console_errors"] == []
    assert page["external_requests"] == [], "the page must not fetch anything (fonts, scripts, analytics)"


def test_no_web_fonts_or_remote_urls_in_source():
    src = (gp.ROOT / "index.html").read_text(encoding="utf-8")
    assert "fonts.googleapis" not in src
    for tag in re.findall(r"<(?:link|script|img)[^>]+(?:href|src)=\"https?://[^\"]+\"", src):
        pytest.fail("remote resource in index.html: " + tag)


@pytest.mark.parametrize("name", NAMES)
def test_page_checks_pass_at_defaults(pkgs, name):
    s = pkgs[1][name]
    assert s["ok"], "%s: %s" % (name, " / ".join(s["checks"]))


@pytest.mark.parametrize("name", NAMES)
def test_weights_layout(pkgs, name):
    d = pkgs[0] / name
    g = pkgs[1][name]["globals"]
    I, H = g["I"], g["H"]
    w = np.load(d / "weights.npz")
    assert w["weight_ih_l0"].shape == (3 * H, I) and w["weight_ih_l0"].dtype == np.float32
    assert w["weight_hh_l0"].shape == (3 * H, H)
    assert w["bias_ih_l0"].shape == (3 * H,) and w["bias_hh_l0"].shape == (3 * H,)
    assert not w["bias_hh_l0"][: 2 * H].any(), "bias_hh for r and z must be 0 (all bias lives in bias_ih)"

    def csv_mat(f):
        rows = list(csv.reader(open(d / "weights_csv" / f)))[1:]
        return np.array([[np.float32(v) for v in r[1:]] for r in rows], dtype=np.float32)

    for gi, gate in enumerate("rzh"):
        assert np.array_equal(csv_mat("W_%s.csv" % gate), w["weight_ih_l0"][gi * H:(gi + 1) * H])
        assert np.array_equal(csv_mat("U_%s.csv" % gate), w["weight_hh_l0"][gi * H:(gi + 1) * H])
        assert np.array_equal(csv_mat("b_%s.csv" % gate)[:, 0], w["bias_ih_l0"][gi * H:(gi + 1) * H])
    assert np.array_equal(csv_mat("b_hn.csv")[:, 0], w["bias_hh_l0"][2 * H:])


@pytest.mark.parametrize("name", NAMES)
def test_zip_is_valid(pkgs, name):
    z = zipfile.ZipFile(io.BytesIO((pkgs[0] / (name + ".zip")).read_bytes()))
    assert z.testzip() is None
    assert sorted(n[4:] for n in z.namelist()) == sorted(pkgs[1][name]["files"])
    assert z.read("pkg/run_test.py") == (pkgs[0] / name / "run_test.py").read_bytes()


@pytest.mark.parametrize("name", NAMES)
def test_readme_names_version(pkgs, name):
    text = (pkgs[0] / name / "README.md").read_text()
    assert pkgs[1][name]["generator_version"] in text


@needs_torch
@pytest.mark.parametrize("name", NAMES)
def test_run_test_pytorch(pkgs, name):
    r = run("run_test.py", pkgs[0] / name)
    assert r.returncode == 0 and "PASS" in r.stdout, r.stdout + r.stderr


@pytest.mark.parametrize("name", ["mac", "state-update", "rdyn-cascade"])
def test_run_test_rejects_wrong_output(pkgs, name, tmp_path):
    d = pkgs[0] / name
    good = run("run_test.py", d, str(d / "expected_h.csv"))
    assert good.returncode == 0, good.stdout + good.stderr
    lines = (d / "expected_h.csv").read_text().splitlines()
    i = len(lines) // 2
    cells = lines[i].split(",")
    cells[-1] = repr(float(cells[-1]) + 5e-3)  # one sample off by 5e-3, above the 1e-3 default tolerance
    lines[i] = ",".join(cells)
    bad = tmp_path / "captured.csv"
    bad.write_text("\n".join(lines) + "\n")
    r = run("run_test.py", d, str(bad))
    assert r.returncode == 1 and "FAIL" in r.stdout, r.stdout + r.stderr


@pytest.mark.parametrize("name", SIG)
def test_fit_tau_recovers_programmed_weights(pkgs, name):
    d = pkgs[0] / name
    r = run("fit_tau.py", d)
    assert r.returncode == 0 and "PASS" in r.stdout, r.stdout + r.stderr
    cfg = json.loads((d / "test.json").read_text())
    m = re.search(r"w = (\S+) \(expected (\S+)\),\s+b = (\S+) \(expected (\S+)\)", r.stdout)
    assert m, r.stdout
    w, b = float(m.group(1)), float(m.group(3))
    assert abs(w - cfg["w"]) < 1e-3 and abs(b - cfg["b"]) < 1e-3
    assert (d / "fit_results.csv").exists()


def test_bode_cursor_follows_a_drag():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser, page, log = gp.open_page(p)
        page.evaluate("() => { localStorage.clear(); }")
        page.reload()
        page.wait_for_function("() => window.__kat !== undefined")
        page.click("#tab-state")
        page.wait_for_selector("#state-mag")
        page.locator("#state-mag").scroll_into_view_if_needed()
        box = page.locator("#state-mag").bounding_box()
        y = box["y"] + box["height"] / 2
        page.mouse.move(box["x"] + 70, y)
        page.mouse.down()
        for k in range(1, 31):
            page.mouse.move(box["x"] + 70 + (box["width"] - 90) * k / 30, y)
        page.mouse.up()
        last = int(page.locator("#state-cur").input_value())
        n = int(page.locator("#state-cur").get_attribute("max"))
        assert last >= n - 1, "cursor stopped at tone %d of %d during the drag" % (last, n)
        assert page.locator("#state-mag").count() == 1
        assert log["errors"] == []
        browser.close()


def test_tone_slider_follows_a_drag():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser, page, log = gp.open_page(p)
        page.evaluate("() => { localStorage.clear(); }")
        page.reload()
        page.wait_for_function("() => window.__kat !== undefined")
        page.click("#tab-state")
        slider = page.locator("#state-cur")
        slider.scroll_into_view_if_needed()
        box = slider.bounding_box()
        y = box["y"] + box["height"] / 2
        page.mouse.move(box["x"] + box["width"] / 2, y)
        page.mouse.down()
        for k in range(1, 31):
            page.mouse.move(box["x"] + box["width"] / 2 + (box["width"] / 2 + 20) * k / 30, y)
        page.mouse.up()
        n = int(page.locator("#state-cur").get_attribute("max"))
        assert page.evaluate("() => window.__kat.PS.state.cursor") == n, "slider drag stopped before the last tone"
        assert log["errors"] == []
        browser.close()
