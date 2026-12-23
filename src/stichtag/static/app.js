const { animate, stagger, inView } = window.Motion;
const $ = id => document.getElementById(id), root = document.documentElement;
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const still = matchMedia("(prefers-reduced-motion: reduce)").matches, mouse = matchMedia("(hover: hover) and (pointer: fine)").matches;
const move = (what, how, options) => animate(what, how, still ? { duration: 0 } : options);
const SPRING = { type: "spring", stiffness: 380, damping: 32 };

const TEXT = {
  de: {
    skip: "Zur Suche springen", language: "Sprache", dark: "Dunkle Ansicht", headline: "Das EU-Recht am", question: "Ihre Frage", search: "Suchen",
    ask: "Frage zu diesen fünf Gesetzen", examples: "Beispielfragen", hits: "Fundstellen", wording: "Wortlaut",
    filter: "Auf ein Gesetz beschränken", move: "Stichtag verschieben", pick: "Datum wählen",
    proof: "Zwei kleine trainierte Modelle schlagen ein großes untrainiertes", proofTable: "Richtiger Absatz auf Platz 1",
    proof1: "Anteil der 1.413 Testfragen, bei denen der richtige Absatz auf Platz 1 steht. Alle Fragen betreffen MDR und LMIV, zwei Gesetze, die im Training nicht vorkamen.",
    proof2: "Die Testfragen sind deutsch und von einer KI geschrieben. Mit echten oder englischen Fragen kann das Ergebnis schlechter sein.",
    fine: "Das Datum meint die konsolidierte Fassung, nicht den Tag der Anwendbarkeit. Verbindlich ist nur das Amtsblatt. Keine Rechtsberatung. Quelle: EUR-Lex, © Europäische Union, CC BY 4.0. Die Texte wurden in Absätze zerlegt und Änderungsmarken entfernt.",
    bars: ["Stichwortsuche", "Großes Modell (8B), untrainiert", "Großes Modell mit untrainiertem Reranker", "Unsere zwei kleinen Modelle"],
    searching: "Suche läuft …", found: (n, ms) => `${n} Kandidaten nach ${ms} ms. Der Reranker liest sie jetzt einzeln.`, read: (n, of) => `Der Reranker hat ${n} von ${of} Absätzen gelesen.`,
    done: (day, law, s) => `Stand ${day}${law ? `, nur ${law}` : ""}. Fertig nach ${s} Sekunden.`,
    broken: "Die Suche wurde unterbrochen. Läuft „stichtag serve“ noch? Dann bitte erneut suchen.", noText: "Der Wortlaut konnte nicht geladen werden. Bitte den Absatz erneut anklicken.", noLaws: "Die Gesetze konnten nicht geladen werden. Bitte die Seite neu laden.",
    kept: n => `Vom Reranker auf Platz ${n} bestätigt. `, moved: (a, b) => `Vom Reranker von Platz ${a} auf ${b} gesetzt. `, keyword: n => n ? `Stichwortsuche: Platz ${n}.` : "Stichwortsuche: nicht unter den ersten 50.",
    empty: (day, law, first) => `Am ${day} gibt es ${law ? `für ${law}` : "hier"} noch keinen Text. Die erste Fassung ist vom ${first}.`, jump: d => `Zum ${d} springen`,
    period: (a, b) => `Wortlaut vom ${a} ${b ? `bis vor dem ${b}` : "bis heute offen"}.`, versions: "Fassungen", since: d => `ab ${d}`, atDay: "Fassung am Stichtag",
    first: "Erste Fassung", only: "Seit der ersten Fassung unverändert", view: "Änderungen anzeigen", lens: "Lupe", marked: "Markiert", clean: "Rein", hint: "Lupe über den Text halten: So stand es vorher.",
    eurlex: "Auf EUR-Lex öffnen", missing: "", changed: n => `${n.toLocaleString("de-DE")} Absätze neu oder geändert`,
  },
  en: {
    skip: "Skip to search", language: "Language", dark: "Dark mode", headline: "EU law on", question: "Your question", search: "Search",
    ask: "Ask about these five laws", examples: "Example questions", hits: "Results", wording: "Wording",
    filter: "Limit to one law", move: "Move the date", pick: "Choose a date",
    proof: "Two small trained models beat a large untrained one", proofTable: "Right paragraph in first place",
    proof1: "Share of 1,413 test questions with the right paragraph in first place. All of them are about the MDR and the FIC, two laws that were not part of the training.",
    proof2: "The test questions are in German and were written by an AI. Results may be lower with real questions, or in English.",
    fine: "The date refers to the consolidated version, not to the day the rules apply. Only the Official Journal is authentic. This is not legal advice. Source: EUR-Lex, © European Union, CC BY 4.0. Texts were split into paragraphs and change marks removed.",
    bars: ["Keyword search", "Large model (8B), untrained", "Large model with untrained reranker", "Our two small models"],
    searching: "Searching …", found: (n, ms) => `${n} candidates after ${ms} ms. The reranker is now reading them one by one.`, read: (n, of) => `The reranker has read ${n} of ${of} paragraphs.`,
    done: (day, law, s) => `As of ${day}${law ? `, ${law} only` : ""}. Finished in ${s} seconds.`,
    broken: "The search was interrupted. Is “stichtag serve” still running? Then please search again.", noText: "The wording could not be loaded. Please click the paragraph again.", noLaws: "The laws could not be loaded. Please reload the page.",
    kept: n => `Reranker confirmed place ${n}. `, moved: (a, b) => `Reranker moved it from place ${a} to ${b}. `, keyword: n => n ? `Keyword search: place ${n}.` : "Keyword search: not in the first 50.",
    empty: (day, law, first) => `There is no ${law ? `${law} ` : ""}text yet on ${day}. The first version is from ${first}.`, jump: d => `Jump to ${d}`,
    period: (a, b) => `Wording from ${a} ${b ? `until before ${b}` : "with no end date"}.`, versions: "Versions", since: d => `from ${d}`, atDay: "Version on your date",
    first: "First version", only: "Unchanged since the first version", view: "Show changes", lens: "Lens", marked: "Marked", clean: "Clean", hint: "Hold the lens over the text to see what it said before.",
    eurlex: "Open on EUR-Lex", missing: "EUR-Lex has no matching English paragraph for this one, so you see the German text.", changed: n => `${n.toLocaleString("en-GB")} paragraphs new or changed`,
  },
};
const EXAMPLES = [
  { de: "Bis wann dürfen Medizinprodukte mit alter Bescheinigung noch verkauft werden?", en: "Until when may medical devices with an old certificate still be sold?", on: "2024-01-01", act: "MDR" },
  { de: "Wie schnell muss ich eine Datenpanne melden?", en: "How quickly must I report a data breach?", on: "2026-12-22" },
  { de: "Wie viel hartes Eigenkapital braucht eine Bank mindestens?", en: "How much common equity does a bank need at least?", on: "2026-12-22" },
  { de: "Wie groß muss die Schrift auf Lebensmittelverpackungen sein?", en: "How large must the print on food packaging be?", on: "2020-01-01" },
];
const SCORES = [49, 79, 83, 89];

