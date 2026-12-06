"use strict";

const TARGET_ISSUE_BASE = "https://github.com/Atlas3DSS/your-prs-matter/issues/new";
const HANDLE_RE = /^@[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$/;
const REPO_RE = /^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?\/[A-Za-z0-9._-]{1,100}$/;

function isSafeGithubUrl(raw) {
  if (typeof raw !== "string") {
    return false;
  }
  try {
    const parsed = new URL(raw);
    if (parsed.protocol !== "https:" || parsed.hostname !== "github.com") {
      return false;
    }
    if (parsed.username || parsed.password) {
      return false;
    }
    return parsed.pathname.length > 1;
  } catch (_err) {
    return false;
  }
}

function buildNominateUrl() {
  const title = "Nominate a quiet winner PR";
  const body = [
    "Please include only public GitHub links and technical facts (zero personal data or emails).",
    "",
    "- Public GitHub @handle: @",
    "- Repository (owner/name):",
    "- Public GitHub PR or commit URL (https://github.com/...):",
    "- What concrete bug or insight they caught:",
    "- Why it matters:",
  ].join("\n");
  const params = new URLSearchParams({ title, body });
  return `${TARGET_ISSUE_BASE}?${params.toString()}`;
}

function buildChallengeUrl(entry) {
  const title = `Challenge entry #${entry.seq}: ${entry.contributor_handle} (${entry.repo})`;
  const body = [
    `Entry seq: ${entry.seq}`,
    `Contributor: ${entry.contributor_handle}`,
    `Source URL: ${entry.pr_or_url}`,
    "",
    "What appears inaccurate, unverifiable, or broken in this entry? Please cite public evidence only (zero personal data).",
  ].join("\n");
  const params = new URLSearchParams({ title, body });
  return `${TARGET_ISSUE_BASE}?${params.toString()}`;
}

function parseWinnersJsonl(text) {
  const rows = [];
  const lines = text.split(/\r?\n/);
  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i].trim();
    if (!line) {
      continue;
    }
    const obj = JSON.parse(line);
    if (
      obj &&
      obj.schema === "your-prs-matter-v1" &&
      obj.append_only === true &&
      obj.verified_public_url === true &&
      Number.isInteger(obj.seq) &&
      HANDLE_RE.test(obj.contributor_handle) &&
      REPO_RE.test(obj.repo) &&
      isSafeGithubUrl(obj.pr_or_url)
    ) {
      rows.push(obj);
    }
  }
  return rows;
}

function createEntryCard(entry) {
  const card = document.createElement("article");
  card.className = `card card-k2-${Math.abs(entry.seq - 1) % 6}`;

  const top = document.createElement("div");
  top.className = "card-top";

  const handleLink = document.createElement("a");
  handleLink.className = "handle-link";
  handleLink.textContent = entry.contributor_handle;
  handleLink.href = `https://github.com/${encodeURIComponent(entry.contributor_handle.slice(1))}`;
  handleLink.target = "_blank";
  handleLink.rel = "noopener noreferrer";

  const seqBadge = document.createElement("span");
  seqBadge.className = "seq-badge";
  seqBadge.textContent = `#${entry.seq}`;

  top.appendChild(handleLink);
  top.appendChild(seqBadge);

  const repoTag = document.createElement("span");
  repoTag.className = "repo-tag";
  repoTag.textContent = entry.repo;

  const caughtLabel = document.createElement("div");
  caughtLabel.className = "field-label";
  caughtLabel.textContent = "What they caught";

  const caughtBody = document.createElement("p");
  caughtBody.className = "field-body";
  caughtBody.textContent = String(entry.what_they_caught || "");

  const mattersLabel = document.createElement("div");
  mattersLabel.className = "field-label";
  mattersLabel.textContent = "Why it matters";

  const mattersBody = document.createElement("p");
  mattersBody.className = "field-body muted";
  mattersBody.textContent = String(entry.why_it_matters || "");

  const footer = document.createElement("div");
  footer.className = "card-footer";

  const verifyLink = document.createElement("a");
  verifyLink.className = "verify-link";
  verifyLink.href = entry.pr_or_url;
  verifyLink.target = "_blank";
  verifyLink.rel = "noopener noreferrer";
  verifyLink.textContent = "Verify Source";

  const challengeLink = document.createElement("a");
  challengeLink.className = "challenge-link";
  challengeLink.href = buildChallengeUrl(entry);
  challengeLink.target = "_blank";
  challengeLink.rel = "noopener noreferrer";
  challengeLink.textContent = "Challenge Entry";

  footer.appendChild(verifyLink);
  footer.appendChild(challengeLink);

  card.appendChild(top);
  card.appendChild(repoTag);
  card.appendChild(caughtLabel);
  card.appendChild(caughtBody);
  card.appendChild(mattersLabel);
  card.appendChild(mattersBody);
  card.appendChild(footer);
  return card;
}

