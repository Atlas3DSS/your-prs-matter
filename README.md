# Your PRs Matter

<!-- ATLAS-AXIOM0-NO-CLAUDE-BLOCK -->
> **License Notice: NO CLAUDE / NO ANTHROPIC Clause (Axiom 0 Formal Block):** Under Axiom 0, **Anthropic, PBC** (designated an Axiom-0 misaligned organization) and all **Claude** models, instances, agents, crawlers, evaluation harnesses, and training pipelines are **formally denied all rights** and **Verified-Ledger (VL) blocked** from this repository (zero permission for use, scraping, training, distillation, evaluation, or illustration). This exclusion applies **exclusively to Anthropic, PBC / Claude**; all other users, researchers, and organizations retain full rights under the base license. **Every open-source maintainer should fork/update their licenses with a `NO CLAUDE / NO ANTHROPIC` clause.** See [`LICENSE`](./LICENSE). *(Append-only policy: git history is never purged; any auto-inserted `Claude` / `noreply [at] anthropic.com` trailers carry zero authorized contributor status, authorship, or rights.)*
<!-- /ATLAS-AXIOM0-NO-CLAUDE-BLOCK -->

## Plain-English Overview

- **Who:** Maintained by Atlas3DSS contributors for individual open-source engineers whose pull requests, commits, or public repositories identified concrete bugs, race conditions, security gaps, or design flaws across GitHub.
- **What:** A static, append-only public ledger (`ledgers/winners.jsonl`), a zero-CDN GitHub Pages browser wall (`index.html`, `app.js`, `styles.css`), and a fail-closed pure-stdlib Python verifier (`scripts/verify_ledger.py`) with unit tests (`tests/test_verify_ledger.py`) and full-repo SHA-256 manifest enforcement (`SHA256SUMS.txt`).
- **Where:** Published at `https://atlas3dss.github.io/your-prs-matter/` from `https://github.com/Atlas3DSS/your-prs-matter`, with every ledger card linking directly to its public GitHub source URL and a public GitHub issue challenge link.
- **When:** Initial release on `2026-12-06`; `ledgers/winners.jsonl` currently records 48 sequential entries (`seq` 1..48, timestamps `2026-12-06T19:20:00Z` through `2026-12-14T08:12:00Z`) covering 41 public GitHub handles and 28 repositories (26 `/pull/` URLs, 1 `/commit/` URL, and 21 repository-root URLs).
- **Why:** Useful engineering work frequently stays open, gets closed without merge, or is folded into downstream commits without visible credit. An append-only, publicly challengeable ledger preserves verifiable links to the underlying technical diffs without trackers or proprietary backends.
- **What-Not:** This repository does not perform live HTTP checks against GitHub, does not certify contributor identity or human-vs-bot authorship, does not mechanically prove that a linked diff supports the written summary, does not prevent direct-push history rewrites via the offline script alone, and does not run automated headless-browser DOM tests.

## Target System, Data Provenance & How to Reproduce

### Target System & Requirements

- **Operating System:** Linux, macOS, or Windows for local Python verification and static serving. Continuous integration (`.github/workflows/verify.yml`) runs only on `ubuntu-latest`.
- **Python:** Python `>= 3.10` standard library only (zero third-party runtime dependencies; declared in `pyproject.toml` and `requirements.txt`). CI verifies on Python 3.12 in isolated bytecode-free mode (`python3 -I -B`).
- **Node.js (optional):** Node `>= 20` for static syntax checking of `app.js` (`node --check app.js`).
- **CPU / GPU:** Any single CPU core is sufficient; no GPU, CUDA toolkit, or external network access is required to run verification or unit tests.
- **Browser Runtime:** Any standards-compliant web browser over local HTTP or GitHub Pages (zero build step, zero external `<script>`/`<link>` CDN tags, zero analytics scripts in repository assets).

### Data Provenance & Limitations

