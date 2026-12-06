#!/usr/bin/env python3
"""Zero-mock, zero-pragma stdlib unit tests for your-prs-matter ledger verifier."""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_verifier() -> Any:
    script = REPO_ROOT / "scripts" / "verify_ledger.py"
    spec = importlib.util.spec_from_file_location("verify_ledger", str(script))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {script}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["verify_ledger"] = mod
    spec.loader.exec_module(mod)
    return mod


vl = _load_verifier()


def _sample_entry(seq: int = 1, **overrides: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "schema": "your-prs-matter-v1",
        "append_only": True,
        "seq": seq,
        "ts_utc": "2026-12-06T19:21:00Z",
        "contributor_handle": f"@dev{seq}",
        "repo": "example-org/example-repo",
        "pr_or_url": f"https://github.com/example-org/example-repo/pull/{100 + seq}",
        "what_they_caught": f"Fixed concrete race condition in worker queue teardown number {seq}.",
        "why_it_matters": f"Prevents dropped responses during shutdown under concurrent load {seq}.",
        "verified_public_url": True,
    }
    row.update(overrides)
    return row


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(r, sort_keys=True, separators=(",", ":")) for r in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _stamp_sums(root: Path) -> None:
    lines = []
    for p in sorted(root.rglob("*")):
        if ".git" in p.parts or not p.is_file() or p.name == "SHA256SUMS.txt":
            continue
        rel = p.relative_to(root).as_posix()
        lines.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {rel}")
    (root / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


class TestVerifyLedger(unittest.TestCase):
    def test_shipped_repo_passes_verifier_and_cli(self) -> None:
        ledger = REPO_ROOT / "ledgers" / "winners.jsonl"
        res = vl.verify_ledger(ledger, repo_root=REPO_ROOT)
        self.assertTrue(res["ok"], res["errors"])
        self.assertGreaterEqual(res["count"], 25)

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = vl.main(["--ledger", str(ledger), "--repo-root", str(REPO_ROOT)])
        self.assertEqual(rc, 0)
        parsed = json.loads(buf.getvalue())
        self.assertTrue(parsed["ok"])

        # Relative path invocation without absolute path works cleanly too.
        old_cwd = os.getcwd()
        try:
            os.chdir(REPO_ROOT)
            rel_res = vl.verify_ledger(Path("./ledgers/winners.jsonl"))
            self.assertTrue(rel_res["ok"], rel_res["errors"])
        finally:
            os.chdir(old_cwd)

    def test_schema_url_duplicate_and_pii_rejections(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ypm_schema_") as td:
            root = Path(td)
            lp = root / "winners.jsonl"

            lp.write_text("", encoding="utf-8")
            self.assertFalse(vl.verify_ledger(lp)["ok"])
            lp.write_text(json.dumps(_sample_entry(1)) + "\n\n", encoding="utf-8")
            self.assertFalse(vl.verify_ledger(lp)["ok"])

            lp.write_text('{"a":1,"a":2}\n', encoding="utf-8")
            self.assertFalse(vl.verify_ledger(lp)["ok"])
            lp.write_text('{"a":NaN}\n', encoding="utf-8")
            self.assertFalse(vl.verify_ledger(lp)["ok"])
            lp.write_text("[1,2,3]\n", encoding="utf-8")
            self.assertFalse(vl.verify_ledger(lp)["ok"])

            bad_cases = [
                {k: v for k, v in _sample_entry(1).items() if k != "why_it_matters"},
                _sample_entry(1, schema="wrong-v0"),
                _sample_entry(1, append_only=False),
                _sample_entry(1, verified_public_url=False),
                _sample_entry(seq=True),
                _sample_entry(seq=9),
                _sample_entry(1, ts_utc="2026-12-06"),
                _sample_entry(1, ts_utc="2026-99-99T00:00:00Z"),
                _sample_entry(1, contributor_handle="no_at_sign"),
                _sample_entry(1, repo="bad..repo/name"),
                _sample_entry(1, pr_or_url="http://github.com/example-org/example-repo/pull/1"),
                _sample_entry(1, pr_or_url="https://github.com/example-org/example-repo/pull/1?x=1"),
                _sample_entry(1, pr_or_url="https://github.com/other-org/other-repo/pull/1"),
                _sample_entry(1, pr_or_url="https://github.com/example-org/example-repo/blob/main/a.py"),
                _sample_entry(1, pr_or_url="https://github.com/example-org/example-repo/compare/a/.."),
                _sample_entry(1, pr_or_url="https://github.com/example-org/example-repo/pull/1 with space"),
                _sample_entry(1, pr_or_url=""),
                _sample_entry(1, what_they_caught="too short"),
                _sample_entry(1, what_they_caught="contains\x07control character in description"),
                _sample_entry(1, why_it_matters="Reach out to " + "alice@" + "example.com for details on this fix."),
                _sample_entry(1, why_it_matters="Leaked path /ho" + "me/alice/secret/file.py in stack trace."),
            ]
            for idx, bad in enumerate(bad_cases):
                _write_jsonl(lp, [bad])
                res = vl.verify_ledger(lp)
                self.assertFalse(res["ok"], f"bad case {idx} should fail: {bad}")

            e1 = _sample_entry(1)
            e2 = _sample_entry(2, contributor_handle=e1["contributor_handle"], pr_or_url=e1["pr_or_url"])
            _write_jsonl(lp, [e1, e2])
            dup_res = vl.verify_ledger(lp)
            self.assertFalse(dup_res["ok"])
            self.assertTrue(any("DUPLICATE_ENTRY" in e for e in dup_res["errors"]))

            valid_urls = [
                _sample_entry(1, pr_or_url="https://github.com/example-org/example-repo"),
                _sample_entry(2, pr_or_url="https://github.com/example-org/example-repo/commit/cc8c988a"),
                _sample_entry(3, pr_or_url="https://github.com/example-org/example-repo/issues/42"),
                _sample_entry(4, pr_or_url="https://github.com/example-org/example-repo/discussions/7"),
            ]
            _write_jsonl(lp, valid_urls)
            self.assertTrue(vl.verify_ledger(lp)["ok"])

    def test_append_only_file_and_git_ref_enforcement(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ypm_append_") as td:
            root = Path(td)
            base_f = root / "base.jsonl"
            cur_f = root / "cur.jsonl"
            e1 = _sample_entry(1)
            e2 = _sample_entry(2)
            _write_jsonl(base_f, [e1])
            _write_jsonl(cur_f, [e1, e2])
            self.assertTrue(vl.verify_ledger(cur_f, base_file=base_f)["ok"])

            _write_jsonl(cur_f, [_sample_entry(1, why_it_matters="Edited prior immutable line in pull request."), e2])
            mut_res = vl.verify_ledger(cur_f, base_file=base_f)
            self.assertFalse(mut_res["ok"])
            self.assertTrue(any("APPEND_ONLY_MUTATED" in e for e in mut_res["errors"]))

            _write_jsonl(base_f, [e1, e2])
            _write_jsonl(cur_f, [e1])
            trunc_res = vl.verify_ledger(cur_f, base_file=base_f)
            self.assertFalse(trunc_res["ok"])
            self.assertTrue(any("APPEND_ONLY_TRUNCATED" in e for e in trunc_res["errors"]))

            self.assertFalse(vl.verify_ledger(cur_f, base_file=root / "absent.jsonl")["ok"])

            grepo = root / "git_test"
            grepo.mkdir()
            g_led = grepo / "ledgers" / "winners.jsonl"
            _write_jsonl(g_led, [e1])
            subprocess.run(["git", "-C", str(grepo), "init", "-b", "main"], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(grepo), "config", "user.name", "Test"], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(grepo), "config", "user.email", "test@localhost"], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(grepo), "add", "-A"], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(grepo), "commit", "-m", "base"], check=True, capture_output=True)

            _write_jsonl(g_led, [e1, e2])
            self.assertTrue(vl.verify_ledger(g_led, base_ref="HEAD", repo_root=grepo)["ok"])

            _write_jsonl(g_led, [_sample_entry(1, what_they_caught="Rewrote historical line on branch cleanly."), e2])
            self.assertFalse(vl.verify_ledger(g_led, base_ref="HEAD", repo_root=grepo)["ok"])
            self.assertFalse(vl.verify_ledger(g_led, base_ref="nonexistent-ref", repo_root=grepo)["ok"])
            self.assertFalse(vl.verify_ledger(cur_f, base_ref="HEAD", repo_root=grepo)["ok"])

    def test_symlink_hardlink_fifo_utf8_clutter_dom_cdn_and_sha256sums(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ypm_hyg_") as td:
            root = Path(td)
            real_f = root / "real.jsonl"
            _write_jsonl(real_f, [_sample_entry(1)])

            sym = root / "sym.jsonl"
            os.symlink(real_f, sym)
            self.assertFalse(vl.verify_ledger(sym)["ok"])

            # Symlink ancestor in relative path and symlinked repo_root both fail closed.
            real_dir = root / "real_dir"
            real_dir.mkdir()
            _write_jsonl(real_dir / "w.jsonl", [_sample_entry(1)])
            sym_dir = root / "sym_dir"
            os.symlink(real_dir, sym_dir)
            old_cwd = os.getcwd()
            try:
                os.chdir(root)
                self.assertFalse(vl.verify_ledger(Path("sym_dir/w.jsonl"))["ok"])
            finally:
                os.chdir(old_cwd)
            self.assertTrue(any("SYMLINK_FORBIDDEN" in e for e in vl.scan_repo_hygiene(sym_dir)))

            # Hardlink fails closed in _walk_regular_file.
            hl_src = root / "hl_src.jsonl"
            _write_jsonl(hl_src, [_sample_entry(1)])
            os.link(hl_src, root / "hl_alias.jsonl")
            self.assertFalse(vl.verify_ledger(hl_src)["ok"])

            fifo = root / "pipe.jsonl"
            os.mkfifo(fifo)
            self.assertFalse(vl.verify_ledger(fifo)["ok"])

            bad_utf = root / "bad_utf.jsonl"
            bad_utf.write_bytes(b"\xff\xfe\x00")
            self.assertFalse(vl.verify_ledger(bad_utf)["ok"])

            self.assertFalse(vl.verify_ledger(root / ".." / "real.jsonl")["ok"])

            # Stage 1 hygiene: clutter, symlink, FIFO, hardlink all rejected BEFORE reading.
            srepo1 = root / "site_inodes"
            srepo1.mkdir()
            (srepo1 / "a.txt").write_text("ok\n", encoding="utf-8")
            (srepo1 / "bad.pyc").write_bytes(b"pyc")
            os.symlink(srepo1 / "a.txt", srepo1 / "link.txt")
            os.mkfifo(srepo1 / "pipe.txt")
            os.link(srepo1 / "a.txt", root / "ext_hl.txt")
            hyg1 = vl.scan_repo_hygiene(srepo1)
            self.assertTrue(any("CLUTTER_FORBIDDEN" in e for e in hyg1), hyg1)
            self.assertTrue(any("SYMLINK_FORBIDDEN" in e for e in hyg1), hyg1)
            self.assertTrue(any("NON_REGULAR_FORBIDDEN" in e for e in hyg1), hyg1)
            self.assertTrue(any("HARDLINK_FORBIDDEN" in e for e in hyg1), hyg1)

            # Stage 2 hygiene: external CDN, unsafe JS DOM sink, invalid UTF-8.
            srepo2 = root / "site_text"
            srepo2.mkdir()
            (srepo2 / "index.html").write_text('<script src="https://cdn.example.invalid/app.js"></script>\n', encoding="utf-8")
            (srepo2 / "app.js").write_text("el.inner" + "HTML = x;\n", encoding="utf-8")
            (srepo2 / "corrupt.txt").write_bytes(b"\xff\xfe")
            hyg2 = vl.scan_repo_hygiene(srepo2)
            self.assertTrue(any("EXTERNAL_CDN_FORBIDDEN" in e for e in hyg2), hyg2)
            self.assertTrue(any("UNSAFE_DOM_FORBIDDEN" in e for e in hyg2), hyg2)
            self.assertTrue(any("READ_ERROR" in e for e in hyg2), hyg2)

            # SHA256SUMS.txt pass + every failure mode (bad UTF-8, malformed, duplicate/self-ref, bijection, mismatch).
            srepo3 = root / "site_sums"
            srepo3.mkdir()
            (srepo3 / "app.js").write_text("const x = 1;\n", encoding="utf-8")
            _stamp_sums(srepo3)
            self.assertEqual(vl.scan_repo_hygiene(srepo3), [])

            # Hash mismatch
            (srepo3 / "app.js").write_text("const x = 2;\n", encoding="utf-8")
            self.assertTrue(any("SHA256SUMS_MISMATCH" in e for e in vl.scan_repo_hygiene(srepo3)))

            # Malformed + duplicate/self-ref + bijection mismatch
            (srepo3 / "SHA256SUMS.txt").write_text(
                "not-a-valid-line\n"
                + ("0" * 64) + "  SHA256SUMS.txt\n"
                + ("1" * 64) + "  ghost.js\n",
                encoding="utf-8",
            )
            sum_errs = vl.scan_repo_hygiene(srepo3)
            self.assertTrue(any("SHA256SUMS_MALFORMED" in e for e in sum_errs), sum_errs)
            self.assertTrue(any("SHA256SUMS_INVALID_ENTRY" in e for e in sum_errs), sum_errs)
            self.assertTrue(any("SHA256SUMS_BIJECTION_MISMATCH" in e for e in sum_errs), sum_errs)

            # Bad UTF-8 in SHA256SUMS.txt
            (srepo3 / "SHA256SUMS.txt").write_bytes(b"\xff\xfe\n")
            self.assertTrue(any("SHA256SUMS_READ_ERROR" in e for e in vl.scan_repo_hygiene(srepo3)))

            # CLI exit code 2 on invalid ledger.
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = vl.main(["--ledger", str(sym)])
            self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()
