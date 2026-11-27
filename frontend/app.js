// Receipts front end: one page, four views (start, loading, quiz, results).
const $ = (id) => document.getElementById(id);
const notesEl = $("notes"), viewEl = $("notes-view");
const LS_KEY = "receipts-notes";
let quiz = null;      // { questions, dropped, stats }
let order = [];       // question indexes for this round
let pos = 0;          // position in order
let answers = {};     // question index -> chosen option index
let notesAtQuiz = "";
let lastBasic = false; // so "Try again" repeats the same kind of quiz // the exact notes the quiz was made from (spans point into this)
let timer = null;

function show(view) {
  for (const v of ["v-start", "v-loading", "v-quiz", "v-results"]) $(v).classList.toggle("hidden", v !== view);
}
function esc(s) { return String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])); }

// The server counts positions in whole characters; JavaScript counts an emoji as two. This slices the server's way.
function cut(t, a, b) { return Array.from(t).slice(a, b).join(""); }
// questions the checker removed (repeats are not removals), used by both screens so the counts match
function removedList() { return (quiz.dropped || []).filter((x) => !(x.reasons.length === 1 && x.reasons[0] === "duplicate question")); }

// ---------- notes box: autosave so nothing is lost ----------
function updateCount() { $("count").textContent = `${notesEl.value.length.toLocaleString()} characters`; }
try { notesEl.value = localStorage.getItem(LS_KEY) || ""; } catch {}
updateCount();
notesEl.addEventListener("input", () => {
  updateCount();
  try { localStorage.setItem(LS_KEY, notesEl.value); $("saved").textContent = "Saved in this browser"; } catch {}
});

function lockNotes(span) {
  notesEl.classList.add("hidden");
  viewEl.classList.remove("hidden");
  $("edit-notes").classList.remove("hidden");
  const t = notesAtQuiz;
  if (span) {
    viewEl.innerHTML = esc(cut(t, 0, span[0])) + "<mark id='hl'>" + esc(cut(t, span[0], span[1])) + "</mark>" + esc(cut(t, span[1]));
    const hl = $("hl");
    if (hl) hl.scrollIntoView({ block: "center", behavior: "smooth" });
  } else {
    viewEl.textContent = t;
  }
}
function unlockNotes() {
  viewEl.classList.add("hidden");
  notesEl.classList.remove("hidden");
  $("edit-notes").classList.add("hidden");
}
$("edit-notes").onclick = () => { unlockNotes(); show("v-start"); notesEl.focus(); };

// ---------- samples + AI status ----------
fetch("/api/samples").then((r) => r.json()).then((list) => {
  for (const s of list) {
    const o = document.createElement("option");
    o.value = s.id; o.textContent = s.title; o.dataset.text = s.text;
    $("sample").appendChild(o);
  }
});
$("sample").onchange = (e) => {
  const o = e.target.selectedOptions[0];
  if (!o.value) return;
  unlockNotes(); show("v-start");
  notesEl.value = o.dataset.text; notesEl.dispatchEvent(new Event("input"));
  e.target.value = "";
};
function checkStatus() {
  fetch("/api/status").then((r) => r.json()).then((s) => {
    const el = $("ai-status");
    el.className = "ai-status " + (s.ai_up ? "up" : "down");
    el.textContent = s.ai_up ? `AI ready: ${s.model} (local)` : "AI offline: basic quiz only";
  }).catch(() => {});
}
checkStatus();

// ---------- make a quiz ----------
function showError(msg, kind) {
  const box = $("error");
  box.innerHTML = `<strong>That didn't work.</strong> ${esc(msg)}<div class="alert-actions"></div>`;
  const acts = box.querySelector(".alert-actions");
  if (kind === "service" || kind === "ai_output" || kind === "none_passed") {
    const retry = document.createElement("button"); retry.textContent = "Try again"; retry.onclick = () => makeQuiz(lastBasic);
    acts.appendChild(retry);
  }
  if (kind === "service") {
    const basic = document.createElement("button"); basic.textContent = "Make a basic quiz (no AI)"; basic.onclick = () => makeQuiz(true);
    acts.appendChild(basic);
  }
  box.classList.remove("hidden");
  show("v-start");
}

async function makeQuiz(basic) {
  lastBasic = !!basic;
  $("error").classList.add("hidden");
  const notes = notesEl.value;
  show("v-loading");
  $("st-write").className = "active"; $("st-check").className = "";
  const t0 = Date.now();
  clearInterval(timer);
  timer = setInterval(() => {
    const s = Math.round((Date.now() - t0) / 1000);
    $("elapsed").textContent = s;
  }, 500);
  let res, data;
  try {
    res = await fetch("/api/quiz", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ notes, n: +$("n").value, basic }),
    });
    data = await res.json();
  } catch {
    clearInterval(timer);
    return showError("Could not reach the Receipts app. Is it still running? Your notes are safe.", "service");
  }
  clearInterval(timer);
  checkStatus();
  if (!res.ok) return showError(data.message || "Unknown error.", data.error);
  quiz = data; notesAtQuiz = data.notes_used || notes; answers = {};
  order = quiz.questions.map((_, i) => i);
  start();
}
$("go").onclick = () => makeQuiz(false);

