# -*- coding: utf-8 -*-
"""
Fase 3 (Visualización): consulta el Data Warehouse y genera el Dashboard
Ejecutivo como HTML autocontenido (sin dependencias externas, funciona offline).

Uso:  python scripts/generar_dashboard.py
Salida: dashboard/dashboard.html
"""
import json
from datetime import date
from pathlib import Path

import psycopg2

ROOT = Path(__file__).resolve().parents[1]
DSN = "host=localhost port=5433 dbname=unsa_dw user=etl password=etl2026"


def consultar():
    with psycopg2.connect(DSN) as con:
        cur = con.cursor()
        cur.execute("""
            SELECT t.anio, e.grupo, COALESCE(q.categoria, 'Sin esquema') AS categoria,
                   COUNT(*) AS proyectos,
                   SUM(f.num_investigadores) AS investigadores,
                   SUM(CASE WHEN f.es_colaborativo THEN 1 ELSE 0 END) AS colaborativos
            FROM dw.fact_proyecto f
            JOIN dw.dim_tiempo  t USING (id_tiempo)
            JOIN dw.dim_estado  e USING (id_estado)
            LEFT JOIN dw.dim_esquema q USING (id_esquema)
            GROUP BY 1, 2, 3 ORDER BY 1, 2, 3""")
        cubo = [[r[0], r[1], r[2], int(r[3]), int(r[4] or 0), int(r[5])] for r in cur.fetchall()]

        cur.execute("""
            SELECT REPLACE(d.facultad, 'Facultad de ', '') AS facultad,
                   d.area, SUM(x.total_proyectos) AS total
            FROM dw.fact_facultad_esquema x
            JOIN dw.dim_facultad d USING (id_facultad)
            GROUP BY 1, 2 ORDER BY 3 DESC""")
        fac = [[r[0], r[1], int(r[2])] for r in cur.fetchall()]
    return {"cubo": cubo, "fac": fac, "snapshot": "14/07/2026",
            "generado": date.today().strftime("%d/%m/%Y")}