let lang = root.lang, T = TEXT[lang], laws = {}, act = null, on = "", asked = "", running = null, chosen = null, timer = 0, scene = null, shown = null, last = null, view = mouse ? "lens" : "marked";
const DAY = 864e5, FIRST = Date.UTC(2007, 0, 1), LAST = Date.UTC(2027, 11, 31), TOTAL = (LAST - FIRST) / DAY;
const iso = n => new Date(FIRST + n * DAY).toISOString().slice(0, 10), num = d => Math.round((Date.parse(d) - FIRST) / DAY), pct = d => 100 * num(d) / TOTAL + "%";
const locale = () => lang === "de" ? "de-DE" : "en-GB";
const date = (d, month = "long") => new Date(d).toLocaleDateString(locale(), { day: month === "long" ? "numeric" : "2-digit", month, year: "numeric", timeZone: "UTC" });
const lawName = a => lang === "en" ? { DSGVO: "GDPR", LMIV: "FIC" }[a] || a : a;
const where = r => lang === "en" ? `${lawName(r.act)} Art. ${r.article}${r.paragraph ? `(${r.paragraph})` : ""}` : `${r.act} Art. ${r.article}${r.paragraph ? ` Abs. ${r.paragraph}` : ""}`;
const pick = both => both[lang] || both.de;

