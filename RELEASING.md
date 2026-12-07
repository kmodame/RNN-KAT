# Releasing

## One-time setup

1. **Repository.** Create the GitHub repository and push this folder. Under *Settings → Pages*, set *Source* to **GitHub Actions** (the `pages` workflow deploys `index.html`).
2. **release.json.** Fill every `@@…@@` field: authors (with ORCID iDs where available), affiliation, NSF award number, repository URL, Pages URL (`https://<owner>.github.io/<repo>/`), release date. Then:

   ```bash
   python tools/set_release.py          # writes CITATION.cff, .zenodo.json, LICENSE, README.md, index.html
   python tools/set_release.py --check  # must report nothing except the empty concept_doi
   ```
3. **Zenodo sandbox first.** A published Zenodo record cannot be deleted. Link GitHub at https://sandbox.zenodo.org, enable this repository, publish a throwaway pre-release (e.g. `v0.0.1-test`), and check the record: title, creators, license, keywords, and whether the NSF grant resolves. Fix `release.json` if needed, then delete the test release and tag on GitHub.
4. **Zenodo.** Link GitHub at https://zenodo.org (*Account → GitHub*) and switch the repository on.

## Each release

1. Update `version` and `date_released` in `release.json`, run `python tools/set_release.py`, and move the CHANGELOG entry from "unreleased" to the date.
2. Push to `main`. Wait for the **release-gate** workflow to pass (it also runs `set_release.py --check`).
3. Create a GitHub release with tag `v<version>` (e.g. `v0.9.0-beta`). Mark betas as pre-releases. Zenodo archives the tagged source and mints a version DOI.
4. After the first release only: copy the **concept DOI** (the "all versions" DOI on the Zenodo record) into `release.json` → `concept_doi`, run `python tools/set_release.py`, and push. The page footer, README badge and CITATION.cff then show it.
5. NSF: list the version DOI as a product in the next annual or final project report, and make sure the award's data management and sharing plan names the software and where it is deposited.

## What the gate checks

See the docstring of `tests/test_release_gate.py`. Run it locally with
`REQUIRE_TORCH=1 python -m pytest -v tests/`.
