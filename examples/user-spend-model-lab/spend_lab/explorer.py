"""Generate the Explorer page (site/explorer.html).

A single static HTML file in the style of the published showcase pages
(your-username.github.io). It embeds the hierarchy, the computed model and
the coefficients as JSON and provides, in the browser:

- hierarchy browsing with collapsible domains and categories;
- text search and attribute filters (usable with 1,300+ leaves);
- a comparison table for up to three selected leaves;
- a coefficient panel: editing a coefficient recomputes the allocation
  in the browser with the same formulas as spend_lab/model.py;
- the verification result (recomputation match N/N) from
  output/verification.json, plus a live browser-side check that the
  amounts recompute identically at the default coefficients.
"""

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA = PROJECT_ROOT / "data"
OUTPUT = PROJECT_ROOT / "output"
SITE = PROJECT_ROOT / "site"

CSS = """
  body { font-family: -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; margin: 0; color: #1a1a1a; background: #fff; }
  main { max-width: 1120px; margin: 0 auto; padding: 40px 20px 64px; }
  h1 { font-size: 26px; margin: 0 0 8px; }
  p { line-height: 1.6; color: #333; }
  h2 { font-size: 15px; text-transform: uppercase; letter-spacing: 0.06em; color: #666; border-bottom: 1px solid #ddd; padding-bottom: 6px; margin: 36px 0 12px; }
  a { color: #0b5cad; text-decoration: none; }
  a:hover { text-decoration: underline; }
  .label { font-size: 14px; color: #555; margin: 0 0 4px; }
  .stats { display: flex; flex-wrap: wrap; gap: 10px; margin: 18px 0 4px; }
  .stat { border: 1px solid #ddd; padding: 10px 14px; min-width: 120px; }
  .stat .n { font-size: 22px; font-weight: 600; display: block; }
  .stat .t { font-size: 12px; color: #666; text-transform: uppercase; letter-spacing: 0.05em; }
  table { border-collapse: collapse; width: 100%; font-size: 13px; }
  th, td { text-align: left; padding: 6px 8px; border-bottom: 1px solid #eee; vertical-align: top; }
  th { border-bottom: 1px solid #ccc; color: #444; white-space: nowrap; }
  td.num, th.num { text-align: right; }
  .scroll { overflow-x: auto; max-height: 560px; overflow-y: auto; border: 1px solid #e3e3e3; }
  .scroll table th { position: sticky; top: 0; background: #fff; }
  .toolbar { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin: 10px 0; font-size: 13px; }
  .toolbar input, .toolbar select { font: inherit; font-size: 13px; padding: 6px 8px; border: 1px solid #bbb; }
  details { margin: 2px 0; }
  summary { cursor: pointer; font-size: 14px; padding: 3px 0; }
  .cat { margin-left: 18px; font-size: 13px; }
  .cat a { cursor: pointer; }
  .layout { display: flex; gap: 24px; align-items: flex-start; }
  .side { width: 260px; flex: none; }
  .body2 { flex: 1; min-width: 0; }
  .coef input { width: 64px; font: inherit; font-size: 13px; padding: 4px 6px; border: 1px solid #bbb; }
  .coef td { padding: 3px 8px; }
  button { font: inherit; font-size: 13px; background: #fff; border: 1px solid #bbb; padding: 6px 12px; cursor: pointer; }
  button.primary { background: #0b5cad; border-color: #0b5cad; color: #fff; }
  .note { font-size: 13px; color: #666; }
  .prov { color: #a33; }
  footer { margin-top: 44px; color: #777; font-size: 13px; border-top: 1px solid #eee; padding-top: 14px; }
  @media (max-width: 800px) { .layout { flex-direction: column; } .side { width: 100%; } }
"""