CSS = """
*{box-sizing:border-box;margin:0}
.viz-root{
  color-scheme:light;
  --surface-1:#fcfcfb; --plane:#f9f9f7;
  --ink-1:#0b0b0b; --ink-2:#52514e; --ink-3:#898781;
  --grid:#e1e0d9; --axis:#c3c2b7; --ring:rgba(11,11,11,.10);
  --s1:#2a78d6; --s2:#1baf7a; --s3:#eda100;
  --wash:rgba(42,120,214,.10);
  font:14px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif;
  background:var(--plane); color:var(--ink-1); padding:24px; min-height:100vh;
}
@media (prefers-color-scheme: dark){
  :root:where(:not([data-theme="light"])) .viz-root{
    color-scheme:dark;
    --surface-1:#1a1a19; --plane:#0d0d0d;
    --ink-1:#ffffff; --ink-2:#c3c2b7; --ink-3:#898781;
    --grid:#2c2c2a; --axis:#383835; --ring:rgba(255,255,255,.10);
    --s1:#3987e5; --s2:#199e70; --s3:#c98500;
    --wash:rgba(57,135,229,.12);
  }
}
:root[data-theme="dark"] .viz-root{
  color-scheme:dark;
  --surface-1:#1a1a19; --plane:#0d0d0d;
  --ink-1:#ffffff; --ink-2:#c3c2b7; --ink-3:#898781;
  --grid:#2c2c2a; --axis:#383835; --ring:rgba(255,255,255,.10);
  --s1:#3987e5; --s2:#199e70; --s3:#c98500;
  --wash:rgba(57,135,229,.12);
}
.wrap{max-width:1100px;margin:0 auto}
header.hd{margin-bottom:18px}
.hd h1{font-size:22px;font-weight:650;letter-spacing:-.01em}
.hd p{color:var(--ink-2);margin-top:4px;font-size:13px}
.filtros{display:flex;gap:8px;align-items:center;margin:18px 0 14px;flex-wrap:wrap}
.filtros span{font-size:12px;color:var(--ink-3);margin-right:2px}
.filtros button{
  font:600 12.5px/1 system-ui,-apple-system,"Segoe UI",sans-serif;
  padding:7px 12px;border-radius:999px;border:1px solid var(--ring);
  background:var(--surface-1);color:var(--ink-2);cursor:pointer
}
.filtros button[aria-pressed="true"]{background:var(--s1);border-color:var(--s1);color:#fff}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:14px}
.tile{background:var(--surface-1);border:1px solid var(--ring);border-radius:10px;padding:14px 16px}
.tile .lb{font-size:12px;color:var(--ink-2)}
.tile .vl{font-size:30px;font-weight:600;margin-top:2px}
.tile .nt{font-size:11px;color:var(--ink-3);margin-top:2px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.card{background:var(--surface-1);border:1px solid var(--ring);border-radius:10px;padding:16px;min-width:0}
.card.full{grid-column:1/-1}
.card h2{font-size:14px;font-weight:650}
.card .sub{font-size:12px;color:var(--ink-3);margin:2px 0 12px}
@media (max-width:760px){.grid{grid-template-columns:1fr}}
.leyenda{display:flex;gap:14px;font-size:12px;color:var(--ink-2);margin:0 0 10px;flex-wrap:wrap}
.leyenda i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px;vertical-align:-1px}
.fila{display:grid;grid-template-columns:190px 1fr;gap:10px;align-items:center;padding:3px 0}
.fila .cat{font-size:12px;color:var(--ink-2);text-align:right;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.pista{position:relative;height:24px;display:flex;align-items:center;min-width:0}
.barra{height:18px;border-radius:0 4px 4px 0;position:relative;cursor:pointer;transition:filter .1s}
.barra:hover,.barra:focus-visible{filter:brightness(1.15);outline:none}
.valor{font-size:12px;color:var(--ink-1);font-variant-numeric:tabular-nums;margin-left:7px;white-space:nowrap}
.tt{position:fixed;z-index:10;pointer-events:none;background:var(--surface-1);
  border:1px solid var(--ring);border-radius:8px;padding:8px 11px;font-size:12px;
  box-shadow:0 4px 14px rgba(0,0,0,.13);display:none;max-width:260px}
.tt .t-v{font-weight:650;font-size:14px}
.tt .t-l{color:var(--ink-2)}
details.tbl{margin-top:10px}
details.tbl summary{font-size:12px;color:var(--ink-3);cursor:pointer}
details.tbl table{border-collapse:collapse;margin-top:8px;font-size:12px;width:100%}
details.tbl th{text-align:left;color:var(--ink-2);font-weight:600;border-bottom:1px solid var(--grid);padding:4px 8px 4px 0}
details.tbl td{border-bottom:1px solid var(--grid);padding:4px 8px 4px 0;font-variant-numeric:tabular-nums}
svg text{font:11px system-ui,-apple-system,"Segoe UI",sans-serif;fill:var(--ink-3)}
svg .endlbl{font-weight:650;font-size:12px;fill:var(--ink-1)}
footer.ft{margin-top:20px;font-size:11.5px;color:var(--ink-3)}
.scroll-x{overflow-x:auto}
"""

BODY = """
<div class="viz-root">
<div class="wrap">
<header class="hd">
  <h1>Dashboard Ejecutivo — Proyectos de Investigación UNSA</h1>
  <p>Vicerrectorado de Investigación · Fuente: portal público de información de investigación
  (snapshot __SNAPSHOT__) · Data Warehouse PostgreSQL cargado vía ETL Pentaho</p>
</header>

<div class="filtros" id="filtros" role="group" aria-label="Período">
  <span>Período</span>
  <button data-r="all" aria-pressed="true">Todo el histórico</button>
  <button data-r="2016" aria-pressed="false">2016–2026</button>
  <button data-r="2022" aria-pressed="false">Últimos 5 años</button>
</div>

<div class="kpis" id="kpis"></div>

<div class="grid">
  <div class="card full">
    <h2>Evolución anual de proyectos</h2>
    <p class="sub" id="sub-linea"></p>
    <div class="scroll-x"><svg id="ch-linea" width="100%" height="240" viewBox="0 0 1040 240" preserveAspectRatio="none" role="img" aria-label="Proyectos por año"></svg></div>
    <details class="tbl"><summary>Ver datos en tabla</summary><div id="tb-linea"></div></details>
  </div>

  <div class="card">
    <h2>Proyectos por estado</h2>
    <p class="sub">Estados normalizados y agrupados en el DW</p>
    <div id="ch-estado"></div>
    <details class="tbl"><summary>Ver datos en tabla</summary><div id="tb-estado"></div></details>
  </div>

  <div class="card">
    <h2>Por categoría de esquema financiero</h2>
    <p class="sub">19 esquemas del VRI agrupados en 6 categorías</p>
    <div id="ch-cat"></div>
    <details class="tbl"><summary>Ver datos en tabla</summary><div id="tb-cat"></div></details>
  </div>

  <div class="card full">
    <h2>Proyectos por facultad</h2>
    <p class="sub">Período completo — el portal publica este indicador solo como total acumulado (2,232 proyectos con facultad asignada)</p>
    <div class="leyenda" id="lg-fac"></div>
    <div id="ch-fac"></div>
    <details class="tbl"><summary>Ver datos en tabla</summary><div id="tb-fac"></div></details>
  </div>
</div>

<footer class="ft">
  ETL: Pentaho Data Integration (3 fuentes: CSV, Excel, PostgreSQL) → PostgreSQL DW (esquema estrella) ·
  Dashboard generado el __GENERADO__ · Los proyectos de 2026 corresponden a un año en curso.
</footer>
</div>
<div class="tt" id="tt" role="status"></div>
</div>
"""