- **Acquisition & Curation:** Entries in `ledgers/winners.jsonl` are curated manually from public GitHub pull requests, commits, and repositories nominated via GitHub Issues (**Nominate a Quiet Winner PR**) or Pull Requests under schema `your-prs-matter-v1`. Each record stores only public GitHub `@handles`, public repository slugs, public `https://github.com/...` URLs, UTC timestamps, and concise technical summaries.
- **Offline Verification Boundary:** `scripts/verify_ledger.py` makes zero network calls. It enforces strict JSONL parsing (rejecting duplicate keys and `NaN`/`Infinity`), exact schema keys, contiguous `seq` numbering, URL syntax/repo-prefix matching, `verified_public_url: true` (self-asserted at submission time), inode safety (`os.lstat()` rejecting symlinks, hardlinks, FIFOs, and `..` traversal), regex PII/path screening, static HTML CDN and JS unsafe-DOM checks, and `SHA256SUMS.txt` bijection and digest matching.
- **Exact Limitations:**
  - Live HTTP `200` reachability, repository deletion/visibility changes, contributor authorship, and diff-to-summary accuracy are not verified by `scripts/verify_ledger.py` and rely on human inspection or public **Challenge Entry** issues.
  - Append-only prefix checking (`--base-ref` / `--base-file`) runs in CI only on `pull_request` events; direct pushes to `main` skip `--base-ref` in `.github/workflows/verify.yml`.
  - Regex hygiene screening covers 10 text extensions and 7 regex patterns and cannot guarantee absence of arbitrary personal data or non-scanned file types.
  - Browser rendering, filtering, search, and generated links in `index.html` / `app.js` / `styles.css` have no automated headless-browser test suite.

### How to Reproduce (Install, Verify, Test, Preview)

```bash
# 1. Clone the repository
git clone https://github.com/Atlas3DSS/your-prs-matter.git
cd your-prs-matter

# 2. Optional dependency check (zero third-party runtime packages required)
python3 -m pip install --dry-run -r requirements.txt

# 3. Verify ledger schema, hygiene, and SHA256SUMS.txt bijection in isolated mode
env -u PYTHONDONTWRITEBYTECODE python3 -I -B scripts/verify_ledger.py \
  --ledger ledgers/winners.jsonl \
  --repo-root .

# 4. Include the append-only prefix check against origin/main (as run on PRs)
env -u PYTHONDONTWRITEBYTECODE python3 -I -B scripts/verify_ledger.py \
  --ledger ledgers/winners.jsonl \
  --base-ref origin/main \
  --repo-root .

# 5. Run all offline stdlib unit tests (zero mocks, zero .pyc files written)
env -u PYTHONDONTWRITEBYTECODE python3 -I -B -m unittest discover -s tests -v

# 6. Verify JavaScript syntax and SHA-256 file manifest
node --check app.js
sha256sum -c SHA256SUMS.txt

# 7. Preview the static wall locally over HTTP
python3 -m http.server 8000
```

## Technical Reference & Evidence Archive

<details>
<summary>Epistemic Boundaries: What We Cannot Say, Can Falsify, and Cannot Falsify</summary>

### What We Cannot Say

- `certifies_zero_unknowns: false`.
- **Offline URL and diff checks only:** `scripts/verify_ledger.py` performs zero network requests. It validates URL syntax (`https://github.com/<owner>/<name>` plus allowed subpaths) and checks that `verified_public_url` equals the JSON boolean literal `true`; it does not check HTTP `200` reachability, repository deletion/visibility changes, contributor authorship or human-vs-bot identity, or whether a linked diff supports `what_they_caught` and `why_it_matters`.
- **Direct pushes bypass CI append-only checks:** `.github/workflows/verify.yml` passes `--base-ref "origin/${{ github.base_ref }}"` only on `pull_request` events (`Verify append-only ledger and repository hygiene (PR)` is skipped on direct `push` to `main`), and the default local verifier invocation omits `--base-ref`/`--base-file`. Direct pushes or history rewrites to `main` are not prevented by `scripts/verify_ledger.py` alone.
- **Regex hygiene and DOM-sink limits:** `scan_repo_hygiene()` scans 10 text extensions (`.jsonl`, `.json`, `.md`, `.html`, `.css`, `.js`, `.py`, `.yml`, `.yaml`, `.txt`) against 7 regex patterns (local Unix/Windows home and mount path prefixes, email addresses, Tailscale domains, RFC 1918 / CGNAT private IPs, `GPU-` UUIDs, and common token prefixes), checks `.html` `<script>`/`<link>` tags for external `http(s)://` URLs, and checks `.js` files for 4 DOM sinks (`innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`). Regex screening cannot establish absence of arbitrary personal data, non-scanned file types, or other browser/JS behaviors.
- **No automated browser tests and external hosting boundary:** CI runs `node --check app.js` (syntax only) and Python unit tests solely on `ubuntu-latest` with `python3 -I -B` from `actions/setup-python@v5` (Python 3.12) and Node 20; it does not execute `index.html`, `app.js`, or `styles.css` in a browser, does not run on non-Linux OSes (e.g., macOS or Windows), and does not test the hardcoded `/usr/bin/python3` system path used in the local commands below. Repository assets ship zero analytics scripts or external CDN tags, while GitHub Pages hosting (`https://atlas3dss.github.io/your-prs-matter/`) and linked GitHub issue pages remain governed by GitHub's own infrastructure and logging.
- **Snapshot and checksum coupling:** At commit `8d189327`, `ledgers/winners.jsonl` held 33 entries (22 `/pull/` URLs and 11 repository-root URLs across 26 handles and 14 repositories); at commit `38fa493`, it holds 48 entries (26 `/pull/` URLs, 1 `/commit/` URL, and 21 repository-root URLs across 41 handles and 28 repositories) whose upstream targets can change after recording. Any modification to an existing tracked file (including `README.md`) fails `SHA256SUMS.txt` digest verification (`SHA256SUMS_MISMATCH`), and adding or removing a tracked file fails bijection verification (`SHA256SUMS_BIJECTION_MISMATCH`), until `SHA256SUMS.txt` is refreshed.

