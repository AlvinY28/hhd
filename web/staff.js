const el = (id) => document.getElementById(id);
const session = document.querySelector('meta[name="session"]').content;
const statusLabels = {
  answered: "Answered", clarify: "Awaiting student", human: "Needs staff review", refused: "Privacy refusal",
};
const officeLabels = {
  registrar: "Office of the Registrar", international_student: "International Student Services",
  financial_aid: "Office of Student Financial Aid", it: "UW-IT",
  housing: "Housing & Food Services", unknown: "Husky Help Desk",
};
let cases = [];
let selectedId = null;
let loaded = false;

function officeName(key) {
  return officeLabels[key] || (key ? key.replaceAll("_", " ") : "Unassigned");
}

function item(tag, text, className) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function badge(status) {
  const node = item("span", statusLabels[status] || "Unspecified", "badge");
  node.dataset.status = status;
  return node;
}

function timestamp(value, compact = false) {
  if (!value) return item("span", "Time unavailable");
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return item("span", value);
  const format = compact ? { month: "short", day: "numeric" } : { dateStyle: "medium", timeStyle: "short" };
  const node = item("time", date.toLocaleString("en-US", format));
  node.dateTime = value;
  node.title = date.toLocaleString();
  return node;
}

function showDetail(record) {
  const panel = el("case-detail");
  panel.setAttribute("aria-labelledby", record ? "detail-title" : "empty-title");
  el("detail-empty").hidden = Boolean(record);
  el("detail-content").hidden = !record;
  panel.querySelector(".back-link").hidden = !record;
  if (!record) {
    el("empty-copy").textContent = cases.length
      ? "Choose another status to view a case."
      : "Case histories appear here after a student writes to the desk.";
    return;
  }
  el("case-reference").textContent = record.id;
  el("detail-title").textContent = record.subject || "Untitled case";
  el("detail-status").replaceChildren(badge(record.status));
  el("detail-office").textContent = officeName(record.office);
  const entries = record.entries || [];
  const timeline = el("timeline");
  timeline.replaceChildren();
  for (const entry of entries) {
    const step = item("li");
    const heading = item("div", null, "step-heading");
    heading.append(item("strong", statusLabels[entry.decision] || "Decision recorded"), timestamp(entry.time));
    step.append(heading, item("div", officeName(entry.office), "step-office"));
    if (entry.note) step.append(item("p", entry.note));
    timeline.append(step);
  }
  if (!entries.length) timeline.append(item("li", "No decisions have been recorded."));
}

function chooseCase(record, moveFocus) {
  selectedId = record?.id || null;
  for (const button of el("case-list").querySelectorAll("button")) {
    if (button.dataset.id === selectedId) button.setAttribute("aria-current", "true");
    else button.removeAttribute("aria-current");
  }
  showDetail(record);
  if (moveFocus && record) {
    const narrow = window.matchMedia("(max-width: 760px)").matches;
    el("detail-title").focus({ preventScroll: !narrow });
  }
}

function renderQueue() {
  const filter = el("filter").value;
  const visible = cases.filter((record) => filter === "all" || record.status === filter);
  el("case-count").textContent = visible.length + (visible.length === 1 ? " case" : " cases");
  const list = el("case-list");
  list.replaceChildren();
  for (const record of visible) {
    const row = item("li");
    const button = item("button");
    button.type = "button";
    button.dataset.id = record.id;
    button.setAttribute("aria-controls", "case-detail");
    const meta = item("span", null, "row-meta");
    meta.append(badge(record.status), timestamp(record.updated_at, true));
    const office = officeName(record.office);
    const subject = record.subject || "Untitled case";
    button.append(meta, item("strong", subject, "row-subject"));
    if (!subject.endsWith(" · " + office)) button.append(item("span", office, "row-office"));
    button.onclick = () => chooseCase(record, true);
    row.append(button);
    list.append(row);
  }
  el("list-empty").hidden = visible.length > 0;
  el("list-empty").textContent = cases.length ? "No cases match this status." : "The case queue is empty.";
  chooseCase(visible.find((record) => record.id === selectedId) || visible[0], false);
}

async function refresh() {
  const button = el("refresh");
  if (button.disabled) return;
  button.disabled = true;
  el("feedback").textContent = "Loading cases…";
  try {
    const response = await fetch("/api/staff/cases", {
      headers: { "X-Inbox-Session": session }, cache: "no-store",
    });
    if (!response.ok) throw Error();
    const payload = await response.json();
    if (!Array.isArray(payload.cases)) throw Error();
    cases = payload.cases;
    el("filter").disabled = false;
    renderQueue();
    el("feedback").textContent = "";
    loaded = true;
  } catch {
    el("feedback").textContent = loaded
      ? "Could not refresh. The last case list is still shown."
      : "Could not load cases. Use Refresh to try again.";
    if (!loaded) el("empty-copy").textContent = "Case details will appear when the inbox is connected.";
  } finally {
    button.disabled = false;
  }
}

el("filter").onchange = renderQueue;
el("refresh").onclick = refresh;
refresh();
