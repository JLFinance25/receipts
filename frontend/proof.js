// "How we test it" page: renders frontend/proof.json (built by eval/make_proof.py from the eval files).
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const pct = (a, b) => (b ? Math.round((100 * a) / b) + "%" : "–");
const NAMES = { wrong_key: "Marked answer moved to a wrong option", fake_quote: "Source sentence taken from a different note", edited_quote: "Two words changed inside the source sentence*" };

fetch("/static/proof.json", { cache: "no-store" }).then((r) => r.json()).then((d) => {
  const raw = d.raw;
  $("s-raw").textContent = raw.questions;
  $("s-raw-note").textContent = `${raw.runs} quizzes from ${d.model}, latest run (${d.comparison_run})`;
  $("s-removed").textContent = raw.removed;
  $("s-removed-note").textContent = `${pct(raw.removed, raw.questions)} of raw questions` + (raw.format_removed ? `, ${raw.format_removed} for broken format` : "");

  if (d.planted) {
    let c = 0, n = 0;
    $("planted").innerHTML = Object.entries(d.planted).map(([k, v]) => {
      c += v.caught; n += v.cases;
      return `<tr><td>${esc(NAMES[k] || k)}</td><td class="num">${v.caught} / ${v.cases}</td><td class="num">${pct(v.caught, v.cases)}</td></tr>`;
    }).join("");
    const wk = d.planted.wrong_key;
    if (wk) {
      $("s-planted").textContent = pct(wk.caught, wk.cases);
      $("s-planted-note").textContent = `${wk.caught} of ${wk.cases} planted wrong answers`;
    }
  }

  const h = d.hand_check;
  if (h && h.kept_marked) {
    $("s-hand").textContent = `${h.kept_right} / ${h.kept_marked}`;
    const total = h.kept_total || h.kept_marked;
    $("s-hand-note").textContent = h.kept_marked < total
      ? `marked right by a person (only ${h.kept_marked} of ${total} kept questions marked so far)`
      : `kept questions marked right by a person`;
  } else {
    $("s-hand").textContent = "Pending";
    $("s-hand-note").textContent = "a person has not marked the sheet yet";
  }

  $("cmp-note").textContent = `Same notes and prompt for each model, checker scoring the raw output (run ${d.comparison_run}).`;
  $("models").innerHTML = d.models.map((m) =>
    `<tr class="${m.chosen ? "chosen" : ""}"><td>${esc(m.model)}${m.chosen ? " <span class='muted small'>(chosen)</span>" : ""}</td><td class="num">${m.passed} / ${m.questions} (${pct(m.passed, m.questions)})</td><td class="num">${m.seconds ?? "–"}</td></tr>`).join("");

  $("caught").innerHTML = d.caught.length ? d.caught.map((c) => `
    <article class="caught-item">
      <p class="cq">${esc(c.question)}</p>
      <p class="lbl">Test run ${esc(c.run)}</p>
      <p class="ai-said"><span class="lbl">AI's answer</span> ${c.person === "right to remove" ? `<s>${esc(c.ai_answer)}</s>` : esc(c.ai_answer)}</p>
      <p class="lbl">Checker's reason: ${esc(c.reason)}</p>
      <p class="lbl">Person's check: ${esc(c.person)}</p>
      <div class="receipt"><span class="receipt-label">What the notes say · ${esc(c.note)}</span><blockquote>${esc(c.notes_say || "No matching passage was found in the notes.")}</blockquote></div>
    </article>`).join("") : `<p class="muted">No questions were removed in these runs.</p>`;
}).catch(() => { $("caught").innerHTML = `<p class="muted">Could not load proof.json. Run <code>uv run python eval/make_proof.py</code>.</p>`; });