// ---- date

let flipped = -1e3;
function roll(text) {
  const box = $("bigdate"), old = [...box.children].map(s => s.textContent);
  const dragging = performance.now() - flipped < 320; // restarting the effect on every step would keep the date invisible
  flipped = performance.now();
  box.ariaLabel = text;
  [...text].forEach((c, i) => {
    if (old[i] === c) return;
    const s = box.children[i] || box.appendChild(el("span"));
    s.textContent = c;
    if (!dragging) move(s, { y: ["45%", "0%"], opacity: [0, 1], filter: ["blur(6px)", "blur(0px)"] }, { duration: .32, ease: [.2, .8, .2, 1] });
  });
  while (box.children.length > text.length) box.lastChild.remove();
}

function setDay(d, search = true) {
  if (!d || isNaN(Date.parse(d))) return;
  on = iso(Math.min(TOTAL, Math.max(0, num(d))));
  $("day").value = on;
  $("slider").value = num(on);
  $("slider").setAttribute("aria-valuetext", date(on));
  $("flagtext").textContent = date(on);
  $("stick").style.left = pct(on);
  const room = $("lanes").clientWidth, wide = $("flag").offsetWidth;
  $("flag").style.transform = `translateX(${Math.min(room - wide, Math.max(0, room * num(on) / TOTAL - wide / 2))}px)`;
  document.querySelectorAll(".seg").forEach(s => s.classList.toggle("on", s.dataset.from <= on && on < s.dataset.to));
  roll(date(on));
  scene?.day(on);
  if (search && asked) { clearTimeout(timer); timer = setTimeout(run, 250); }
}

function setAct(name) {
  act = name;
  for (const b of $("names").children) b.setAttribute("aria-pressed", b.dataset.act === act);
  document.querySelectorAll(".lane").forEach(l => l.classList.toggle("picked", l.dataset.act === act));
  $("lanes").classList.toggle("one", !!act);
  scene?.act(act);
}

// ---- pills with a sliding marker

function slide(pill, quick) {
  const thumb = pill.querySelector(".thumb"), b = pill.querySelector("[aria-pressed=true]");
  if (!thumb || !b) return;
  const to = { x: b.offsetLeft, y: b.offsetTop - 4, width: b.offsetWidth, height: b.offsetHeight };
  Object.assign(thumb.style, { bottom: "auto", top: "4px" });
  animate(thumb, to, quick || still ? { duration: 0 } : SPRING);
}

function pillOf(label, options, current, choose, cls = "") {
  const pill = el("div", { className: `pill ${cls}`, role: "group", ariaLabel: label }, el("span", { className: "thumb" }));
  for (const o of options) {
    const b = el("button", { type: "button", textContent: o.text, title: o.title || "", className: o.cls || "", onclick: () => {
      for (const x of pill.querySelectorAll("button")) x.setAttribute("aria-pressed", x === b);
      slide(pill);
      choose(o.value);
    } });
    b.setAttribute("aria-pressed", o.value === current);
    pill.append(b);
  }
  requestAnimationFrame(() => slide(pill, true));
  return pill;
}

// ---- search

