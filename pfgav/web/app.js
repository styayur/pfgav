// SPDX-License-Identifier: AGPL-3.0-only
"use strict";

const byId = id => document.getElementById(id);
const label = value => value[0].toUpperCase() + value.slice(1).toLowerCase().replaceAll("_", " ");
const percent = value => value == null ? "Unknown" : value + "%";
const message = byId("message");
const query = byId("query");
const filter = byId("status");
let audit;
let policy;

// Treat every string, including evidence and policy text, as plain text.
function el(tag, ...content) {
  const node = document.createElement(tag);
  node.append(...content);
  return node;
}

function state(value) {
  const span = el("span", label(value));
  span.className = "state";
  span.dataset.state = value;
  return span;
}

function facts(pairs, readings = false) {
  const dl = el("dl");
  if (readings) dl.className = "readings";
  for (const [key, value] of pairs) {
    const dt = el("dt", key);
    const dd = el("dd", value ?? "Unknown");
    if (readings) dl.append(el("div", dt, dd));
    else dl.append(dt, dd);
  }
  return dl;
}

function row(...content) {
  const item = el("div", ...content);
  item.className = "row";
  return item;
}

function showOverview() {
  const view = byId("overview");
  const {verified, total, complete} = audit.coverage;
  view.replaceChildren(facts([
    ["Governance service", state(audit.governance)],
    ["Verified observations", verified + " / " + total],
    ["Portfolio assurance", state(audit.assurance)],
  ], true));
  if (total) {
    const progress = el("progress");
    progress.value = verified / total;
    progress.setAttribute("aria-label", "Verified observations");
    view.append(progress);
  }
  view.append(el("p", complete ? "Observation coverage complete." : "Coverage incomplete. Some evidence is unavailable."));
  for (const issue of audit.issues ?? []) view.append(row("Observation issue", state(issue)));
  view.append(el("h2", "Decisions"), row("External blockers", state(audit.external_blockers)));
  for (const item of audit.blockers ?? []) {
    view.append(el("details", el("summary", item.advisory), facts([
      ["Repository ID", item.repository_id], ["Gate", item.gate],
      ["Run ID", item.run_id], ["Observed", item.observed_at],
    ])));
  }
  view.append(row("PFGAV release eligibility", state(audit.release_eligibility)));
  const alerts = audit.repositories.filter(repo => !["PASS", "NOT_APPLICABLE"].includes(repo.status));
  if (alerts.length) view.append(el("h2", "Repository exceptions"), ...alerts.map(repository));
}

function repository(repo) {
  const protectedBranch = repo.protected == null ? "Unknown" : (repo.protected ? "Yes" : "No");
  return el("details", el("summary", repo.name, state(repo.status)), facts([
    ["Reason", repo.reason || "No additional detail"],
    ["Repository ID", repo.id], ["Profile", repo.profile],
    ["Archived", repo.archived ? "Yes" : "No"], ["Branch protected", protectedBranch],
    ["Commit", el("code", repo.sha ?? "Unknown")], ["Source", el("code", repo.source)],
  ]));
}

function filterRepositories() {
  const needle = query.value.toLowerCase().trim();
  const matches = audit.repositories.filter(repo =>
    repo.name.toLowerCase().includes(needle) && (!filter.value || repo.status === filter.value));
  const total = audit.repositories.length;
  byId("count").textContent = total
    ? matches.length + " of " + total + (total === 1 ? " repository" : " repositories")
    : "No public repositories in this snapshot.";
  byId("results").replaceChildren(...matches.map(repository));
}

function showEvidence() {
  const view = byId("evidence");
  view.replaceChildren(facts([
    ["Observed", audit.observed_at], ["Policy", audit.policy],
    ["API requests", audit.requests + " / " + audit.budget],
    ["Revalidated hits", audit.reused],
    ["Conditional requests", audit.conditional], ["Hit rate", percent(audit.cache_hit_pct)],
    ["Retries", audit.retries], ["Collection time", audit.elapsed_ms == null ? null : audit.elapsed_ms + " ms"],
    ["Snapshot digest", el("code", audit.digest)],
  ]), el("p", "Core checked the snapshot against its digest. The digest alone cannot prove who supplied the data."),
  el("details", el("summary", "Portfolio gates"),
    facts(Object.entries(audit.gates).map(([key, value]) => [key, state(value)]))),
  el("h2", "Source records"), ...audit.repositories.map(repository));
}