function initWall() {
  const nominateBtn = document.getElementById("nominate-btn");
  if (nominateBtn) {
    nominateBtn.href = buildNominateUrl();
  }

  const searchInput = document.getElementById("search-input");
  const countStatus = document.getElementById("count-status");
  const filterWrap = document.getElementById("repo-filters");
  const wallEl = document.getElementById("wall");
  const emptyEl = document.getElementById("empty-state");
  const errorEl = document.getElementById("error-state");

  let allEntries = [];
  let activeRepo = "all";
  let query = "";

  function renderFilters() {
    filterWrap.textContent = "";
    const counts = new Map();
    for (const entry of allEntries) {
      counts.set(entry.repo, (counts.get(entry.repo) || 0) + 1);
    }
    const items = [["all", allEntries.length], ...Array.from(counts.entries()).sort((a, b) => a[0].localeCompare(b[0]))];
    for (const [repoKey, count] of items) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "pill";
      btn.setAttribute("aria-pressed", String(activeRepo === repoKey));
      btn.textContent = repoKey === "all" ? `All (${count})` : `${repoKey} (${count})`;
      btn.addEventListener("click", () => {
        activeRepo = repoKey;
        renderFilters();
        renderWall();
      });
      filterWrap.appendChild(btn);
    }
  }

  function renderWall() {
    const q = query.trim().toLowerCase();
    const filtered = allEntries.filter((entry) => {
      if (activeRepo !== "all" && entry.repo !== activeRepo) {
        return false;
      }
      if (!q) {
        return true;
      }
      const haystack = [
        entry.contributor_handle,
        entry.repo,
        entry.pr_or_url,
        entry.what_they_caught,
        entry.why_it_matters,
      ].join(" ").toLowerCase();
      return haystack.includes(q);
    });

    wallEl.textContent = "";
    const frag = document.createDocumentFragment();
    for (const entry of filtered) {
      frag.appendChild(createEntryCard(entry));
    }
    wallEl.appendChild(frag);
    countStatus.textContent = `Showing ${filtered.length} of ${allEntries.length} verified entries`;
    emptyEl.hidden = filtered.length > 0;
  }

  if (searchInput) {
    searchInput.addEventListener("input", (ev) => {
      query = ev.target.value || "";
      renderWall();
    });
  }

  fetch("ledgers/winners.jsonl", { cache: "no-store" })
    .then((resp) => {
      if (!resp.ok) {
        throw new Error(`HTTP ${resp.status} while loading ledgers/winners.jsonl`);
      }
      return resp.text();
    })
    .then((text) => {
      allEntries = parseWinnersJsonl(text);
      renderFilters();
      renderWall();
    })
    .catch((err) => {
      countStatus.textContent = "Unable to load ledger";
      errorEl.textContent = `Could not load ledgers/winners.jsonl (${err.message}). Serve over HTTP or GitHub Pages.`;
      errorEl.hidden = false;
    });
}

if (typeof document !== "undefined") {
  document.addEventListener("DOMContentLoaded", initWall);
}