async function run() {
  running?.abort();
  const mine = running = new AbortController();
  chosen = null;
  if (!document.body.classList.contains("asked")) {
    document.body.classList.add("asked");
    $("cols").hidden = true;
  }
  $("status").textContent = T.searching;
  if (scrollY < innerHeight * .5) document.querySelector("main").scrollIntoView();
  try {
    const answer = await fetch("api/search", { method: "POST", signal: mine.signal, headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question: asked, on, act }) });
    if (!answer.ok) throw new Error(answer.status);
    const reader = answer.body.pipeThrough(new TextDecoderStream()).getReader();
    let rest = "", ended = false;
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      const lines = (rest + value).split("\n");
      rest = lines.pop();
      for (const line of lines) { const step = JSON.parse(line); ended = step.stage === "done"; if (mine === running) show(step); }
    }
    if (!ended) throw new Error("cut off");
  } catch (e) {
    if (e.name !== "AbortError" && mine === running) { last = { stage: "broken" }; $("status").textContent = T.broken; }
  }
}

function status(step) {
  last = step;
  $("status").textContent = { found: () => T.found(step.results.length, step.ms), rated: () => T.read(step.done, step.of), broken: () => T.broken,
    done: () => step.order.length ? T.done(date(step.on ??= on), act && lawName(act), (step.ms / 1000).toLocaleString(locale(), { maximumFractionDigits: 1 })) : "" }[step.stage]();
}

function show(step) {
  const list = $("hits");
  status(step);
  if (step.stage === "found") {
    const none = !step.results.length;
    $("cols").hidden = none; $("empty").hidden = !none;
    if (none) return nothing();
    list.replaceChildren(...step.results.map(hit));
    move([...list.children], { opacity: [0, 1], y: [36, 0] }, { delay: stagger(.045), ...SPRING });
    beam(list.children[0]);
    open(step.results[0], false);
  } else if (step.stage === "rated") {
    $("hit-" + step.id).classList.remove("waiting");
    beam(list.children[step.done]);
  } else if (step.order.length) {
    const old = new Map([...list.children].map(e => [e, e.offsetTop]));
    step.order.forEach((id, n) => { const e = $("hit-" + id); e.row.now = n + 1; label(e); list.append(e); });
    for (const [e, top] of old) if (top !== e.offsetTop) move(e, { y: [top - e.offsetTop, 0], opacity: 1 }, { type: "spring", stiffness: 170, damping: 23 });
    if (!chosen) open(list.firstChild.row, false);
  }
}

function beam(card) {
  if (!card || still) return;
  const b = card.querySelector(".beam");
  animate(b, { x: ["-110%", "260%"], opacity: [1, 1] }, { duration: .55, ease: "easeInOut" }).then(() => b.style.opacity = 0);
}

function label(e) {
  const r = e.row;
  e.querySelector(".place").textContent = r.now || r.place;
  e.querySelector(".where").textContent = where(r);
  e.querySelector(".title").textContent = pick(r.title);
  e.querySelector(".snip").textContent = pick(r.snippet);
  e.querySelector(".snip").lang = r.snippet[lang] ? lang : "de";
  e.querySelector(".moves").replaceChildren(...(!r.now ? [] : [r.now === r.place ? T.kept(r.now) : el("span", { className: r.now < r.place ? "up" : "", textContent: T.moved(r.place, r.now) })]), T.keyword(r.keyword_place));
}

function hit(row, n) {
  row.place = n + 1;
  const b = el("button", { type: "button", onclick: () => open(row, true) }, el("span", { className: "beam" }), el("span", { className: "place" }),
    el("span", {}, el("span", { className: "where" }), el("span", { className: "title" }), el("span", { className: "snip" }), el("span", { className: "moves" })));
  if (mouse && !still) {
    b.onpointermove = e => {
      const r = b.getBoundingClientRect(), x = (e.clientX - r.left) / r.width - .5, y = (e.clientY - r.top) / r.height - .5;
      animate(b, { rotateY: x * 9, rotateX: -y * 9, scale: 1.02 }, { duration: .2 });
    };
    b.onpointerleave = () => animate(b, { rotateY: 0, rotateX: 0, scale: 1 }, SPRING);
  }
  const li = el("li", { className: "hit waiting", id: "hit-" + row.id }, b);
  li.row = row;
  label(li);
  return li;
}