JS = """
const DATA = __DATA__;
const GRUPOS = ["Activo","Finalizado","En trámite","No ejecutado","Sin información"];
const $ = id => document.getElementById(id);
const tt = $("tt");
const fmt = n => n.toLocaleString("es-PE");

let rango = "all";
const enRango = a => rango === "all" ? true : (rango === "2016" ? a >= 2016 : a >= 2022);

function moverTT(ev){
  const m = 14, w = tt.offsetWidth, h = tt.offsetHeight;
  let x = ev.clientX + m, y = ev.clientY + m;
  if (x + w > innerWidth - 8) x = ev.clientX - w - m;
  if (y + h > innerHeight - 8) y = ev.clientY - h - m;
  tt.style.left = x + "px"; tt.style.top = y + "px";
}
function verTT(lineas, ev){
  tt.textContent = "";
  lineas.forEach(([txt, cls]) => {
    const d = document.createElement("div");
    d.className = cls; d.textContent = txt; tt.appendChild(d);
  });
  tt.style.display = "block"; moverTT(ev);
}
function ocultarTT(){ tt.style.display = "none"; }

function tabla(cont, cab, filas){
  const el = $(cont); el.textContent = "";
  const t = document.createElement("table");
  const tr = document.createElement("tr");
  cab.forEach(c => { const th = document.createElement("th"); th.textContent = c; tr.appendChild(th); });
  t.appendChild(tr);
  filas.forEach(f => {
    const r = document.createElement("tr");
    f.forEach(v => { const td = document.createElement("td");
      td.textContent = typeof v === "number" ? fmt(v) : v; r.appendChild(td); });
    t.appendChild(r);
  });
  el.appendChild(t);
}

function kpis(){
  const c = DATA.cubo.filter(r => enRango(r[0]));
  const total = c.reduce((s,r) => s + r[3], 0);
  const act   = c.filter(r => r[1] === "Activo").reduce((s,r) => s + r[3], 0);
  const fin   = c.filter(r => r[1] === "Finalizado").reduce((s,r) => s + r[3], 0);
  const colab = c.reduce((s,r) => s + r[5], 0);
  const inv   = c.reduce((s,r) => s + r[4], 0);
  const defs = [
    ["Proyectos registrados", fmt(total), rango === "all" ? "todo el histórico" : "período filtrado"],
    ["Proyectos activos", fmt(act), "en ejecución o en cierre"],
    ["Tasa de finalización", total ? Math.round(100*fin/total) + "%" : "—", "proyectos cerrados"],
    ["Proyectos colaborativos", total ? Math.round(100*colab/total) + "%" : "—", "con 2+ investigadores"],
    ["Investigadores por proyecto", total ? (inv/total).toFixed(1) : "—", "promedio del período"],
  ];
  const k = $("kpis"); k.textContent = "";
  defs.forEach(([lb, vl, nt]) => {
    const d = document.createElement("div"); d.className = "tile";
    const a = document.createElement("div"); a.className = "lb"; a.textContent = lb;
    const b = document.createElement("div"); b.className = "vl"; b.textContent = vl;
    const c2 = document.createElement("div"); c2.className = "nt"; c2.textContent = nt;
    d.append(a, b, c2); k.appendChild(d);
  });
}

function linea(){
  const por = {};
  DATA.cubo.filter(r => enRango(r[0])).forEach(r => por[r[0]] = (por[r[0]] || 0) + r[3]);
  const anios = Object.keys(por).map(Number).sort((a,b) => a-b);
  const svg = $("ch-linea"); svg.textContent = "";
  if (!anios.length) return;
  const W = 1040, H = 240, mL = 46, mR = 56, mT = 14, mB = 30;
  const xs = a => anios.length === 1 ? (mL+W-mR)/2 :
      mL + (a - anios[0]) / (anios[anios.length-1] - anios[0]) * (W - mL - mR);
  const maxV = Math.max(...anios.map(a => por[a]));
  const paso = maxV > 300 ? 100 : (maxV > 120 ? 50 : 20);
  const techo = Math.ceil(maxV / paso) * paso;
  const ys = v => mT + (1 - v / techo) * (H - mT - mB);
  const NS = "http://www.w3.org/2000/svg";
  const mk = (n, at) => { const e = document.createElementNS(NS, n);
    for (const k in at) e.setAttribute(k, at[k]); svg.appendChild(e); return e; };
  for (let v = 0; v <= techo; v += paso){
    mk("line", {x1:mL, x2:W-mR, y1:ys(v), y2:ys(v), stroke:"var(--grid)", "stroke-width":1});
    mk("text", {x:mL-8, y:ys(v)+4, "text-anchor":"end"}).textContent = fmt(v);
  }
  mk("line", {x1:mL, x2:W-mR, y1:ys(0), y2:ys(0), stroke:"var(--axis)", "stroke-width":1});
  const cadaX = Math.max(1, Math.ceil(anios.length / 14));
  anios.forEach((a,i) => { if (i % cadaX === 0 || i === anios.length-1)
    mk("text", {x:xs(a), y:H-8, "text-anchor":"middle"}).textContent = a; });
  const pts = anios.map(a => xs(a) + "," + ys(por[a])).join(" ");
  mk("polygon", {points: xs(anios[0]) + "," + ys(0) + " " + pts + " " + xs(anios[anios.length-1]) + "," + ys(0),
                 fill:"var(--wash)"});
  mk("polyline", {points: pts, fill:"none", stroke:"var(--s1)", "stroke-width":2,
                  "stroke-linejoin":"round", "stroke-linecap":"round"});
  const ult = anios[anios.length-1];
  mk("circle", {cx:xs(ult), cy:ys(por[ult]), r:6, fill:"var(--surface-1)"});
  mk("circle", {cx:xs(ult), cy:ys(por[ult]), r:4, fill:"var(--s1)"});
  mk("text", {x:xs(ult)+10, y:ys(por[ult])+4, class:"endlbl"}).textContent = fmt(por[ult]);
  const guia = mk("line", {y1:mT, y2:H-mB, stroke:"var(--axis)", "stroke-width":1, visibility:"hidden"});
  const captura = mk("rect", {x:mL, y:mT, width:W-mL-mR, height:H-mT-mB, fill:"transparent"});
  captura.addEventListener("pointermove", ev => {
    const caja = svg.getBoundingClientRect();
    const px = (ev.clientX - caja.left) / caja.width * W;
    let mejor = anios[0];
    anios.forEach(a => { if (Math.abs(xs(a)-px) < Math.abs(xs(mejor)-px)) mejor = a; });
    guia.setAttribute("x1", xs(mejor)); guia.setAttribute("x2", xs(mejor));
    guia.setAttribute("visibility", "visible");
    verTT([[fmt(por[mejor]) + " proyectos", "t-v"], ["Año " + mejor, "t-l"]], ev);
  });
  captura.addEventListener("pointerleave", () => { guia.setAttribute("visibility","hidden"); ocultarTT(); });
  $("sub-linea").textContent = anios[0] + " – " + ult +
    (ult === 2026 ? " (2026 en curso)" : "");
  tabla("tb-linea", ["Año", "Proyectos"], anios.map(a => [String(a), por[a]]));
}

function barrasH(contId, tbId, items, colorDe, ttExtra){
  // items: [etiqueta, valor, clave-color]
  const el = $(contId); el.textContent = "";
  const max = Math.max(...items.map(i => i[1]), 1);
  items.forEach(it => {
    const fila = document.createElement("div"); fila.className = "fila";
    const cat = document.createElement("div"); cat.className = "cat";
    cat.textContent = it[0]; cat.title = it[0];
    const pista = document.createElement("div"); pista.className = "pista";
    const b = document.createElement("div"); b.className = "barra";
    b.style.width = Math.max(100 * it[1] / max, 0.5) + "%";
    b.style.background = colorDe(it);
    b.tabIndex = 0;
    const v = document.createElement("span"); v.className = "valor"; v.textContent = fmt(it[1]);
    const mostrar = ev => verTT([[fmt(it[1]) + " proyectos", "t-v"],
                                 [it[0] + (ttExtra ? " · " + ttExtra(it) : ""), "t-l"]], ev);
    b.addEventListener("pointermove", mostrar);
    b.addEventListener("pointerleave", ocultarTT);
    b.addEventListener("focus", ev => {
      const r = b.getBoundingClientRect();
      mostrar({clientX: r.right, clientY: r.top});
    });
    b.addEventListener("blur", ocultarTT);
    pista.append(b, v); fila.append(cat, pista); el.appendChild(fila);
  });
}

function estado(){
  const por = {};
  DATA.cubo.filter(r => enRango(r[0])).forEach(r => por[r[1]] = (por[r[1]] || 0) + r[3]);
  const items = GRUPOS.filter(g => por[g]).map(g => [g, por[g]]);
  barrasH("ch-estado", null, items, () => "var(--s1)");
  tabla("tb-estado", ["Estado", "Proyectos"], items);
}

let ordenCat = null;
function categoria(){
  const por = {};
  DATA.cubo.filter(r => enRango(r[0])).forEach(r => por[r[2]] = (por[r[2]] || 0) + r[3]);
  if (!ordenCat) ordenCat = Object.keys(por).sort((a,b) => por[b]-por[a]);
  const items = ordenCat.filter(c => por[c]).map(c => [c, por[c]]);
  barrasH("ch-cat", null, items, () => "var(--s1)");
  tabla("tb-cat", ["Categoría", "Proyectos"], items);
}

function facultades(){
  const AREAS = {"Biomédicas":"var(--s2)", "Ingenierías":"var(--s1)", "Sociales":"var(--s3)"};
  const lg = $("lg-fac"); lg.textContent = "";
  Object.entries(AREAS).forEach(([a, c]) => {
    const s = document.createElement("span");
    const i = document.createElement("i"); i.style.background = c;
    s.appendChild(i); s.appendChild(document.createTextNode("Área " + a)); lg.appendChild(s);
  });
  const items = DATA.fac.map(f => [f[0], f[2], f[1]]);
  barrasH("ch-fac", null, items, it => AREAS[it[2]] || "var(--s1)", it => "Área " + it[2]);
  tabla("tb-fac", ["Facultad", "Área", "Proyectos"], DATA.fac.map(f => [f[0], f[1], f[2]]));
}

function pintar(){ kpis(); linea(); estado(); categoria(); }
document.querySelectorAll("#filtros button").forEach(b => {
  b.addEventListener("click", () => {
    document.querySelectorAll("#filtros button").forEach(x => x.setAttribute("aria-pressed", "false"));
    b.setAttribute("aria-pressed", "true");
    rango = b.dataset.r; pintar();
  });
});
addEventListener("resize", linea);
pintar(); facultades();
"""


def main() -> None:
    data = consultar()
    body = (BODY.replace("__SNAPSHOT__", data["snapshot"])
                .replace("__GENERADO__", data["generado"]))
    js = JS.replace("__DATA__", json.dumps({"cubo": data["cubo"], "fac": data["fac"]},
                                           ensure_ascii=False))
    titulo = "Proyectos de Investigación UNSA — Dashboard"

    out = ROOT / "dashboard"
    out.mkdir(exist_ok=True)
    completo = ("<!doctype html><html lang='es'><head><meta charset='utf-8'>"
                "<meta name='viewport' content='width=device-width,initial-scale=1'>"
                f"<title>{titulo}</title><style>{CSS}</style></head><body>"
                f"{body}<script>{js}</script></body></html>")
    (out / "dashboard.html").write_text(completo, encoding="utf-8")

    artefacto = (f"<title>{titulo}</title><style>{CSS}</style>{body}<script>{js}</script>")
    (out / "dashboard_artifact.html").write_text(artefacto, encoding="utf-8")
    print("OK: dashboard/dashboard.html y dashboard/dashboard_artifact.html")


if __name__ == "__main__":
    main()
