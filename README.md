# GRU known-answer test generator

<!-- release -->
**Version 0.9.0-beta** · [Open the tool](https://kmodame.github.io/RNN-KAT/) · [Source](https://github.com/kmodame/RNN-KAT)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24984840.svg)](https://doi.org/10.5281/zenodo.24984840)
<!-- /release -->

A single-file, offline web page that generates **known-answer tests for analog and mixed-signal GRU (gated recurrent unit) circuits**. Contrived weights turn a GRU into circuits with an exact, known response. For each test the page simulates the exact PyTorch GRU equations and exports PyTorch-compatible weights, test inputs, expected outputs and scripts that check a device or model against them.

| Tab | What the contrived weights build | What it checks |
|---|---|---|
| MAC | One unit adds constant inputs: h = tanh(Σ w·c) | Input multiply-accumulate path, column addressing |
| State update | First-order low-pass filter; cutoff set by z (update mode) or DC gain 1/(1−r) (reset mode) | Update and reset paths, z vs 1−z convention |
| tanh activation | Slow triangle sweep, update gate closed: h = tanh(x) | Shape, gain and saturation of the candidate activation |
| Sigmoid activation | Gate driven by one input, candidate stepped by another; τ or settled level gives z or r | Gate sigmoid, W_z / W_r multiplier, bias |
| Recurrent (static) | Unit B copies unit A through U_h[B, A] | Off-diagonal recurrent wiring |
| Recurrent (dynamic) | Unit A filters, unit B copies or filters again (second order) | Recurrent wiring under a dynamic signal |

## Quickstart (one minute)

1. Open the tool (link above), or download `index.html` and open it in any current browser. It needs no server and no network connection.
2. Set the network size (inputs, hidden units) and sample rate at the top.
3. Pick a tab, adjust the settings, and press **Download .zip**.
4. In the unzipped folder:

   ```bash
   pip install numpy torch
   python run_test.py                  # loads weights.npz into torch.nn.GRU, runs input_x.csv, prints PASS/FAIL
   python run_test.py captured.csv     # compares your device's captured output instead (default tolerance 1e-3)
   python fit_tau.py captured.csv      # sigmoid tab only: extracts w and b from step responses
   ```

Each package's own `README.md` explains every file, the equations and conventions used (PyTorch gate order r, z, n; reset applied after U_h; h_t = z·h_(t−1) + (1−z)·h̃_t), and how to adapt them to designs that use the opposite z convention.

## Running the release checks

```bash
pip install -r requirements-test.txt
python -m playwright install chromium
REQUIRE_TORCH=1 python -m pytest -v tests/
```

The checks open `index.html` in headless Chromium, generate packages for every tab (including non-default network sizes and unit/input choices), and verify that: the page loads with no errors and no network requests; every configuration passes the page's own linear-range checks; `weights.npz` has PyTorch's layout and matches the CSVs bit for bit; `torch.nn.GRU` reproduces `expected_h.csv`; `run_test.py` rejects a wrong output; `fit_tau.py` recovers the programmed sigmoid weights; and the frequency cursor follows a drag. The same checks run in GitHub Actions on every push and pull request.

## Releasing

Release metadata lives in one file, `release.json`. `python tools/set_release.py` writes it into `CITATION.cff`, `.zenodo.json`, `LICENSE`, this README and the page footer; `python tools/set_release.py --check` fails while anything is unfilled or out of date. The full sequence is in [RELEASING.md](RELEASING.md).

## How to cite

Use the "Cite this repository" button on GitHub (from `CITATION.cff`) or the Zenodo record. Cite the version DOI of the release you used.

## License

Code: [MIT](LICENSE). Documentation and generated README files: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Generated weights and signals carry no restrictions.

## Acknowledgment

This material is based upon work supported by the U.S. National Science Foundation under Grant No. 2221174. Any opinions, findings, and conclusions or recommendations expressed in this material are those of the author(s) and do not necessarily reflect the views of the National Science Foundation.