function nothing() {
  const first = act ? laws[act][0][0] : Object.values(laws).map(v => v[0][0]).sort()[0];
  $("empty").replaceChildren(el("p", { textContent: T.empty(date(on), act && lawName(act), date(first)) }), el("button", { type: "button", textContent: T.jump(date(first)), onclick: () => setDay(first) }));
}

// ---- wording

let opening = 0;
async function open(row, byHand) {
  if (byHand) chosen = row.id;
  for (const e of $("hits").children) e.setAttribute("aria-current", e.row.id === row.id);
  const ticket = ++opening;
  let versions;
  try {
    const answer = await fetch("api/history?" + new URLSearchParams({ act: row.act, article: row.article, paragraph: row.paragraph }));
    if (!answer.ok) throw new Error(answer.status);
    versions = await answer.json();
  } catch { if (ticket === opening) $("status").textContent = T.noText; return; }
  if (ticket !== opening) return;
  const fresh = shown?.row.id !== row.id;
  shown = { row, versions, n: versions.findIndex(v => v.id === row.id) };
  draw(true);
  if (fresh) move($("detail"), { opacity: [.2, 1], y: [22, 0], scale: [.985, 1] }, SPRING);
  if (byHand && matchMedia("(max-width: 56rem)").matches) $("detail").scrollIntoView();
}

const broken = t => t.replace(/ (?=(?:[a-z]{1,2}|[ivx]+)\) )|(?<=[:;,] (?:and |or )?)(?=\((?:[a-z]{1,2}|[ivx]+)\) )/g, m => m ? "\n" : "\n");
function wording(parts, compare, used) {
  const box = el("div", { className: "law", lang: used });
  for (const [kind, text] of parts) {
    if (kind === "=" || (!compare && kind === "+")) box.append(broken(text));
    else if (compare) box.append(el(kind === "+" ? "ins" : "del", { textContent: broken(text) }));
  }
  return box;
}

function draw(all) {
  const { row, versions, n } = shown, v = versions[n], used = v.parts[lang] ? lang : "de", parts = v.parts[used];
  const compare = n > 0 && parts.some(p => p[0] !== "="), lens = compare && view === "lens";
  const sheet = el("div", { className: "sheet" + (lens ? " lensing" : "") }, wording(parts, compare && view !== "clean", used));
  if (lens) magnify(sheet, parts, used);
  const tools = el("div", { className: "tools" });
  if (n > 0) tools.append(pillOf(T.view, [["lens", T.lens], ["marked", T.marked], ["clean", T.clean]].filter(o => mouse || o[0] !== "lens").map(([value, text]) => ({ value, text })), view, m => { view = m; draw(); }));
  else tools.append(versions.length > 1 ? T.first : T.only);
  tools.append(el("a", { href: `https://eur-lex.europa.eu/legal-content/${used.toUpperCase()}/TXT/?uri=CELEX:${encodeURIComponent(v.source)}`, target: "_blank", rel: "noopener", textContent: T.eurlex }));
  const body = el("div", {}, tools, ...(used === lang ? [] : [el("p", { className: "note", textContent: T.missing })]), ...(lens ? [el("p", { className: "note", textContent: T.hint })] : []), sheet);
  if (!all) { $("detail").lastChild.replaceWith(body); return; }
  const title = v.title[used];
  $("detail").hidden = false;
  $("detail").replaceChildren(el("h2", { textContent: where(row) }), el("p", { className: "sub", textContent: `${title ? title + ". " : ""}${T.period(date(v.valid_from), v.valid_to && date(v.valid_to))}` }),
    pillOf(T.versions, versions.map((x, i) => ({ value: i, text: T.since(date(x.valid_from, "2-digit")), cls: x.id === row.id ? "atday" : "", title: x.id === row.id ? T.atDay : "" })), n, i => {
      shown.n = i;
      const w = versions[i], t = w.title[w.parts[lang] ? lang : "de"];
      $("detail").querySelector(".sub").textContent = `${t ? t + ". " : ""}${T.period(date(w.valid_from), w.valid_to && date(w.valid_to))}`;
      draw();
      move($("detail").querySelector(".sheet"), { opacity: [0, 1], y: [14, 0] }, { duration: .3 });
    }, "versions"), body);
  $("detail").scrollTop = 0;
}

