// SPDX-License-Identifier: AGPL-3.0-only
"use strict";

const byId = id => document.getElementById(id);
const label = value => value[0].toUpperCase() + value.slice(1).toLowerCase().replaceAll("_", " ");
const percent = value => value == null ? "Unknown" : value + "%";
const message = byId("message");
const query = byId("query");
const filter = byId("status");
const group = byId("portfolio");
const dimension = byId("metric");
const finding = byId("finding");
let audit;
let batch;
let selected;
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
  if (batch) return filterBatch(needle);
  if (!audit) return;
  const matches = audit.repositories.filter(repo =>
    repo.name.toLowerCase().includes(needle) && (!filter.value || repo.status === filter.value));
  const total = audit.repositories.length;
  byId("count").textContent = total
    ? matches.length + " of " + total + (total === 1 ? " repository" : " repositories")
    : "No public repositories in this snapshot.";
  byId("results").replaceChildren(...matches.map(repository));
}

function options(control, title, values, display = value => value) {
  const previous = control.value;
  control.replaceChildren(new Option(title, ""),
    ...Array.from(values, key => new Option(display(key), key)));
  if (values.has(previous)) control.value = previous;
}

function metricTitles() {
  return new Map(policy?.sections.flatMap(section =>
    section.rules.map(rule => [rule.id, rule.title.en])));
}

function inspect(item, target, indicator) {
  selected = item;
  audit = item.snapshot;
  showOverview();
  showEvidence();
  showPGI(indicator);
  location.hash = target;
  navigate();
  const destination = byId(target).querySelector("details[open] summary") ?? byId("scope").querySelector("h1");
  destination.tabIndex = -1;
  destination.focus();
}

function jump(text, action) {
  const button = el("button", text);
  button.className = "jump";
  button.onclick = action;
  return button;
}

const outcome = item => item.snapshot?.status ?? "UNKNOWN";
const metricId = m => m.indicator ?? m.id;
const gap = m => m.state === "UNKNOWN" || (m.indicator && m.percent == null);

function filterBatch(needle) {
  const rows = [];
  for (const item of batch.results) {
    const {snapshot, portfolio, target, repository_id, profile} = item;
    const status = outcome(item);
    if ((group.value && portfolio !== group.value) || (filter.value && status !== filter.value)) continue;
    const text = [portfolio, target, repository_id, profile, ...(snapshot?.issues ?? [batch.stopped ?? "unknown"])];
    if (!text.some(value => String(value).toLowerCase().includes(needle))) continue;
    const metrics = snapshot?.pgi.metrics ?? [];
    const matches = metrics.filter(m =>
      (!dimension.value || dimension.value === metricId(m)) &&
      (!finding.value || (finding.value === "GAP" ? gap(m) : m.state === finding.value)));
    if ((dimension.value || finding.value) && !matches.length &&
        (snapshot || (finding.value && finding.value !== "GAP"))) continue;
    const title = el("h2", target, state(status));
    const article = el("article", title, el("small", portfolio + " · " + profile + " · ID " + (repository_id ?? "unknown")));
    article.className = "batch-row";
    if (!snapshot) {
      article.append(el("p", "No snapshot. Collection stopped (" + label(batch.stopped ?? "unknown") + ")."));
    } else {
      const focus = (dimension.value || finding.value) ? metricId(matches[0]) : null;
      const failures = metrics.filter(m => m.state === "FAIL").map(metricId);
      const gaps = metrics.filter(gap).length;
      if (snapshot.issues.length) article.append(el("p", snapshot.issues.map(label).join(" · ")));
      if (focus) {
        const m = matches[0];
        const detail = el("span", el("code", focus), state(m.state));
        detail.className = "finding";
        article.append(detail);
      } else if (failures.length) {
        article.append(el("p", state("FAIL"), " · " + failures.join(", ")));
      }
      article.append(jump(focus ? "Inspect " + focus : "PGI · " + gaps + (gaps === 1 ? " gap" : " gaps"),
        () => inspect(item, "pgi", focus)), jump("Evidence", () => inspect(item, "evidence")));
    }
    rows.push(article);
  }
  byId("count").textContent = rows.length + " of " + batch.results.length + " targets";
  byId("results").replaceChildren(...rows);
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
  if (selected) {
    view.append(el("h2", "Batch context"), facts([
      ["Portfolio", selected.portfolio], ["Target", selected.target],
      ["Request limit", selected.limit], ["Batch requests", batch.requests + " / " + batch.budget],
      ["Batch digest", el("code", batch.digest)],
    ]));
  }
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

function showPGI(indicator) {
  const pgi = audit.pgi;
  const titles = metricTitles();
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
    const detail = el("details", summary, facts(modern ? [
      ["Failed units", m.failed_units.join(", ") || "None observed"],
      ["Missing units", m.missing_units.join(", ") || "None listed"],
      ["Reason", label(m.reason)], ["Source", label(m.source)],
      ["Observed / expected", m.observed + " / " + (m.expected ?? "unknown")],
      [m.indicator === "M04" ? "Reuse rate" : "Maturity proxy", percent(m.percent)],
      ["Credibility", label(m.credibility)], ["Confidence", label(m.confidence)],
    ] : [["Legacy proxy", m.implemented ? "Implemented" : "Unavailable"]]));
    if (m.indicator === "M01") {
      const branch = audit.repositories.filter(repo => ["static-site", "software"].includes(repo.profile) && !repo.archived);
      for (const repo of branch) detail.append(repository(repo));
    } else if (m.indicator === "M04") {
      detail.append(facts([["Revalidated hits", audit.reused], ["Conditional requests", audit.conditional]]));
    } else if (m.indicator === "M07") {
      detail.append(facts([["API requests", audit.requests + " / " + audit.budget],
        ["Retries", audit.retries], ["Collection issues", audit.issues.map(label).join(", ") || "None observed"]]));
    }
    detail.open = Boolean(indicator && indicator === metricId(m));
    view.append(detail);
  }
}