def build(data_dir=DATA, output_dir=OUTPUT, site_dir=SITE):
    with open(Path(data_dir) / "hierarchy.json", encoding="utf-8") as fh:
        hierarchy = json.load(fh)
    with open(Path(data_dir) / "coefficients.json", encoding="utf-8") as fh:
        coefficients = json.load(fh)
    with open(Path(data_dir) / "anchors.json", encoding="utf-8") as fh:
        anchors = json.load(fh)
    with open(Path(output_dir) / "model_v2.json", encoding="utf-8") as fh:
        model = json.load(fh)
    verification = None
    vpath = Path(output_dir) / "verification.json"
    if vpath.exists():
        with open(vpath, encoding="utf-8") as fh:
            verification = json.load(fh)

    groups = hierarchy["attribute_groups"]
    group_ids = [g["id"] for g in groups]
    label_index = {g["id"]: {label: i for i, label in enumerate(g["labels"])} for g in groups}
    leaves = []
    for leaf in hierarchy["leaves"]:
        values = model["leaves"][leaf["id"]]
        leaves.append({
            "id": leaf["id"], "name": leaf["name"], "item": leaf["item_name"],
            "cat": leaf["category"], "dom": leaf["domain"], "l1": leaf["level1"],
            "anchor": leaf["anchor_mid"], "ticket": leaf["ticket_yen"], "w": leaf["base_weight"],
            "attrs": [label_index[gid][leaf["attributes"][gid]["value"]] for gid in group_ids],
            "v": [values[f] for f in model["fields"]],
        })
    mid_values = {}
    for subs in anchors["two_or_more"]["mid_categories_yen"].values():
        mid_values.update(subs)
    payload = {
        "groups": [{"id": g["id"], "name": g["name"], "labels": g["labels"], "prov": bool(g["provisional_reason"])} for g in groups],
        "fields": model["fields"],
        "leaves": leaves,
        "midValues": mid_values,
        "coef": {
            sect: {label: entry["value"] for label, entry in coefficients["money_allocation"][sect].items()}
            for sect in ("channel_coef", "decision_coef", "necessity_coef", "frequency_coef")
        },
        "coefGroupOf": {"channel_coef": "channel", "decision_coef": "decision", "necessity_coef": "necessity", "frequency_coef": "frequency"},
        "verification": verification["display"] if verification else "未実行",
        "counts": hierarchy["counts"],
        "categories": {c["id"]: c["name"] for c in hierarchy["categories"]},
        "domains": {d["id"]: d["name"] for d in hierarchy["domains"]},
    }
    html = TEMPLATE.replace("/*CSS*/", CSS).replace("/*DATA*/", json.dumps(payload, ensure_ascii=False))
    site_dir = Path(site_dir)
    site_dir.mkdir(exist_ok=True)
    path = site_dir / "explorer.html"
    path.write_text(html, encoding="utf-8")
    return path


TEMPLATE = r"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>User Spend Model Explorer - the authors</title>
<style>/*CSS*/</style>
</head>
<body>
<main>
  <h1>User Spend Model Explorer</h1>
  <p class="label">ユーザーが月にどこで、どのように、時間とお金を使って購買しているか。品目×購買形態のリーフに、家計調査2024の公表値(アンカー)を係数で配分した推計モデル。</p>
  <p>実測入力はアンカー(家計調査の中分類50点・大費目10点、二人以上世帯/単身世帯)だけです。リーフの金額・時間はすべて、属性ラベルと係数から計算した推計で、実測ではありません。係数は下のパネルで書き換えて即再計算できます。<span class="prov">仮</span> の付いた属性群は、公表統計に直接の対応がなく傾向を仮置きしたものです。</p>
  <div class="stats" id="stats"></div>

  <h2>検証</h2>
  <p id="verify-line"></p>

  <div class="layout">
    <div class="side">
      <h2>階層</h2>
      <div id="tree"></div>
      <h2>係数(書き換えて再計算)</h2>
      <div id="coef-panel"></div>
      <p><button class="primary" id="recalc">再計算</button> <button id="reset-coef">初期値に戻す</button></p>
      <p class="note" id="recalc-note"></p>
    </div>
    <div class="body2">
      <h2>リーフ</h2>
      <div class="toolbar">
        <input id="q" type="search" placeholder="品目名で検索" size="24">
        <span id="filter-selects"></span>
        <button id="clear-filter">絞り込み解除</button>
      </div>
      <p class="note" id="count-line"></p>
      <div class="scroll"><table id="leaf-table"></table></div>
      <h2>比較(最大3件)</h2>
      <div id="compare"></div>
    </div>
  </div>
  <footer>Built and measured by the authors. Estimates from published anchors; not measured spending. <a href="https://github.com/<your-username>/user-spend-model-lab">Repository</a></footer>
</main>
<script>
const DATA = /*DATA*/;
const G = {}; DATA.groups.forEach((g, i) => G[g.id] = i);
const F = DATA.fields;
let coef = JSON.parse(JSON.stringify(DATA.coef));
const state = { cat: null, filters: {}, compare: [] };