// Both layers hold the same words in the same places, so the old wording lines up under the glass.
function magnify(sheet, parts, used) {
  const old = wording(parts, true, used), glass = el("div", { className: "lens" }, old), ring = el("div", { className: "ring" });
  glass.setAttribute("aria-hidden", "true");
  sheet.append(glass, ring);
  const grow = to => { animate(parseFloat(glass.style.getPropertyValue("--r")) || 0, to, { ...(still ? { duration: 0 } : SPRING), onUpdate: r => glass.style.setProperty("--r", Math.max(r, 0) + "px") }); move(ring, { opacity: to ? 1 : 0, scale: to ? 1 : .3 }, SPRING); };
  sheet.onpointerenter = () => grow(100);
  sheet.onpointerleave = () => grow(0);
  sheet.onpointermove = e => {
    const box = sheet.getBoundingClientRect(), x = e.clientX - box.left, y = e.clientY - box.top;
    glass.style.setProperty("--x", x + "px"); glass.style.setProperty("--y", y + "px");
    ring.style.left = x + "px"; ring.style.top = y + "px";
  };
}

// ---- language and theme

function speak(next) {
  const before = lang;
  lang = root.lang = next; T = TEXT[lang];
  document.querySelectorAll("[data-t]").forEach(e => e.textContent = T[e.dataset.t]);
  document.querySelectorAll("[data-label]").forEach(e => e.setAttribute("aria-label", T[e.dataset.label]));
  $("question").placeholder = T.ask;
  $("day").ariaLabel = $("flag").title = T.pick;
  for (const b of $("langs").querySelectorAll("button")) b.setAttribute("aria-pressed", b.dataset.lang === lang);
  slide($("langs"), before === next);
  $("examples").replaceChildren(...EXAMPLES.map(x => el("li", {}, el("button", { type: "button", textContent: x[lang], onclick: () => { $("question").value = asked = x[lang]; setAct(x.act || null); setDay(x.on, false); run(); } }))));
  const example = EXAMPLES.find(x => x[before] === $("question").value);
  if (example) { $("question").value = example[lang]; if (asked) asked = example[lang]; }
  [...$("bars").children].forEach((tr, i) => tr.firstChild.textContent = T.bars[i]);
  for (const b of $("names").children) b.textContent = lawName(b.dataset.act);
  scene?.names(lawName);
  if (on) setDay(on, false);
  if (last) status(last);
  if (!$("empty").hidden) nothing();
  for (const e of $("hits").children) label(e);
  if (shown) draw(true);
}

function paint(name) {
  root.dataset.theme = name;
  $("theme").setAttribute("aria-checked", name === "dark");
  scene?.theme(name);
}

$("theme").onclick = () => {
  const next = root.dataset.theme === "dark" ? "light" : "dark";
  localStorage.theme = next;
  if (!document.startViewTransition || still) return paint(next);
  const r = $("theme").getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2, far = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
  document.startViewTransition(() => paint(next)).ready.then(() => root.animate({ clipPath: [`circle(0 at ${x}px ${y}px)`, `circle(${far}px at ${x}px ${y}px)`] }, { duration: 650, easing: "cubic-bezier(.6, 0, .2, 1)", pseudoElement: "::view-transition-new(root)" }));
};
$("langs").onclick = e => { const next = e.target.dataset.lang; if (next && next !== lang) { localStorage.lang = next; speak(next); } };