// ---------- quiz ----------
function start() { pos = 0; renderQ(); show("v-quiz"); }

function renderQ() {
  const qi = order[pos], q = quiz.questions[qi];
  $("q-pos").textContent = `Question ${pos + 1} of ${order.length}`;
  $("bar").style.width = `${(pos / order.length) * 100}%`;
  const ok = q.check && q.check.ok, basic = quiz.stats && quiz.stats.basic;
  $("q-check").className = "badge " + (ok ? "ok" : "warn");
  $("q-check").textContent = basic ? "Basic quiz (no AI)" : ok ? "Checked against your notes" : "Not verified";
  const nd = removedList().length;
  $("q-removed").classList.toggle("hidden", nd === 0);
  $("q-removed").textContent = nd ? `The checker removed ${nd} question${nd === 1 ? "" : "s"} it couldn't back up with your notes. See them on the results screen.` : "";
  $("q-text").textContent = q.question;
  const box = $("options"); box.innerHTML = "";
  q.options.forEach((o, i) => {
    const b = document.createElement("button");
    b.className = "opt"; b.type = "button";
    b.innerHTML = `<span class="key">${i + 1}</span><span>${esc(o)}</span>`;
    b.onclick = () => choose(i);
    box.appendChild(b);
  });
  $("feedback").classList.add("hidden");
  lockNotes(null);
}

function choose(i) {
  const qi = order[pos], q = quiz.questions[qi];
  if (qi in answers && $("feedback").classList.contains("hidden") === false) return;
  answers[qi] = i;
  const right = i === q.answer_index;
  [...$("options").children].forEach((b, j) => {
    b.disabled = true;
    if (j === q.answer_index) b.classList.add("correct");
    else if (j === i) b.classList.add("wrong");
  });
  $("fb-verdict").className = "verdict " + (right ? "good" : "bad");
  $("fb-verdict").textContent = right ? "Correct." : `Not quite. The answer is: ${q.options[q.answer_index]}`;
  $("fb-expl").textContent = q.explanation || "";
  const sp = q.check && q.check.span;
  // show the real sentence from the notes, not the AI's copy of it, so the receipt is always true
  $("fb-quote").textContent = sp ? cut(notesAtQuiz, sp[0], sp[1]).trim() : q.source_quote;
  const para = sp ? cut(notesAtQuiz, 0, sp[0]).split(/\n\s*\n/).length : 0;
  $("fb-where").textContent = sp ? `Highlighted in your notes · paragraph ${para}` : "Not found in your notes";
  $("next").textContent = pos + 1 < order.length ? "Next question" : "See results";
  $("feedback").classList.remove("hidden");
  lockNotes(q.check && q.check.span);
  $("next").focus();
}

$("next").onclick = () => {
  if (pos + 1 < order.length) { pos++; renderQ(); } else results();
};

document.addEventListener("keydown", (e) => {
  if ($("v-quiz").classList.contains("hidden") || e.target.tagName === "TEXTAREA") return;
  if (/^[1-4]$/.test(e.key) && $("feedback").classList.contains("hidden")) choose(+e.key - 1);
});

// ---------- results ----------
function results() {
  $("bar").style.width = "100%";
  const right = order.filter((qi) => answers[qi] === quiz.questions[qi].answer_index);
  const missed = order.filter((qi) => answers[qi] !== quiz.questions[qi].answer_index);
  $("score").textContent = `${right.length} / ${order.length}`;
  $("score-note").textContent = missed.length
    ? `Tap "Show in my notes" on each one you missed and reread that sentence, then retry.`
    : "All correct. Try a new quiz later to space out your practice.";
  $("retry-missed").classList.toggle("hidden", missed.length === 0);
  $("retry-missed").textContent = `Retry the ${missed.length} I missed`;
  $("retry-missed").onclick = () => { order = missed; start(); };

  const ul = $("review"); ul.innerHTML = "";
  for (const qi of [...missed, ...right]) {
    const q = quiz.questions[qi], ok = answers[qi] === q.answer_index;
    const li = document.createElement("li");
    li.className = ok ? "" : "missed";
    li.innerHTML = `<div class="rq">${ok ? "Right" : "Missed"}: ${esc(q.question)}</div>
      <div class="ra muted">Answer: ${esc(q.options[q.answer_index])}</div>`;
    const b = document.createElement("button"); b.type = "button"; b.textContent = "Show in my notes";
    b.onclick = () => lockNotes(q.check && q.check.span);
    li.appendChild(b);
    ul.appendChild(li);
  }
  const d = removedList();
  $("dropped-box").classList.toggle("hidden", d.length === 0);
  $("dropped-sum").textContent = `${d.length} question${d.length === 1 ? " was" : "s were"} removed by the checker before you saw ${d.length === 1 ? "it" : "them"}`;
  $("dropped").innerHTML = d.map((x) => `<li>${esc(x.question || "(blank)")} <em>(${esc(x.reasons.join("; "))})</em></li>`).join("");
  show("v-results");
  if (missed.length) lockNotes(quiz.questions[missed[0]].check && quiz.questions[missed[0]].check.span);
}
$("again").onclick = () => { unlockNotes(); makeQuiz(false); };