function navigate() {
  const links = [...document.querySelectorAll("nav a")];
  const active = links.find(link => link.hash === location.hash &&
    (!batch || selected || ["#policies", "#repositories", "#remediation"].includes(link.hash))) ??
    (batch ? links.find(link => link.hash === "#repositories") : links[0]);
  const list = batch && (!selected || active.hash === "#repositories" || ["#policies", "#remediation"].includes(active.hash));
  for (const link of links) {
    if (link === active) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
    const target = link.hash.slice(1);
    link.hidden = Boolean(list && !["policies", "repositories", "remediation"].includes(target));
    byId(target).hidden = link !== active || (!["policies", "remediation"].includes(target) && !audit && !batch);
  }
  if (batch) {
    byId("scope").replaceChildren(...(list
      ? [el("h1", "Batch audit"), state(batch.status), el("small", batch.requests + " / " + batch.budget + " requests")]
      : [el("h1", selected.target), state(audit.status), el("small", selected.portfolio), el("time", audit.observed_at)]));
  }
  message.hidden = Boolean(audit || batch) || ["#policies", "#remediation"].includes(active.hash);
  document.title = active.textContent + " · PFGAV";
}

async function showRemediation() {
  const view = byId("remediation");
  view.replaceChildren();
  try {
    const response = await fetch("/remediation");
    if (response.status === 204) {
      view.append(el("h2", "Pending work"), el("p", "Open a local plan or status export with ",
        el("code", "pfgav gui --remediation FILE"), "."));
      return;
    }
    if (!response.ok) throw Error();
    const {plan, events, state: outcome} = await response.json();
    const expired = plan.expires * 1000 <= Date.now();
    view.append(el("h2", plan.repository), row(plan.benefit, state(outcome)),
      facts([["Risk", plan.risk], ["Scope", plan.scope.join(", ")],
        ["Baseline", el("code", plan.base)], ["Checks", plan.checks.join(", ")]]),
      el("h2", "Proposed change"), el("pre", plan.preview),
      el("details", el("summary", "Requested authority · " + (expired ? "Expired" : "Unverified")),
        facts([["Principal", plan.authority], ["Operations", plan.operations.join(", ")],
               ["Until", new Date(plan.expires * 1000).toISOString()], ["Recovery", plan.rollback],
               ["Plan", el("code", plan.id)]])),
      el("h2", "Execution history"));
    if (!events.length) view.append(el("p", "Pending review. No events recorded."));
    for (const event of events) {
      const stamp = new Date(event.at * 1000).toISOString();
      view.append(row(stamp, event.event + (event.reason ? " · " + event.reason : "")));
    }
  } catch {
    view.textContent = "Cannot read this remediation export.";
  }
}

async function load() {
  byId("reload").disabled = true;
  audit = batch = selected = null;
  policy = null;
  group.hidden = byId("dimensions").hidden = true;
  for (const control of [group, dimension, filter]) control.replaceChildren();
  query.value = finding.value = "";
  byId("scope").replaceChildren(el("h1", "Local audit"));
  message.textContent = "Reading the local snapshot…";
  for (const id of ["overview", "results", "evidence", "pgi"]) byId(id).replaceChildren();
  navigate();
  try {
    await showRemediation();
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
      const data = await response.json();
      if (data.schema === "pfgav-batch/1") {
        batch = data;
        const titles = metricTitles();
        const indicators = Array.from({length: 10}, (_, index) => "M" + String(index + 1).padStart(2, "0"));
        options(dimension, "All dimensions", new Set(indicators),
          key => key + (titles.has(key) ? " · " + titles.get(key) : ""));
        options(group, "All portfolios", new Set(batch.results.map(item => item.portfolio)));
        options(filter, "All statuses", new Set(batch.results.map(outcome)), label);
        group.hidden = group.options.length <= 2;
        byId("dimensions").hidden = false;
      } else {
        audit = data;
        showOverview();
        showEvidence();
        showPGI();
        options(filter, "All statuses", new Set(audit.repositories.map(repo => repo.status)), label);
        byId("scope").replaceChildren(el("h1", audit.owner), state(audit.status), el("time", audit.observed_at));
      }
      filterRepositories();
    }
  } catch {
    audit = batch = selected = null;
    message.textContent = "Could not load the audit. Check the local viewer and reload.";
  } finally {
    byId("reload").disabled = false;
    navigate();
  }
}

query.addEventListener("input", filterRepositories);
for (const control of [filter, group, dimension, finding]) control.addEventListener("change", filterRepositories);
byId("clear").onclick = () => {
  for (const control of [query, filter, group, dimension, finding]) control.value = "";
  filterRepositories();
  query.focus();
};
byId("info").onclick = () => document.querySelector("dialog").showModal();
byId("reload").onclick = load;
window.addEventListener("hashchange", navigate);
load();
