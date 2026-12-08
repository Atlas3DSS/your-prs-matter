# Your PRs Matter

**[Human (Browser Wall)](#local-preview) · [Centaur (CLI & Audit Workflow)](#nominate-or-challenge-an-entry) · [Agent (JSONL & Verifier Contract)](#three-endpoint-contract)**

Your PRs matter — no matter where you wrote them, people who care about real engineering are looking.

This is a static, append-only public ledger and GitHub Pages wall recognizing individual human contributors whose pull requests or public commits caught real bugs, race conditions, security gaps, or design flaws anywhere on GitHub — including work that stayed open, got closed, or was synthesized into another commit.

## Three-Endpoint Contract

| Endpoint | Entry Point | Contract & Guarantees |
|---|---|---|
| **Human** | `index.html` (`app.js`, `styles.css`) | Zero-CDN, zero-tracker static wall built with pure `textContent` and `createElement` (`0` `innerHTML`), live repository filter pills, search, and per-card **Verify Source** and **Challenge Entry** links. |
| **Centaur** | `/usr/bin/python3 -I scripts/verify_ledger.py` & `tests/test_verify_ledger.py` | Pure-stdlib fail-closed ledger, append-only prefix, repository hygiene, DOM-safety, and `SHA256SUMS.txt` bijection verification under bare isolated Python (`0` `.pyc` written). |
| **Agent** | `ledgers/winners.jsonl` & verifier JSON stdout | Strict `your-prs-matter-v1` append-only JSONL contract and deterministic JSON verification output (`ok`, `count`, `errors`) with exit code `0` on pass and `2` on failure. |

## Rules

Every entry in `ledgers/winners.jsonl` is held to four plain checks:

1. **Verifiable public GitHub source:** Every record must link to a real public `https://github.com/<owner>/<repo>` PR, commit, or repository URL so anyone can inspect the diff firsthand.
2. **Concrete technical mechanism:** Describe the exact bug, edge case, or engineering catch and why it matters. No promotional copy, slogans, or unverified claims.
3. **Strictly append-only:** Existing lines in `ledgers/winners.jsonl` are never edited, deleted, or reordered in pull requests. Corrections or disputes are filed publicly through the **Challenge Entry** link on each card.
4. **Zero personal data:** Records store only public GitHub `@handles`, public repository slugs, public GitHub URLs, and technical descriptions. No email addresses, private paths, or tracking scripts.

## Nominate or Challenge an Entry

- **Via GitHub Issue:** Use the **Nominate a Quiet Winner PR** button on the wall, or click **Challenge Entry** on any card to dispute a technical claim or broken link.
- **Via Pull Request:** Append one compact JSON object to the end of `ledgers/winners.jsonl` with the next sequential `seq` number, refresh `SHA256SUMS.txt`, and run the local verifier before opening a PR:

```bash
env -u PYTHONDONTWRITEBYTECODE /usr/bin/python3 -I scripts/verify_ledger.py --ledger ledgers/winners.jsonl --repo-root .
env -u PYTHONDONTWRITEBYTECODE /usr/bin/python3 -I tests/test_verify_ledger.py -v
node --check app.js
```

## Ledger Schema (`your-prs-matter-v1`)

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
- `verified_public_url`: `true`

## Local Preview

Serve the repository root with Python's built-in HTTP server (zero build step, zero external CDNs):

```bash
python3 -m http.server 8000
```

## License

Released under the [MIT License](LICENSE).

---

*Open frontier questions & prior-art calls: [nulspec.com/questions](https://nulspec.com/questions/) · Minimal Viable Corpus v1.1 (`btih:6bb952396faccd6d30d9b3e5b76d51b30582cc0b`) — pointers to earlier work or concrete counterexamples are welcome.*
