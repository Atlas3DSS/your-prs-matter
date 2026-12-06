#!/usr/bin/env python3
"""Fail-closed verifier for your-prs-matter append-only JSONL ledger and static site.

Pure Python 3 standard library; safe under bare isolated mode
(`env -u PYTHONDONTWRITEBYTECODE /usr/bin/python3 -I`, zero .pyc written).
Enforces:
  1. Regular-file, hardlink, and symlink-ancestor containment via os.lstat() before reading.
  2. Strict JSONL parsing (rejects duplicate keys, NaN/Infinity, invalid UTF-8).
  3. Exact `your-prs-matter-v1` schema, contiguous seq 1..N, valid ISO-8601 UTC
     timestamps, valid public GitHub @handles and https://github.com/ URLs, and
     duplicate entry rejection.
  4. Strict byte-for-byte append-only prefix check against --base-file or --base-ref.
  5. Repository hygiene & integrity (--repo-root): zero .pyc/__pycache__, zero symlinks/
     hardlinks/FIFOs, zero PII/emails/private paths/IPs/UUIDs/tokens, zero external CDN
     links in HTML, zero unsafe innerHTML/document.write sinks in JS, and exact
     SHA256SUMS.txt bijection when SHA256SUMS.txt is present.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
from typing import Any, Sequence
from urllib.parse import urlsplit

SCHEMA_VERSION = "your-prs-matter-v1"
REQUIRED_KEYS = frozenset({
    "schema",
    "append_only",
    "seq",
    "ts_utc",
    "contributor_handle",
    "repo",
    "pr_or_url",
    "what_they_caught",
    "why_it_matters",
    "verified_public_url",
})

_HANDLE_RE = re.compile(r"^@[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?\Z", re.ASCII)
_REPO_RE = re.compile(
    r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?/[A-Za-z0-9._-]{1,100}\Z",
    re.ASCII,
)
_TS_UTC_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z\Z", re.ASCII)
_GITHUB_SUBPATH_RE = re.compile(
    r"^(?:|/pull/[1-9][0-9]*|/commit/[0-9a-fA-F]{7,40}|/issues/[1-9][0-9]*|/discussions/[1-9][0-9]*|/compare/[A-Za-z0-9._~:/-]+)\Z",
    re.ASCII,
)
_SUMS_LINE_RE = re.compile(r"^([0-9a-f]{64})  ([^\s/][^\n]*)\Z", re.ASCII)

# Constructed dynamically so this scanner contains zero literal trigger strings.
_PII_AND_PATH_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("local_unix_path", re.compile(r"(?:" + r"/ho" + r"me/" + r"|" + r"/m" + r"nt/" + r"|" + r"/Us" + r"ers/" + r")[A-Za-z0-9._/-]+")),
    ("local_win_path", re.compile(r"[A-Za-z]:\\" + r"Users\\" + r"[A-Za-z0-9._\\-]+")),
    ("email_address", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("tailscale_domain", re.compile(r"\b[A-Za-z0-9-]+\.ts\.net\b", re.IGNORECASE)),
    ("private_ip", re.compile(r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3})\b")),
    ("gpu_uuid", re.compile(r"\bG" + r"PU-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.IGNORECASE)),
    ("secret_token", re.compile(r"\b(?:" + r"gh" + r"p_|github_" + r"pat_|sk-" + r"proj-|AI" + r"za|AK" + r"IA)[A-Za-z0-9_-]{12,}\b")),
)
_EXTERNAL_CDN_RE = re.compile(r"<(?:script|link)\b[^>]*(?:src|href)\s*=\s*['\"]https?://", re.IGNORECASE)
_UNSAFE_DOM_RE = re.compile(r"\b(?:inner" + r"HTML|outer" + r"HTML|insertAdjacent" + r"HTML|document\." + r"write)\b")
_TEXT_SCAN_EXTS = frozenset({".jsonl", ".json", ".md", ".html", ".css", ".js", ".py", ".yml", ".yaml", ".txt"})


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def loads_json_strict(raw: str) -> Any:
    """Parse JSON while rejecting duplicate keys and non-finite constants (NaN/Infinity)."""
    def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"duplicate JSON key rejected: {k!r}")
            out[k] = v
        return out

    def _reject_const(tok: str) -> Any:
        raise ValueError(f"non-finite JSON constant rejected: {tok!r}")

    return json.loads(raw, object_pairs_hook=_no_dups, parse_constant=_reject_const)


def _walk_regular_file(path: Path) -> Path:
    """Walk all path components via os.lstat(), rejecting symlinks, '..' traversal, hardlinks, and non-regular files."""
    if path.is_absolute():
        cur = Path(path.anchor)
        parts = path.parts[1:]
    else:
        cur = Path(os.getcwd())
        parts = path.parts

    for part in parts:
        if part in ("", "."):
            continue
        if part == "..":
            raise ValueError(f"parent traversal '..' rejected: {path}")
        cur = cur / part
        if stat.S_ISLNK(os.lstat(cur).st_mode):
            raise ValueError(f"symlink rejected in path: {cur}")

    st_leaf = os.lstat(cur)
    if not stat.S_ISREG(st_leaf.st_mode):
        raise ValueError(f"not a regular file: {cur}")
    if st_leaf.st_nlink != 1:
        raise ValueError(f"hardlink rejected (st_nlink={st_leaf.st_nlink}): {cur}")
    return cur


def _scan_text_for_pii(text: str, label: str) -> list[str]:
    hits: list[str] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        for rule_name, pattern in _PII_AND_PATH_RULES:
            m = pattern.search(line)
            if m:
                hits.append(f"PII_OR_PATH:{label}:line={lineno}:{rule_name}:{m.group(0)}")
    return hits


def _validate_github_url(url: Any, repo: str) -> str | None:
    if not isinstance(url, str) or not url:
        return "pr_or_url must be a non-empty string"
    if any(ch.isspace() for ch in url):
        return "pr_or_url must not contain whitespace"
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc != "github.com":
        return f"pr_or_url must use https://github.com/ (got {url!r})"
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        return f"pr_or_url must not contain credentials, query, or fragment: {url!r}"
    path = parsed.path.rstrip("/")
    expected_prefix = "/" + repo
    if not path.lower().startswith(expected_prefix.lower()):
        return f"pr_or_url path {path!r} does not match repo {repo!r}"
    suffix = path[len(expected_prefix):]
    if not _GITHUB_SUBPATH_RE.fullmatch(suffix):
        return f"pr_or_url subpath {suffix!r} is not a recognized public GitHub PR/commit/issue/repo path"
    if ".." in suffix.split("/"):
        return f"pr_or_url must not contain '..' path segments: {url!r}"
    return None


def _validate_entry(obj: Any, expected_seq: int, line_no: int) -> list[str]:
    errs: list[str] = []
    if not isinstance(obj, dict):
        return [f"LINE_{line_no}:NOT_OBJECT"]
    keys = set(obj.keys())
    if keys != REQUIRED_KEYS:
        missing = sorted(REQUIRED_KEYS - keys)
        extra = sorted(keys - REQUIRED_KEYS)
        return [f"LINE_{line_no}:KEYS_MISMATCH:missing={missing}:extra={extra}"]

    if obj["schema"] != SCHEMA_VERSION:
        errs.append(f"LINE_{line_no}:BAD_SCHEMA:{obj['schema']!r}")
    if obj["append_only"] is not True:
        errs.append(f"LINE_{line_no}:APPEND_ONLY_NOT_TRUE")
    if obj["verified_public_url"] is not True:
        errs.append(f"LINE_{line_no}:VERIFIED_PUBLIC_URL_NOT_TRUE")
    if type(obj["seq"]) is not int or obj["seq"] != expected_seq:
        errs.append(f"LINE_{line_no}:SEQ_MISMATCH:expected={expected_seq}:got={obj['seq']!r}")

    ts = obj["ts_utc"]
    if not isinstance(ts, str) or not _TS_UTC_RE.fullmatch(ts):
        errs.append(f"LINE_{line_no}:BAD_TS_UTC:{ts!r}")
    else:
        try:
            datetime.fromisoformat(ts.replace("Z", "+00:00"))
        except ValueError:
            errs.append(f"LINE_{line_no}:INVALID_CALENDAR_TS:{ts!r}")

    handle = obj["contributor_handle"]
    if not isinstance(handle, str) or not _HANDLE_RE.fullmatch(handle):
        errs.append(f"LINE_{line_no}:BAD_HANDLE:{handle!r}")

    repo = obj["repo"]
    if not isinstance(repo, str) or not _REPO_RE.fullmatch(repo) or ".." in repo:
        errs.append(f"LINE_{line_no}:BAD_REPO:{repo!r}")
    else:
        url_err = _validate_github_url(obj["pr_or_url"], repo)
        if url_err is not None:
            errs.append(f"LINE_{line_no}:BAD_URL:{url_err}")

    for field_name in ("what_they_caught", "why_it_matters"):
        val = obj[field_name]
        if not isinstance(val, str) or not (15 <= len(val.strip()) <= 500):
            errs.append(f"LINE_{line_no}:BAD_TEXT_LENGTH:{field_name}")
            continue
        if any(ord(ch) < 32 for ch in val):
            errs.append(f"LINE_{line_no}:CONTROL_CHAR:{field_name}")
        errs.extend(_scan_text_for_pii(val, f"line_{line_no}.{field_name}"))

    return errs


def verify_append_only_lines(base_lines: Sequence[str], current_lines: Sequence[str]) -> list[str]:
    """Verify current_lines preserves base_lines byte-for-byte as an immutable prefix."""
    errors: list[str] = []
    if len(current_lines) < len(base_lines):
        errors.append(f"APPEND_ONLY_TRUNCATED:base={len(base_lines)}:current={len(current_lines)}")
    for idx, base_line in enumerate(base_lines):
        if idx >= len(current_lines):
            break
        if current_lines[idx] != base_line:
            errors.append(f"APPEND_ONLY_MUTATED:line={idx + 1}")
    return errors


def _read_git_base_lines(repo_root: Path, base_ref: str, ledger_rel: str) -> tuple[list[str] | None, str | None]:
    spec = f"{base_ref}:{ledger_rel}"
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "show", spec],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return None, f"GIT_BASE_READ_FAILED:{spec}:{proc.stderr.strip()}"
    return [ln for ln in proc.stdout.splitlines() if ln.strip()], None


def verify_sha256sums(repo_root: Path, regular_rels: set[str]) -> list[str]:
    """Verify SHA256SUMS.txt bijection and exact digests against all regular non-.git repo files."""
    errors: list[str] = []
    sums_path = repo_root / "SHA256SUMS.txt"
    try:
        raw_lines = sums_path.read_text(encoding="utf-8").splitlines()
    except (UnicodeDecodeError, OSError) as exc:
        return [f"SHA256SUMS_READ_ERROR:{exc}"]

    expected_rels = regular_rels - {"SHA256SUMS.txt"}
    seen: dict[str, str] = {}
    for idx, ln in enumerate(raw_lines, start=1):
        m = _SUMS_LINE_RE.match(ln)
        if m is None:
            errors.append(f"SHA256SUMS_MALFORMED:line={idx}")
            continue
        digest, rel = m.group(1), m.group(2)
        if rel == "SHA256SUMS.txt" or rel in seen or ".." in rel.split("/"):
            errors.append(f"SHA256SUMS_INVALID_ENTRY:{rel}")
            continue
        seen[rel] = digest

    if set(seen.keys()) != expected_rels:
        missing = sorted(expected_rels - set(seen.keys()))
        extra = sorted(set(seen.keys()) - expected_rels)
        errors.append(f"SHA256SUMS_BIJECTION_MISMATCH:missing={missing}:extra={extra}")

    for rel, exp_sha in sorted(seen.items()):
        if rel in expected_rels and _sha256_file(repo_root / rel) != exp_sha:
            errors.append(f"SHA256SUMS_MISMATCH:{rel}")
    return errors


def scan_repo_hygiene(repo_root: Path) -> list[str]:
    """Check repository for clutter, symlinks/hardlinks/FIFOs, PII/paths, CDNs, unsafe DOM, and SHA256SUMS."""
    if stat.S_ISLNK(os.lstat(repo_root).st_mode):
        return [f"SYMLINK_FORBIDDEN:{repo_root}"]
    errors: list[str] = []
    root = repo_root.resolve()
    regular_files: list[tuple[str, Path]] = []
    for p in sorted(root.rglob("*")):
        rel_path = p.relative_to(root)
        if ".git" in rel_path.parts:
            continue
        rel = rel_path.as_posix()
        if p.name == "__pycache__" or p.suffix in (".pyc", ".pyo"):
            errors.append(f"CLUTTER_FORBIDDEN:{rel}")
            continue
        st = os.lstat(p)
        if stat.S_ISLNK(st.st_mode):
            errors.append(f"SYMLINK_FORBIDDEN:{rel}")
            continue
        if stat.S_ISDIR(st.st_mode):
            continue
        if not stat.S_ISREG(st.st_mode):
            errors.append(f"NON_REGULAR_FORBIDDEN:{rel}")
            continue
        if st.st_nlink != 1:
            errors.append(f"HARDLINK_FORBIDDEN:{rel}:nlink={st.st_nlink}")
            continue
        regular_files.append((rel, p))

    if errors:
        return errors

    regular_rels = {rel for rel, _ in regular_files}
    if "SHA256SUMS.txt" in regular_rels:
        errors.extend(verify_sha256sums(root, regular_rels))

    for rel, p in regular_files:
        if p.suffix.lower() in _TEXT_SCAN_EXTS:
            try:
                text = p.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError) as exc:
                errors.append(f"READ_ERROR:{rel}:{exc}")
                continue
            errors.extend(_scan_text_for_pii(text, rel))
            if p.suffix.lower() == ".html" and _EXTERNAL_CDN_RE.search(text):
                errors.append(f"EXTERNAL_CDN_FORBIDDEN:{rel}")
            if p.suffix.lower() == ".js" and _UNSAFE_DOM_RE.search(text):
                errors.append(f"UNSAFE_DOM_FORBIDDEN:{rel}")
    return errors


def verify_ledger(
    ledger_path: Path,
    *,
    base_file: Path | None = None,
    base_ref: str | None = None,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Run all ledger schema, URL, append-only, and optional repo hygiene checks."""
    errors: list[str] = []
    try:
        clean_path = _walk_regular_file(ledger_path)
        raw_text = clean_path.read_text(encoding="utf-8")
    except (ValueError, UnicodeDecodeError, OSError) as exc:
        return {"ok": False, "count": 0, "errors": [f"LEDGER_READ_ERROR:{exc}"]}

    raw_lines = raw_text.splitlines()
    if any(not ln.strip() for ln in raw_lines):
        errors.append("BLANK_LINE_FORBIDDEN")
    non_empty = [ln for ln in raw_lines if ln.strip()]
    if not non_empty:
        errors.append("LEDGER_EMPTY")

    seen_pairs: set[tuple[str, str]] = set()
    valid_count = 0
    for idx, line in enumerate(non_empty, start=1):
        try:
            obj = loads_json_strict(line)
        except Exception as exc:
            errors.append(f"LINE_{idx}:JSON_PARSE_ERROR:{exc}")
            continue
        row_errs = _validate_entry(obj, idx, idx)
        if row_errs:
            errors.extend(row_errs)
            continue
        pair = (obj["contributor_handle"].lower(), obj["pr_or_url"].rstrip("/").lower())
        if pair in seen_pairs:
            errors.append(f"LINE_{idx}:DUPLICATE_ENTRY:{pair[0]}:{pair[1]}")
            continue
        seen_pairs.add(pair)
        valid_count += 1

    if base_file is not None:
        try:
            clean_base = _walk_regular_file(base_file)
            base_lines = [ln for ln in clean_base.read_text(encoding="utf-8").splitlines() if ln.strip()]
            errors.extend(verify_append_only_lines(base_lines, non_empty))
        except (ValueError, UnicodeDecodeError, OSError) as exc:
            errors.append(f"BASE_FILE_READ_ERROR:{exc}")

    if base_ref is not None:
        effective_root = (repo_root or clean_path.parent.parent).resolve()
        try:
            rel_str = clean_path.resolve().relative_to(effective_root).as_posix()
        except ValueError:
            errors.append("BASE_REF_LEDGER_OUTSIDE_REPO")
        else:
            base_lines, git_err = _read_git_base_lines(effective_root, base_ref, rel_str)
            if git_err is not None:
                errors.append(git_err)
            else:
                errors.extend(verify_append_only_lines(base_lines or [], non_empty))

    if repo_root is not None:
        errors.extend(scan_repo_hygiene(repo_root))

    return {
        "ok": len(errors) == 0,
        "count": valid_count,
        "errors": errors,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify your-prs-matter append-only JSONL ledger and repo hygiene.")
    parser.add_argument("--ledger", type=Path, default=Path("ledgers/winners.jsonl"), help="Path to winners.jsonl")
    parser.add_argument("--base-file", type=Path, default=None, help="Base winners.jsonl file for append-only check")
    parser.add_argument("--base-ref", type=str, default=None, help="Git ref (e.g. origin/main) for append-only check")
    parser.add_argument("--repo-root", type=Path, default=None, help="Optional repo root for hygiene/.pyc/CDN/SHA256SUMS scan")
    args = parser.parse_args(argv)
    res = verify_ledger(
        args.ledger,
        base_file=args.base_file,
        base_ref=args.base_ref,
        repo_root=args.repo_root,
    )
    print(json.dumps(res, indent=2, sort_keys=True))
    return 0 if res["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
