# Changelog

All notable changes to this project are recorded here. Versions follow [Semantic Versioning](https://semver.org/).

## [0.9.0-beta] — unreleased

First public release.

### Tests
- MAC, state update (update and reset modes), tanh activation, sigmoid activation (update and reset gates), recurrent static, recurrent dynamic (copy and cascade).
- Each package: `weights.npz` (PyTorch state_dict), one CSV per weight matrix, `input_x.csv`, `expected_h.csv`, `run_test.py`, `README.md`; Bode tests add `expected_response.csv`; the sigmoid test adds `records.csv`, `test.json` and `fit_tau.py`.

### Changes since the internal prototype
- Reset mode of the state-update test defaults to a 0.03 tone amplitude, so it passes its own linear-range check (0.09 dB vs the 0.5 dB limit; 0.83 dB at the old 0.1).
- Dragging the tone or record slider no longer stops after one step.
- No web fonts or other remote resources: the page runs offline and makes no network requests.
- Footer with version, DOI, citation, license and NSF acknowledgment; generated package READMEs name the generator version.