// ---- page

$("form").onsubmit = e => { e.preventDefault(); asked = $("question").value.trim(); if (asked) run(); };
$("slider").oninput = e => setDay(iso(+e.target.value));
$("day").onchange = e => setDay(e.target.value);
$("flag").onclick = () => $("day").showPicker();
$("slider").max = TOTAL; $("day").min = iso(0); $("day").max = iso(TOTAL);
addEventListener("resize", () => { setDay(on, false); document.querySelectorAll(".pill").forEach(p => slide(p, true)); });
addEventListener("scroll", () => {
  const dock = scrollY > innerHeight * .55;
  if (dock === document.body.classList.contains("docked")) return;
  document.body.classList.toggle("docked", dock);
  move("#form", { y: [dock ? -60 : 40, 0], opacity: [0, 1] }, SPRING);
}, { passive: true });

for (let y = 2008; y <= 2026; y += 2) { const s = el("span", { textContent: y }); s.style.left = pct(`${y}-01-01`); $("years").append(s); }
SCORES.forEach((value, i) => {
  const bar = el("i"), text = el("b", { textContent: value + " %" });
  bar.style.width = text.style.left = value + "%";
  const row = el("tr", { className: i === 3 ? "ours" : "" }, el("th", { scope: "row" }), el("td", {}, el("div", { className: "bar" }, bar, text)));
  $("bars").append(row);
  if (!still) { bar.style.transform = "scaleX(0)"; inView(row, () => { animate(bar, { scaleX: [0, 1] }, { type: "spring", stiffness: 60, damping: 14, delay: i * .1 }); animate(0, value, { duration: 1, delay: i * .1, onUpdate: v => text.textContent = Math.round(v) + " %" }); }); }
});
paint(root.dataset.theme);
speak(lang);

try {
  const answer = await fetch("api/laws");
  if (!answer.ok) throw new Error(answer.status);
  laws = await answer.json();
  for (const [name, versions] of Object.entries(laws)) {
    const b = el("button", { type: "button", textContent: lawName(name), onclick: () => { setAct(act === name ? null : name); if (asked) run(); } });
    b.dataset.act = name;
    $("names").append(b);
    const lane = el("div", { className: "lane" });
    lane.dataset.act = name;
    versions.forEach(([from], i) => { const to = versions[i + 1]?.[0] || "9999", s = el("div", { className: "seg" }); Object.assign(s.dataset, { from, to }); s.style.left = pct(from); s.style.right = to === "9999" ? 0 : `calc(100% - ${pct(to)})`; lane.append(s); });
    $("lanes").insertBefore(lane, $("stick"));
  }
  setAct(null);
  await document.fonts.ready;
  setDay(new Date().toISOString().slice(0, 10), false);
  slide($("langs"), true);
  if (!still) {
    animate("h1 > span:first-child", { opacity: [0, 1], y: [50, 0] }, { duration: .7, ease: [.2, .8, .2, 1] });
    animate("#form, #examples li", { opacity: [0, 1], y: [26, 0] }, { delay: stagger(.07, { startDelay: .25 }), ...SPRING });
    animate("#dock", { opacity: [0, 1], y: [90, 0] }, { delay: .5, type: "spring", stiffness: 120, damping: 18 });
  }
  try {
    const { createScene } = await import("./scene.js");
    scene = createScene({ canvas: $("scene"), tags: $("tags"), tip: $("tip"), laws, first: FIRST, last: LAST, still,
      describe: b => [el("b", { textContent: `${lawName(b.act)}, ${date(b.from)}` }), T.changed(b.changed)], onPick: b => setDay(b.from) });
    scene.theme(root.dataset.theme); scene.names(lawName); scene.act(act); scene.day(on);
  } catch (e) { console.warn("No 3D view:", e); }  // everything else works without it
} catch { $("status").textContent = T.noLaws; }