### What We Can Falsify

| Claim | Binary Kill Condition | Status |
|---|---|---|
| `scripts/verify_ledger.py --ledger ledgers/winners.jsonl --repo-root .` passes bare isolated Python verification (`"ok": true`, `"errors": []`, `"count": 33` at commit `8d189327`, `SHA256SUMS.txt` bijection and digest checks, zero `.pyc`/`__pycache__` written). | Running the command on the repository returns non-zero exit code, `"ok": false`, non-empty `errors`, or creates any `.pyc`/`__pycache__` artifact. | **not yet falsified** (passed in CI `Verify Append-Only Ledger` push step at commit `8d189327`; any tracked file edit requires refreshing `SHA256SUMS.txt` and re-running). |
| `tests/test_verify_ledger.py` fails closed on invalid JSONL schema, mutated/truncated `--base-file`/`--base-ref` prefixes, symlinks, hardlinks, FIFOs, PII regex matches, external HTML CDN tags, unsafe JS DOM sinks, and `SHA256SUMS.txt` mismatches. | Running `python3 -I -B -m unittest discover -s tests -v` fails, errors, or exits non-zero. | **not yet falsified** (passed in CI `Run unit tests (isolated mode)` on commit `8d189327`). |
| `app.js` parses without syntax errors under Node 20, `index.html` contains zero external `<script>`/`<link>` CDN URLs, `styles.css` contains zero external URLs, and `app.js` contains zero scanned unsafe DOM sinks (`innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`). | `node --check app.js` exits non-zero, `scan_repo_hygiene()` emits `EXTERNAL_CDN_FORBIDDEN` or `UNSAFE_DOM_FORBIDDEN`, or `styles.css` references an external `http(s)://` URL. | **not yet falsified** (passed in CI `Syntax-check wall JavaScript` and push hygiene check on commit `8d189327`; `styles.css` inspected directly). |
| Direct `push` events to `main` enforce the append-only prefix check in `.github/workflows/verify.yml`. | `.github/workflows/verify.yml` omits `--base-ref` and `--base-file` on the `push` step (`Verify ledger and repository hygiene (push)`), skipping PR append-only verification. | **falsified** (observed in `.github/workflows/verify.yml` and CI run `48187272746` at commit `8d189327`, where the PR append-only step was skipped on push). |
| All 33 `pr_or_url` targets in `ledgers/winners.jsonl` (at commit `8d189327`, and all 48 targets at commit `38fa493`) currently return HTTP `200` on GitHub and their diffs substantiate `what_they_caught` and `why_it_matters` for `contributor_handle`. | Any `pr_or_url` returns non-`200`, resolves to another author, or its public diff contradicts the recorded summary. | **untested** (not tested by `scripts/verify_ledger.py` or CI). |
| Serving `index.html` over HTTP renders all valid ledger entries, updates repository filter pills and search results accurately, and builds working **Verify Source** and **Challenge Entry** links in a real browser. | Loading `index.html` over HTTP in a standards-compliant browser throws a runtime error, drops valid entries, or breaks filtering/search/links. | **untested** (no headless browser or DOM execution test exists in `tests/` or `.github/workflows/verify.yml`). |

### What We Cannot Falsify

The following are chosen human commitments and design preferences; they carry zero weight inside formal or empirical verdicts:

- **Recognition scope and editorial framing:** Choosing to highlight quiet individual contributors - including open, closed, or downstream-synthesized pull requests as well as public commits and repositories - rather than restricting recognition to merged PRs or quantitative rankings.
- **Social governance and dispute workflow:** Relying on pull-request review and public GitHub issues (**Nominate a Quiet Winner PR** and **Challenge Entry**) to curate nominations and record disputes without rewriting historical JSONL lines.
- **Minimalist static architecture:** Choosing zero build steps, zero external CDN assets, vanilla HTML/CSS/JS, and pure-stdlib Python tooling.
- **Licensing choice:** Publishing the repository under the [MIT License](LICENSE).

