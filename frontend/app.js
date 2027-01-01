const API = "http://localhost:8000/api/v1/datasets";
const COLORS = ["#1f6b4a", "#c08a2d", "#a63d40", "#3d6b8c", "#7a8f3c", "#8a5a7d", "#4f9d91", "#8c7b6b"];
const $ = (id) => document.getElementById(id);
const money = (n) => "₹" + n.toLocaleString("en-IN", { maximumFractionDigits: 0 });
let expenses = [];
let pickedDay = "";
let shown = []; // entries inside the current date and category filters
const charts = {};

// Turn raw rows into clean expenses; rows that cannot be read are skipped.
function parseRows(rows) {
  return rows.map((row) => {
    const r = Object.fromEntries(Object.entries(row).map(([k, v]) => [k.trim().toLowerCase().replace(/\s+/g, "_"), v]));
    let date = String(r.date ?? "").trim();
    const dmy = date.match(/^(\d{1,2})[/-](\d{1,2})[/-](\d{4})$/);
    if (dmy) date = `${dmy[3]}-${dmy[2].padStart(2, "0")}-${dmy[1].padStart(2, "0")}`;
    const amount = Number(String(r.amount ?? "").replace(/[₹,\s]|Rs\.?|INR/gi, ""));
    const raw = String(r.category ?? "").trim().toLowerCase();
    return { date: date.slice(0, 10), amount, category: raw.replace(/\b\w/g, (c) => c.toUpperCase()), description: String(r.description ?? "") };
  }).filter((e) => (!pickedDay || e.date === pickedDay) && /^\d{4}-\d{2}-\d{2}/.test(e.date) && e.amount > 0 && e.category);
}

function totalsBy(key) {
  const totals = {};
  for (const e of shown) totals[key(e)] = (totals[key(e)] || 0) + e.amount;
  return totals;
}

function draw(id, type, labels, datasets, extra = {}) {
  charts[id]?.destroy();
  Chart.defaults.color = getComputedStyle(document.documentElement).getPropertyValue("--ink").trim();
  Chart.defaults.borderColor = "rgba(128,150,135,.25)";
  charts[id] = new Chart($(id), {
    type,
    data: { labels, datasets },
    options: {
      maintainAspectRatio: false,
      plugins: { legend: { position: type === "doughnut" ? "right" : "bottom", display: type !== "line" }, tooltip: { callbacks: { label: (c) => `${c.dataset.label ?? c.label}: ${money(c.raw)}` } } },
      ...extra,
    },
  });
}

function calendar(byDay) {
  const box = $("calendar");
  box.replaceChildren();
  if (!byDay.length) return;
  const totals = Object.fromEntries(byDay);
  const max = Math.sqrt(Math.max(...byDay.map((d) => d[1])));
  const day = new Date(byDay[0][0] + "T00:00:00Z");
  const end = new Date(byDay.at(-1)[0] + "T00:00:00Z");
  for (let n = 0; day <= end && n < 1100; n++, day.setUTCDate(day.getUTCDate() + 1)) {
    const key = day.toISOString().slice(0, 10);
    const cell = document.createElement("button");
    cell.type = "button";
    cell.setAttribute("aria-pressed", key === pickedDay);
    cell.onclick = () => {
      pickedDay = pickedDay === key ? "" : key;
      render();
    };
    if (n === 0) cell.style.gridRowStart = ((day.getUTCDay() + 6) % 7) + 1; // weeks start on Monday
    cell.title = `${key}: ${money(totals[key] || 0)}`;
    if (totals[key]) cell.style.background = `color-mix(in srgb, var(--green) ${20 + (80 * Math.sqrt(totals[key])) / max}%, transparent)`;
    cell.setAttribute("aria-label", cell.title);
    box.append(cell);
  }
}