function attr(leaf, gid) { return DATA.groups[G[gid]].labels[leaf.attrs[G[gid]]]; }
function weight(leaf) {
  let w = leaf.w;
  for (const sect of Object.keys(DATA.coef)) {
    w *= coef[sect][attr(leaf, DATA.coefGroupOf[sect])];
  }
  return w;
}
function allocate() {
  const byAnchor = {};
  DATA.leaves.forEach(l => { (byAnchor[l.anchor] = byAnchor[l.anchor] || []).push(l); });
  const amounts = {};
  for (const anchor of Object.keys(byAnchor)) {
    const members = byAnchor[anchor];
    const total = DATA.midValues[anchor];
    const ws = members.map(l => [l.id, weight(l)]);
    const wsum = ws.reduce((s, t) => s + t[1], 0);
    const base = {}, frac = {};
    ws.forEach(([id, w]) => { const exact = total * w / wsum; base[id] = Math.floor(exact); frac[id] = exact - base[id]; });
    let left = total - Object.values(base).reduce((s, v) => s + v, 0);
    const order = ws.map(([id]) => id).sort((a, b) => (frac[b] - frac[a]) || (a < b ? -1 : 1));
    for (let i = 0; i < left; i++) base[order[i % order.length]] += 1;
    Object.assign(amounts, base);
  }
  return amounts;
}
function yen(n) { return n.toLocaleString("ja-JP"); }
function renderStats() {
  const c = DATA.counts;
  document.getElementById("stats").innerHTML =
    [["リーフ", c.leaves], ["品目", c.items], ["属性群", c.attribute_groups], ["属性ラベル", c.attribute_labels], ["アンカー", 70], ["再計算一致", DATA.verification]]
    .map(([t, n]) => `<div class="stat"><span class="n">${n}</span><span class="t">${t}</span></div>`).join("");
  document.getElementById("verify-line").textContent =
    `保存値の再計算一致(係数とラベルから独立に再計算して照合): ${DATA.verification}。この画面の初期表示も読み込み時にブラウザ内で再計算し、金額が保存値と全件一致することを確認します。`;
}
function renderTree() {
  const byDom = {};
  DATA.leaves.forEach(l => { (byDom[l.dom] = byDom[l.dom] || new Set()).add(l.cat); });
  let html = "";
  for (const dom of Object.keys(DATA.domains)) {
    const cats = [...(byDom[dom] || [])].sort();
    html += `<details><summary>${DATA.domains[dom]} (${cats.reduce((s, c) => s + DATA.leaves.filter(l => l.cat === c).length, 0)})</summary>`;
    for (const cat of cats) {
      const n = DATA.leaves.filter(l => l.cat === cat).length;
      html += `<div class="cat"><a data-cat="${cat}">${DATA.categories[cat]}</a> (${n})</div>`;
    }
    html += "</details>";
  }
  document.getElementById("tree").innerHTML = html;
  document.querySelectorAll("[data-cat]").forEach(a => a.addEventListener("click", () => { state.cat = a.dataset.cat; renderTable(); }));
}
const FILTER_GROUPS = ["channel", "decision", "necessity", "frequency", "business_view", "tangibility"];
function renderFilters() {
  document.getElementById("filter-selects").innerHTML = FILTER_GROUPS.map(gid => {
    const g = DATA.groups[G[gid]];
    return `<select data-filter="${gid}"><option value="">${g.name}: すべて</option>` +
      g.labels.map(l => `<option>${l}</option>`).join("") + "</select>";
  }).join("");
  document.querySelectorAll("[data-filter]").forEach(sel => sel.addEventListener("change", () => {
    state.filters[sel.dataset.filter] = sel.value; renderTable();
  }));
}
function matches(leaf) {
  if (state.cat && leaf.cat !== state.cat) return false;
  const q = document.getElementById("q").value.trim();
  if (q && !leaf.name.includes(q) && !leaf.item.includes(q)) return false;
  for (const gid of Object.keys(state.filters)) {
    if (state.filters[gid] && attr(leaf, gid) !== state.filters[gid]) return false;
  }
  return true;
}
let currentAmounts = null;
function renderTable() {
  const rows = DATA.leaves.filter(matches);
  document.getElementById("count-line").textContent = `${rows.length} / ${DATA.leaves.length} リーフを表示(上限400件)`;
  const head = `<tr><th>比較</th><th>リーフ</th><th>中分類</th><th>経路</th><th>決定</th><th class="num">金額/月</th><th class="num">金額/月(単身)</th><th class="num">件数/月</th><th class="num">1件あたり</th><th class="num">購買時間/月</th><th class="num">消費時間/月</th><th class="num">全体比%</th></tr>`;
  const body = rows.slice(0, 400).map(l => {
    const v = l.v;
    const amount = currentAmounts ? currentAmounts[l.id] : v[0];
    const checked = state.compare.includes(l.id) ? "checked" : "";
    return `<tr><td><input type="checkbox" data-cmp="${l.id}" ${checked}></td><td>${l.name}</td><td>${l.anchor}</td><td>${attr(l, "channel")}</td><td>${attr(l, "decision")}</td>` +
      `<td class="num">${yen(amount)}</td><td class="num">${yen(v[1])}</td><td class="num">${v[2]}</td><td class="num">${yen(Math.round(v[3]))}</td><td class="num">${v[4]}</td><td class="num">${v[5]}</td><td class="num">${v[6]}</td></tr>`;
  }).join("");
  document.getElementById("leaf-table").innerHTML = head + body;
  document.querySelectorAll("[data-cmp]").forEach(cb => cb.addEventListener("change", () => {
    if (cb.checked) { if (state.compare.length >= 3) { cb.checked = false; return; } state.compare.push(cb.dataset.cmp); }
    else state.compare = state.compare.filter(id => id !== cb.dataset.cmp);
    renderCompare();
  }));
}
function renderCompare() {
  const el = document.getElementById("compare");
  if (!state.compare.length) { el.innerHTML = "<p class='note'>表のチェックでリーフを選ぶと比較表が出ます。</p>"; return; }
  const leaves = state.compare.map(id => DATA.leaves.find(l => l.id === id));
  let html = "<table><tr><th>項目</th>" + leaves.map(l => `<th>${l.name}</th>`).join("") + "</tr>";
  const rows = [["金額/月(二人以上)", l => yen(l.v[0]) + "円"], ["金額/月(単身)", l => yen(l.v[1]) + "円"], ["件数/月", l => l.v[2]], ["購買時間/月(分)", l => l.v[4]], ["消費時間/月(分)", l => l.v[5]], ["全体比(%)", l => l.v[6]]];
  DATA.groups.forEach(g => rows.push([g.name + (g.prov ? "（仮）" : ""), l => attr(l, g.id)]));
  for (const [label, fn] of rows) html += `<tr><td>${label}</td>` + leaves.map(l => `<td>${fn(l)}</td>`).join("") + "</tr>";
  el.innerHTML = html + "</table>";
}
function renderCoefPanel() {
  let html = "";
  for (const sect of Object.keys(DATA.coef)) {
    html += `<h3 style="font-size:13px;margin:12px 0 4px">${sect}</h3><table class="coef">`;
    for (const label of Object.keys(DATA.coef[sect])) {
      html += `<tr><td>${label}</td><td><input type="number" step="0.05" min="0" data-sect="${sect}" data-label="${label}" value="${coef[sect][label]}"></td></tr>`;
    }
    html += "</table>";
  }
  document.getElementById("coef-panel").innerHTML = html;
}
function checkAmounts() {
  const amounts = allocate();
  let ok = 0;
  DATA.leaves.forEach(l => { if (amounts[l.id] === l.v[0]) ok++; });
  document.getElementById("recalc-note").textContent = `ブラウザ内再計算(初期係数): 金額 ${ok}/${DATA.leaves.length} 一致`;
  return amounts;
}
document.getElementById("recalc").addEventListener("click", () => {
  document.querySelectorAll("#coef-panel input").forEach(inp => { coef[inp.dataset.sect][inp.dataset.label] = parseFloat(inp.value) || 0; });
  currentAmounts = allocate();
  document.getElementById("recalc-note").textContent = "係数変更後の配分を表示中です(保存値とは異なります)。単身・時間は保存値のままです。";
  renderTable();
});
document.getElementById("reset-coef").addEventListener("click", () => {
  coef = JSON.parse(JSON.stringify(DATA.coef)); currentAmounts = null; renderCoefPanel(); renderTable(); checkAmounts();
});
document.getElementById("q").addEventListener("input", renderTable);
document.getElementById("clear-filter").addEventListener("click", () => {
  state.cat = null; state.filters = {}; document.getElementById("q").value = "";
  document.querySelectorAll("[data-filter]").forEach(s => s.value = ""); renderTable();
});
renderStats(); renderTree(); renderFilters(); renderCoefPanel(); renderTable(); renderCompare(); checkAmounts();
</script>
</main>
</body>
</html>
"""


if __name__ == "__main__":
    print(build())
