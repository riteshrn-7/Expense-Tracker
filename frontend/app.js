const API = "http://localhost:8000/api/v1/datasets";
const COLORS = ["#1f6b4a", "#c08a2d", "#a63d40", "#3d6b8c", "#7a8f3c", "#8a5a7d", "#4f9d91", "#8c7b6b"];
const $ = (id) => document.getElementById(id);
const money = (n) => "₹" + n.toLocaleString("en-IN", { maximumFractionDigits: 0 });
let expenses = [];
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
  }).filter((e) => /^\d{4}-\d{2}-\d{2}/.test(e.date) && e.amount > 0 && e.category);
}

function totalsBy(key) {
  const totals = {};
  for (const e of expenses) totals[key(e)] = (totals[key(e)] || 0) + e.amount;
  return totals;
}

function draw(id, type, data, colors) {
  charts[id]?.destroy();
  const ink = getComputedStyle(document.documentElement).getPropertyValue("--ink").trim();
  Chart.defaults.color = ink;
  Chart.defaults.borderColor = "rgba(128,150,135,.25)";
  const round = type === "doughnut";
  charts[id] = new Chart($(id), {
    type,
    data: { labels: data.map((d) => d[0]), datasets: [{ data: data.map((d) => d[1]), backgroundColor: colors, borderColor: round ? "transparent" : "#1f6b4a", tension: 0.25, pointRadius: type === "line" ? 2 : 0 }] },
    options: {
      maintainAspectRatio: false,
      plugins: { legend: { display: round, position: "right" }, tooltip: { callbacks: { label: (c) => money(c.raw) } } },
      ...(round ? { cutout: "62%" } : { scales: { y: { beginAtZero: true } } }),
    },
  });
}

function render() {
  const total = expenses.reduce((s, e) => s + e.amount, 0);
  const byCat = Object.entries(totalsBy((e) => e.category)).sort((a, b) => b[1] - a[1]);
  const byMonth = Object.entries(totalsBy((e) => e.date.slice(0, 7))).sort();
  const byDay = Object.entries(totalsBy((e) => e.date)).sort();
  $("total").textContent = money(total);
  $("avg").textContent = money(total / (byMonth.length || 1));
  $("max").textContent = money(Math.max(0, ...expenses.map((e) => e.amount)));
  $("top").textContent = byCat[0]?.[0] ?? "None";
  $("count").textContent = expenses.length;
  draw("pie", "doughnut", byCat, COLORS);
  draw("bars", "bar", byMonth, "#1f6b4a");
  draw("line", "line", byDay, "#1f6b4a");
  $("category").replaceChildren(new Option("All categories", ""), ...byCat.map(([c]) => new Option(c)));
  table();
}

function table() {
  const q = $("search").value.toLowerCase(), cat = $("category").value, sort = $("sort").value;
  const list = expenses
    .filter((e) => (!cat || e.category === cat) && `${e.description} ${e.category}`.toLowerCase().includes(q))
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
    expenses = parsed;
    $("source").textContent = `From ${file.name}: first ${preview.rows.length} of ${preview.total_rows} rows`;
    render();
    status(`Uploaded ${file.name}. Skipped ${preview.rows.length - parsed.length} unreadable rows.`);
  } catch (err) {
    status(err instanceof TypeError ? "Cannot reach the server. Start the backend on port 8000 and try again." : err.message, true);
  }
}

$("file").onchange = (e) => upload(e.target.files[0]);
$("drop").ondragover = (e) => { e.preventDefault(); $("drop").classList.add("over"); };
$("drop").ondragleave = () => $("drop").classList.remove("over");
$("drop").ondrop = (e) => { e.preventDefault(); $("drop").classList.remove("over"); upload(e.dataTransfer.files[0]); };
$("search").oninput = $("category").onchange = $("sort").onchange = table;
$("theme").onclick = () => { document.documentElement.classList.toggle("dark"); render(); };

fetch("sample.json").then((r) => r.json()).then((json) => {
  if (expenses.length) return;
  expenses = parseRows(Array.isArray(json) ? json : json.expenses ?? json.data ?? Object.values(json)[0]);
  $("source").textContent = "Showing demo data";
  render();
});