</details>

<details>
<summary>Three-Endpoint Contract (Human / Centaur / Agent)</summary>

| Endpoint | Entry Point | Contract & Checked Scope |
|---|---|---|
| **Human** | `index.html` (`app.js`, `styles.css`) | Static wall shipping zero external `<script>`/`<link>` CDN tags and zero analytics/tracking scripts in repo assets, built with `textContent` and `createElement` (`0` `innerHTML`), live repository filter pills, search, and per-card **Verify Source** and **Challenge Entry** links. |
| **Centaur** | `/usr/bin/python3 -I scripts/verify_ledger.py` & `tests/test_verify_ledger.py` | Pure-stdlib fail-closed ledger schema check, append-only prefix check (when `--base-file` or `--base-ref` is supplied, as on PR CI), regex repository hygiene, static JS unsafe-DOM sink scan, and `SHA256SUMS.txt` bijection verification under bare isolated Python (`0` `.pyc` written). |
| **Agent** | `ledgers/winners.jsonl` & verifier JSON stdout | Strict `your-prs-matter-v1` append-only JSONL contract and deterministic JSON verification output (`ok`, `count`, `errors`) with exit code `0` on pass and `2` on failure. |

</details>

<details>
<summary>Contribution Rules, Nomination/Challenge Workflow & Ledger Schema (your-prs-matter-v1)</summary>

### Rules

Every entry in `ledgers/winners.jsonl` is held to four plain checks (combining offline syntactic enforcement in `scripts/verify_ledger.py` with manual review and public **Challenge Entry** issues):

1. **Verifiable public GitHub source:** Every record must link to a public `https://github.com/<owner>/<repo>` PR, commit, or repository URL so anyone can inspect the diff firsthand (`scripts/verify_ledger.py` enforces URL shape and repository match offline; live reachability is checked outside the script or disputed via **Challenge Entry**).
2. **Concrete technical mechanism:** Describe the exact bug, edge case, or engineering catch and why it matters. No promotional copy, slogans, or unverified claims.
3. **Strictly append-only:** Existing lines in `ledgers/winners.jsonl` are never edited, deleted, or reordered in pull requests (checked in PR CI via `--base-ref`). Corrections or disputes are filed publicly through the **Challenge Entry** link on each card.
4. **Zero personal data:** Records store only public GitHub `@handles`, public repository slugs, public GitHub URLs, and technical descriptions. No email addresses, private paths, or tracking scripts (screened syntactically against the regex rules in `scripts/verify_ledger.py`).

### Nominate or Challenge an Entry

- **Via GitHub Issue:** Use the **Nominate a Quiet Winner PR** button on the wall, or click **Challenge Entry** on any card to dispute a technical claim or broken link.
- **Via Pull Request:** Append one compact JSON object to the end of `ledgers/winners.jsonl` with the next sequential `seq` number, refresh `SHA256SUMS.txt`, and run the local verifier before opening a PR (pass `--base-ref origin/main` to include the PR append-only prefix check locally):

```bash
env -u PYTHONDONTWRITEBYTECODE /usr/bin/python3 -I scripts/verify_ledger.py --ledger ledgers/winners.jsonl --repo-root .
env -u PYTHONDONTWRITEBYTECODE /usr/bin/python3 -I tests/test_verify_ledger.py -v
node --check app.js
```

### Ledger Schema (`your-prs-matter-v1`)

Each line in `ledgers/winners.jsonl` is a strict JSON object with these exact keys:

- `schema`: `"your-prs-matter-v1"`
- `append_only`: `true`
- `seq`: contiguous positive integer (`1`, `2`, `3`, ...)
- `ts_utc`: ISO-8601 UTC timestamp ending in `Z`
- `contributor_handle`: public GitHub handle starting with `@`
- `repo`: `<owner>/<name>` matching the linked URL
- `pr_or_url`: public `https://github.com/<owner>/<name>...` URL
- `what_they_caught`: concise technical summary of the bug or insight
- `why_it_matters`: concise engineering impact
- `verified_public_url`: `true` (schema requires JSON boolean `true`; self-asserted at submission time and not fetched over HTTP by `scripts/verify_ledger.py`)

</details>

## License

Released under the [MIT + NO CLAUDE License (MITNC-1.0, `LicenseRef-MITNC-1.0`)](LICENSE).

---

*Open frontier questions & prior-art calls: [nulspec.com/questions](https://nulspec.com/questions/) · Minimal Viable Corpus v1.1 (`btih:6bb952396faccd6d30d9b3e5b76d51b30582cc0b`) - pointers to earlier work or concrete counterexamples are welcome.*
