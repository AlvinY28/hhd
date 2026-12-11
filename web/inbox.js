const el = (id) => document.getElementById(id);
let replySubject = "";
let calendarTrigger = null;

function showThread(active) {
  el("inbox").classList.toggle("is-thread", active);
  el("thread").hidden = !active;
  el("letter-title").textContent = active ? "Email thread" : "New email";
}
el("new-email").onclick = () => window.location.reload();
function message(who, text, policy, attachment) {
  const card = document.createElement("article"),
    author = document.createElement("strong"),
    body = document.createElement("div");
  card.className = "message " + (who === "You" ? "student" : "desk");
  author.className = "who";
  author.textContent = who;
  body.className = "text";
  body.textContent = text
    .split("\n")
    .filter(
      (line) =>
        !line.startsWith("Source: ") && !line.startsWith("Attachment: "),
    )
    .join("\n");
  card.append(author, body);
  if (policy && /^https?:\/\//.test(policy.url)) {
    const link = document.createElement("a");
    link.className = "source";
    link.href = policy.url;
    link.target = "_blank";
    link.rel = "noopener";
    link.textContent = "Source · " + policy.title;
    card.append(link);
  }
  if (attachment) {
    const b = document.createElement("button");
    b.className = "attachment";
    b.textContent = "Open in calendar";
    b.type = "button";
    b.onclick = () => openEvent(attachment, b);
    card.append(b);
  }
  showThread(true);
  el("thread").append(card);
  el("thread").scrollTop = el("thread").scrollHeight;
  return card;
}
el("compose").onsubmit = async (event) => {
  event.preventDefault();
  if (el("send").disabled) return;
  const text = el("body").value.trim(),
    subject = replySubject || el("subject").value.trim();
  if (!text || !subject) {
    el("status").textContent = "Enter a subject and a message.";
    el(subject ? "body" : "subject").focus();
    return;
  }
  el("send").disabled = true;
  el("new-email").disabled = true;
  el("body").disabled = true;
  el("subject").readOnly = true;
  const mine = message("You", text);
  el("body").value = "";
  el("status").textContent = "Waiting for the help desk…";
  try {
    const session = document.querySelector('meta[name="session"]').content;
    let resp = await fetch("/message", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Inbox-Session": session,
        Prefer: "respond-async",
      },
      body: JSON.stringify({ subject, body: text }),
    });
    let result = await resp.json();
    if (resp.status === 202) {
      const resultUrl = result.result_url;
      while (resp.status === 202) {
        await new Promise((resolve) => setTimeout(resolve, 550));
        resp = await fetch(resultUrl, { headers: { "X-Inbox-Session": session } });
        result = await resp.json();
      }
    }
    if (!resp.ok) throw Error(result.error);
    if (result.case_id) {
      el("case").textContent = result.case_id;
      el("case-info").hidden = false;
      replySubject = replySubject || "Re: " + result.reply_subject;
      el("send").textContent = "Send reply";
      el("compose-label").textContent = "Reply in this thread";
    }
    message("Husky Help Desk", result.reply, result.policy, result.calendar);
    el("new-email").hidden = false;
    if (["refused", "human"].includes(result.decision)) {
      el("compose").hidden = true;
    }
    el("status").textContent = "";
  } catch (e) {
    mine.remove();
    showThread(el("thread").childElementCount > 0);
    el("body").value = text;
    el("status").textContent = e.message;
    el("subject").readOnly = Boolean(replySubject);
  } finally {
    el("body").disabled = false;
    el("send").disabled = false;
    el("new-email").disabled = false;
    if (el("compose").hidden) el("new-email").focus({ preventScroll: true });
    else el("body").focus({ preventScroll: true });
  }
};
async function openEvent(key, trigger) {
  let data;
  try {
    const resp = await fetch("/calendar/" + encodeURIComponent(key));
    if (!resp.ok) throw Error();
    data = await resp.json();
  } catch {
    el("status").textContent = "The calendar file could not be opened. Try again.";
    return;
  }
  calendarTrigger = trigger;
  const [y, m, d] = data.date.split("-").map(Number),
    day = new Date(y, m - 1, d, 12);
  el("month").textContent = day.toLocaleDateString("en-US", {
    month: "long",
    year: "numeric",
  });
  el("event").textContent = data.title;
  el("description").textContent = data.description;
  el("day").textContent = day.toLocaleDateString("en-US", {
    weekday: "long",
    month: "long",
    day: "numeric",
    year: "numeric",
  });
  el("download").href = "/download/" + key;
  el("grid").replaceChildren();
  function cell(name, text) {
    const x = document.createElement("div");
    x.className = name;
    x.textContent = text;
    el("grid").append(x);
    return x;
  }
  for (const wd of ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"])
    cell("weekday", wd);
  const lead = new Date(y, m - 1, 1, 12).getDay(),
    n = new Date(y, m, 0, 12).getDate();
  for (let i = 0; i < Math.ceil((lead + n) / 7) * 7; i++) {
    let v = i + 1 - lead;
    const x = cell(v === d ? "selected" : "", v > 0 && v <= n ? String(v) : "");
    if (v === d) {
      const b = document.createElement("small");
      b.textContent = data.title;
      x.append(b);
    }
  }
  el("inbox").hidden = true;
  el("calendar").hidden = false;
  el("event").focus({ preventScroll: true });
}
el("back").onclick = () => {
  el("calendar").hidden = true;
  el("inbox").hidden = false;
  calendarTrigger?.focus();
};