function showPolicies() {
  const view = byId("policies");
  view.replaceChildren(el("p", "Installed specification · " + policy.version));
  for (const section of policy.sections) {
    view.append(el("h2", section.title.en));
    for (const rule of section.rules) {
      view.append(el("details", el("summary", el("code", rule.id), rule.title.en),
        el("p", rule.text.en), facts([["Scope", rule.scope.en],
          ["Verification", rule.verify.en], ["Exception", rule.exception.en]])));
    }
  }
}

function showPGI() {
  const pgi = audit.pgi;
  const titles = new Map(policy?.sections.flatMap(section =>
    section.rules.map(rule => [rule.id, rule.title.en])));
  const view = byId("pgi");
  const modern = pgi.version === "0.2";
  view.replaceChildren(facts([
    ["Observed risks", modern ? pgi.risks.length : null], ["Coverage", percent(pgi.coverage)],
    ["Evidence gaps", modern ? pgi.gaps.length : null],
  ], true), el("p", "PGI " + pgi.version + (modern
    ? " · Open a dimension to inspect the evidence. An unknown dimension has no maturity value."
    : " · Foundation snapshot. Run a new audit to collect current measurements.")));
  const metrics = [...pgi.metrics].sort((a, b) => Number(b.state === "FAIL") - Number(a.state === "FAIL"));
  for (const m of metrics) {
    const title = titles.get(m.indicator ?? m.id) ?? "Principle";
    const summary = el("summary", el("code", m.indicator ?? m.id), title, state(m.state));
    summary.className = "row";
    view.append(el("details", summary, facts(modern ? [
      ["Failed units", m.failed_units.join(", ") || "None observed"],
      ["Missing units", m.missing_units.join(", ") || "None listed"],
      ["Reason", label(m.reason)], ["Source", label(m.source)],
      ["Observed / expected", m.observed + " / " + (m.expected ?? "unknown")],
      [m.indicator === "M04" ? "Reuse rate" : "Maturity proxy", percent(m.percent)],
      ["Credibility", label(m.credibility)], ["Confidence", label(m.confidence)],
    ] : [["Legacy proxy", m.implemented ? "Implemented" : "Unavailable"]])));
  }
}

function navigate() {
  const links = [...document.querySelectorAll("nav a")];
  const active = links.find(link => link.hash === location.hash) ?? links[0];
  for (const link of links) {
    if (link === active) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
    const target = link.hash.slice(1);
    byId(target).hidden = link !== active || (target !== "policies" && !audit);
  }
  message.hidden = Boolean(audit) || active.hash === "#policies";
  document.title = active.textContent + " · PFGAV";
}

async function load() {
  byId("reload").disabled = true;
  audit = null;
  policy = null;
  byId("scope").replaceChildren(el("h1", "Local audit"));
  message.textContent = "Reading the local snapshot…";
  for (const id of ["overview", "results", "evidence", "pgi"]) byId(id).replaceChildren();
  navigate();
  try {
    const response = await fetch("/policies");
    if (!response.ok) throw Error();
    policy = await response.json();
    showPolicies();
  } catch {
    policy = null;
    byId("policies").textContent = "The installed specification could not be read.";
  }
  try {
    const response = await fetch("/snapshot");
    if (response.status === 204) {
      message.textContent = "No snapshot yet. Run pfgav audit OWNER in the terminal, then reload.";
    } else if (response.status === 403) {
      message.textContent = "Access restricted. Check that your local snapshot is readable.";
    } else if (response.status === 422) {
      message.textContent = "Cannot verify this snapshot. Check the file with pfgav verify.";
    } else {
      if (!response.ok) throw Error();
      audit = await response.json();
      showOverview();
      showEvidence();
      showPGI();
      const statuses = new Set(audit.repositories.map(repo => repo.status));
      const selected = filter.value;
      filter.replaceChildren(new Option("All statuses", ""),
        ...Array.from(statuses, key => new Option(label(key), key)));
      if (statuses.has(selected)) filter.value = selected;
      filterRepositories();
      byId("scope").replaceChildren(el("h1", audit.owner), state(audit.status), el("time", audit.observed_at));
    }
  } catch {
    audit = null;
    message.textContent = "Could not load the audit. Check the local viewer and reload.";
  } finally {
    byId("reload").disabled = false;
    navigate();
  }
}

query.addEventListener("input", filterRepositories);
filter.addEventListener("change", filterRepositories);
byId("info").onclick = () => document.querySelector("dialog").showModal();
byId("reload").onclick = load;
window.addEventListener("hashchange", navigate);
load();