function render() {
  const from = $("from").value, to = $("to").value, cat = $("category").value;
  const inRange = expenses.filter((e) => (!from || e.date >= from) && (!to || e.date <= to));
  shown = inRange.filter((e) => !cat || e.category === cat);
  const names = [...new Set(expenses.map((e) => e.category))].sort();
  const color = (c) => COLORS[names.indexOf(c) % COLORS.length];
  const total = shown.reduce((s, e) => s + e.amount, 0);
  const byCat = Object.entries(totalsBy((e) => e.category)).sort((a, b) => b[1] - a[1]);
  const months = Object.keys(totalsBy((e) => e.date.slice(0, 7))).sort();
  const byDay = Object.entries(totalsBy((e) => e.date)).sort();
  $("total").textContent = money(total);
  $("avg").textContent = money(total / (months.length || 1));
  $("max").textContent = money(Math.max(0, ...shown.map((e) => e.amount)));
  $("top").textContent = byCat[0]?.[0] ?? "None";
  $("count").textContent = shown.length;

  // The donut ignores the category filter so another slice can still be picked.
  const slices = {};
  for (const e of inRange) slices[e.category] = (slices[e.category] || 0) + e.amount;
  const labels = Object.keys(slices).sort((a, b) => slices[b] - slices[a]);
  draw("pie", "doughnut", labels, [{ data: labels.map((c) => slices[c]), backgroundColor: labels.map((c) => (!cat || c === cat ? color(c) : color(c) + "40")), borderColor: "transparent" }], {
    cutout: "62%",
    onClick: (_, hit) => {
      if (!hit.length) return;
      const picked = labels[hit[0].index];
      $("category").value = picked === cat ? "" : picked;
      render();
    },
  });
  draw("bars", "bar", months, byCat.map(([c]) => ({ label: c, backgroundColor: color(c), data: months.map((m) => shown.filter((e) => e.category === c && e.date.startsWith(m)).reduce((s, e) => s + e.amount, 0)) })), { scales: { x: { stacked: true }, y: { stacked: true } } });
  draw("line", "line", byDay.map((d) => d[0]), [{ label: "Spent", data: byDay.map((d) => d[1]), borderColor: "#1f6b4a", tension: 0.25, pointRadius: 2 }]);
  if (!totalsBy((e) => e.date)[pickedDay]) pickedDay = "";
  $("picked").textContent = pickedDay ? `${pickedDay}: ${money(totalsBy((e) => e.date)[pickedDay])}. Entries are listed in the ledger below. Click the day again to show all.` : "";
  calendar(byDay);
  table();
}

// Refill the category list and clear filters when new data arrives.
function load(rows) {
  expenses = rows;
  pickedDay = "";
  const names = [...new Set(rows.map((e) => e.category))].sort();
  $("category").replaceChildren(new Option("All categories", ""), ...names.map((c) => new Option(c)));
  $("from").value = $("to").value = $("search").value = "";
  render();
}

function table() {
  const q = $("search").value.toLowerCase(), sort = $("sort").value;
  const list = shown
    .filter((e) => `${e.description} ${e.category}`.toLowerCase().includes(q))
    .sort((a, b) => (sort === "amount" ? b.amount - a.amount : b.date.localeCompare(a.date)));
  $("rows").replaceChildren(...list.map((e) => {
    const tr = document.createElement("tr");
    for (const value of [e.date, e.description, e.category, money(e.amount)]) tr.insertCell().textContent = value;
    tr.lastChild.className = "num";
    return tr;
  }));
}

function status(text, isError = false) {
  $("status").textContent = text;
  $("status").className = isError ? "error" : "";
}

async function request(url, options) {
  const res = await fetch(url, options);
  const body = await res.json();
  if (!res.ok) throw new Error(body.error?.message ?? "The request failed.");
  return body;
}

async function upload(file) {
  if (!file) return;
  status(`Uploading ${file.name}…`);
  try {
    const form = new FormData();
    form.append("file", file);
    const meta = await request(API, { method: "POST", body: form });
    const preview = await request(`${API}/${meta.dataset_id}/preview?limit=100`);
    const parsed = parseRows(preview.rows);
    if (!parsed.length) return status("Uploaded, but no rows had a readable date, amount and category. The dashboard is unchanged.", true);
        $("source").textContent = `From ${file.name}: first ${preview.rows.length} of ${preview.total_rows} rows`;
    load(parsed);
    status(`Uploaded ${file.name}. Skipped ${preview.rows.length - parsed.length} unreadable rows.`);
  } catch (err) {
    status(err instanceof TypeError ? "Cannot reach the server. Start the backend on port 8000 and try again." : err.message, true);
  }
}

$("file").onchange = (e) => upload(e.target.files[0]);
$("drop").ondragover = (e) => { e.preventDefault(); $("drop").classList.add("over"); };
$("drop").ondragleave = () => $("drop").classList.remove("over");
$("drop").ondrop = (e) => { e.preventDefault(); $("drop").classList.remove("over"); upload(e.dataTransfer.files[0]); };
$("search").oninput = $("sort").onchange = table;
$("category").onchange = $("from").onchange = $("to").onchange = render;
$("clear").onclick = () => load(expenses);
$("theme").onclick = () => { document.documentElement.classList.toggle("dark"); render(); };

fetch("sample.json").then((r) => r.json()).then((json) => {
  if (expenses.length) return;
  const rows = parseRows(Array.isArray(json) ? json : json.expenses ?? json.data ?? Object.values(json)[0]);
  $("source").textContent = "Showing demo data";
  load(rows);
});
