#!/usr/bin/env python3
"""Rebuild data/, img/ and index.html from the two official sources.

Reads, over HTTPS:
  - Swiss Federal Statistical Office, IMPI index values (Excel table, asset 36929507)
  - Dubai Data and Statistics Establishment, Residential Property Price Index, as kept in taza-ae/dubai-official-indices
Writes data/ch-dubai-quarterly-index.csv and .json, img/chart-light.svg, img/chart-dark.svg and index.html.
Every native value is the publisher's own. The only calculation is the rebasing: 100 x value / value in the first
common quarter. Standard library only.

    python3 scripts/build.py            # download and rebuild
    python3 scripts/build.py --check    # download and fail if the committed files differ
"""
import csv, io, json, os, re, sys, urllib.request, zipfile
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = "ch-dubai-price-index"
CH_XLSX = "https://dam-api.bfs.admin.ch/hub/api/dam/assets/36929507/master"
CH_PAGE = "https://www.bfs.admin.ch/asset/en/36929507"
CH_CAT = "https://opendata.swiss/en/dataset/schweizerischer-wohnimmobilienpreisindex-impi"
CH_METHOD = "https://dam-api.bfs.admin.ch/hub/api/dam/assets/14716400/master"
DXB_CSV = "https://raw.githubusercontent.com/taza-ae/dubai-official-indices/main/data/indices_long.csv"
DXB_REPO = "https://github.com/taza-ae/dubai-official-indices"
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-build)"}
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
# column of the BFS sheet T2, our column name, label
CH = [("B", "ch_impi_total", "Switzerland, all homes"), ("N", "ch_impi_condos", "Switzerland, condominiums"),
      ("H", "ch_impi_houses", "Switzerland, single-family houses"), ("C", "ch_impi_total_large_agglomeration", "Switzerland, all homes, urban municipalities of large agglomerations")]
DX = [("ddse_rppi_all_q", "dubai_rppi_all", "Dubai, all homes"), ("ddse_rppi_flats_q", "dubai_rppi_flats", "Dubai, flats"), ("ddse_rppi_villas_q", "dubai_rppi_villas", "Dubai, villas")]


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
        return r.read()


def swiss():
    z = zipfile.ZipFile(io.BytesIO(get(CH_XLSX)))
    shared = ["".join(t.text or "" for t in si.iter(NS + "t")) for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(NS + "si")]
    out, head, title = {}, {}, ""
    for row in ET.fromstring(z.read("xl/worksheets/sheet1.xml")).iter(NS + "row"):
        cells = {}
        for c in row.findall(NS + "c"):
            v = c.find(NS + "v")
            if v is not None:
                cells[re.match(r"[A-Z]+", c.get("r")).group()] = shared[int(v.text)] if c.get("t") == "s" else v.text
        a = (cells.get("A") or "").strip()
        if a.startswith("Indexwerte"): title = a
        if a.startswith("Totalindex"): head = cells
        m = re.fullmatch(r"Q([1-4]) (\d{4})", a)
        if m: out[f"{m.group(2)}-Q{m.group(1)}"] = {name: float(cells[col]) for col, name, _ in CH}
    assert "Q4 2019 = 100" in head.get("A", "") and head["B"].strip() == "Total" and head["N"].strip() == "EGW" and head["H"].strip() == "EFH" and head["C"].strip() == "GemeindeTyp 1", head
    return out, title


def dubai():
    out = {}
    ids = {i: n for i, n, _ in DX}
    for r in csv.DictReader(io.StringIO(get(DXB_CSV).decode("utf-8-sig"))):
        if r["series_id"] in ids:
            assert r["base_period"] == "2024", r
            out.setdefault(r["period"], {})[ids[r["series_id"]]] = float(r["value"])
    return out


def pretty(q): return f"Q{q[-1]} {q[:4]}"


def build():
    ch, ch_title = swiss(); dx = dubai()
    quarters = sorted(q for q in ch if q in dx and len(dx[q]) == 3)
    base = quarters[0]; cols = [n for _, n, _ in CH] + [n for _, n, _ in DX]
    rows = []
    for q in quarters:
        native = {**ch[q], **dx[q]}; b = {**ch[base], **dx[base]}
        rows.append({"period": q, **{n: native[n] for n in cols}, **{n + "_rebased": round(native[n] / b[n] * 100, 2) for n in cols}})
    last = rows[-1]
    change = {n: round(last[n + "_rebased"] - 100, 2) for n in cols}
    peak = {n: max(rows, key=lambda r: r[n + "_rebased"]) for n in cols}
    low = {n: min(rows, key=lambda r: r[n + "_rebased"]) for n in cols}
    files = {}
    out = io.StringIO(); w = csv.writer(out, lineterminator="\n")
    w.writerow(["period"] + [n + "_native" for n in cols] + [n + "_rebased" for n in cols])
    for r in rows: w.writerow([r["period"]] + [r[n] for n in cols] + [r[n + "_rebased"] for n in cols])
    files["data/ch-dubai-quarterly-index.csv"] = out.getvalue()
    labels = {n: l for _, n, l in CH + DX}
    meta = {
        "title": "Home prices in Switzerland and Dubai: two official indices on one base", "credit": f"Source: Taza (https://taza.ae), {REPO}",
        "note": "Nominal prices in local currency (CHF and AED). No exchange-rate or inflation adjustment. The two indices are made by different methods.",
        "rebased_to": f"{base} = 100", "quarters": len(rows), "first_quarter": base, "last_quarter": last["period"],
        "series": {n: {"label": labels[n], "native_base": "Q4 2019 = 100" if n.startswith("ch_") else "2024 = 100",
                       "publisher": "Swiss Federal Statistical Office (FSO)" if n.startswith("ch_") else "Dubai Data and Statistics Establishment",
                       "change_first_to_last_quarter_pct": change[n],
                       "highest": {"period": peak[n]["period"], "rebased": peak[n][n + "_rebased"]}, "lowest": {"period": low[n]["period"], "rebased": low[n][n + "_rebased"]}} for n in cols},
        "sources": {"switzerland_table": CH_PAGE, "switzerland_file": CH_XLSX, "switzerland_table_title": ch_title, "switzerland_catalogue": CH_CAT, "dubai_repository": DXB_REPO, "dubai_file": DXB_CSV},
        "rows": rows,
    }
    files["data/ch-dubai-quarterly-index.json"] = json.dumps(meta, ensure_ascii=False, indent=1) + "\n"
    files["img/chart-light.svg"] = chart(rows, 900, 440, dark=False, standalone=True)
    files["img/chart-dark.svg"] = chart(rows, 900, 440, dark=True, standalone=True)
    files["index.html"] = page(meta, rows, change, peak, low)
    return files


LINES = [("dubai_rppi_villas", "b", "6 4", 2, "Dubai villas"), ("dubai_rppi_all", "b", "", 3.2, "Dubai, all homes"), ("dubai_rppi_flats", "b", "2 3", 2, "Dubai flats"),
         ("ch_impi_condos", "a", "2 3", 2, "Swiss condominiums"), ("ch_impi_total", "a", "", 3.2, "Switzerland, all homes"), ("ch_impi_houses", "a", "6 4", 2, "Swiss houses")]


DASH23 = ' stroke-dasharray="2 3"'


def chart(rows, W, H, dark=False, standalone=False, narrow=False):
    """One SVG. Standalone files carry their own colours; the page version uses the page's CSS variables."""
    col = ({"a": "#5aa0f0", "b": "#ff8a50", "ink2": "#a9b8c3", "line": "#2a3a46", "ink": "#e8f0f5"} if dark else {"a": "#257de0", "b": "#f47230", "ink2": "#4a5b68", "line": "#dde4ea", "ink": "#0f2a3d"}) if standalone \
        else {k: f"var(--{k})" for k in ("a", "b", "ink2", "line", "ink")}
    fs = 13 if not narrow else 12
    L, R, T, B = 44, (196 if not narrow else 12), 16, 30
    hi = max(r[n + "_rebased"] for r in rows for n, *_ in LINES); lo = min(r[n + "_rebased"] for r in rows for n, *_ in LINES)
    y0, y1 = int(lo // 20 * 20), int(-(-hi // 20) * 20)
    X = lambda i: L + i * (W - L - R) / (len(rows) - 1)
    Y = lambda v: T + (y1 - v) * (H - T - B) / (y1 - y0)
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t{W}" font-family="system-ui,-apple-system,Segoe UI,Roboto,sans-serif" font-size="{fs}">',
         f'<title id="t{W}">Home price indices of Switzerland and Dubai, {pretty(rows[0]["period"])} = 100, to {pretty(rows[-1]["period"])}. ' +
         "; ".join(f'{lab} {rows[-1][n + "_rebased"]:.1f}' for n, _, _, _, lab in LINES) + '.</title>']
    for v in range(y0, y1 + 1, 20):
        s.append(f'<line x1="{L}" x2="{W - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{col["ink2"] if v == 100 else col["line"]}"{DASH23 if v == 100 else ""}/>')
        s.append(f'<text x="{L - 6}" y="{Y(v) + 4:.1f}" text-anchor="end" fill="{col["ink2"]}">{v}</text>')
    for i, r in enumerate(rows):
        if r["period"].endswith("Q1") and (not narrow or int(r["period"][:4]) % 2 == 0):
            s.append(f'<text x="{X(i):.1f}" y="{H - 8}" text-anchor="middle" fill="{col["ink2"]}">{r["period"][:4]}</text>')
            s.append(f'<line x1="{X(i):.1f}" x2="{X(i):.1f}" y1="{H - B}" y2="{H - B + 4}" stroke="{col["ink2"]}"/>')
    ends = []
    for n, c, dash, wd, lab in LINES:
        pts = " ".join("%.1f,%.1f" % (X(i), Y(r[n + "_rebased"])) for i, r in enumerate(rows))
        da = ' stroke-dasharray="%s"' % dash if dash else ""
        s.append(f'<polyline fill="none" stroke="{col[c]}" stroke-width="{wd}" stroke-linejoin="round"{da} points="{pts}"/>')
        ends.append([Y(rows[-1][n + "_rebased"]), lab, rows[-1][n + "_rebased"], c])
    if not narrow:
        ends.sort(); gap = fs + 4
        for k in range(1, len(ends)):
            if ends[k][0] - ends[k - 1][0] < gap: ends[k][0] = ends[k - 1][0] + gap
        for y, lab, v, c in ends:
            s.append(f'<text x="{W - R + 8}" y="{y + 4:.1f}" fill="{col[c]}" font-weight="600">{lab} {v:.1f}</text>')
    s.append("</svg>")
    return "\n".join(s) + ("\n" if standalone else "")


CSS = """:root{--ink:#0f2a3d;--ink2:#4a5b68;--line:#dde4ea;--bg:#f7fafb;--card:#fff;--a:#257de0;--b:#f47230;--c:#00b894}
@media (prefers-color-scheme:dark){:root{--ink:#e8f0f5;--ink2:#a9b8c3;--line:#2a3a46;--bg:#0c1820;--card:#12222d;--a:#5aa0f0;--b:#ff8a50;--c:#3cc3a0}}
*{box-sizing:border-box}
body{margin:0;font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--ink);background:var(--bg)}
.tzbar{background:linear-gradient(180deg,rgb(16,42,82),rgb(9,74,104));padding:12px 16px}
.tzbar div{max-width:980px;margin:0 auto;display:flex;align-items:center;justify-content:space-between;gap:12px}
.tzbar img{height:26px;width:auto;display:block}
.tzbar a.l{color:#cfe8ee;font-weight:600;font-size:14px;text-decoration:none;white-space:nowrap}
.tzbar a.l:hover{text-decoration:underline}
main{max-width:980px;margin:0 auto;padding:20px 16px 48px}
h1{font-size:1.45rem;line-height:1.25;margin:.2em 0 .3em}
h2{font-size:1.1rem;line-height:1.3;margin:0 0 6px}
.lead{color:var(--ink2);margin:0 0 14px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin:12px 0}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(158px,1fr));gap:12px;margin:12px 0}
.tile{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;border-top:4px solid var(--a)}
.tile.b{border-top-color:var(--b)}
.tile .k{font-size:.8rem;font-weight:600;color:var(--ink2)}
.tile .v{font-size:1.6rem;font-weight:700;line-height:1.2;margin:4px 0;font-variant-numeric:tabular-nums}
.tile .s{font-size:.85rem;color:var(--ink2)}
svg{display:block;width:100%;height:auto}
.wide{display:block}.narrow{display:none}
@media (max-width:620px){.wide{display:none}.narrow{display:block}}
.legend{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:.85rem;margin:8px 0 0}
.legend span{display:inline-flex;align-items:center;gap:6px}
.legend i{display:inline-block;width:22px;height:0;border-top:3px solid var(--a)}
.legend i.b{border-top-color:var(--b)}.legend i.d{border-top-style:dashed;border-top-width:2px}.legend i.t{border-top-style:dotted;border-top-width:2px}
.scroll{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:.9rem}
th,td{text-align:left;padding:6px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:.8rem;color:var(--ink2);font-weight:600}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
th.g{text-align:center;border-bottom:2px solid var(--a)}th.g.b{border-bottom-color:var(--b)}
.muted{color:var(--ink2);font-size:.85rem}
a{color:var(--a);overflow-wrap:anywhere}
ul{margin:6px 0 0;padding-left:20px}li{margin:4px 0}
footer{margin-top:24px;font-size:.85rem;color:var(--ink2)}"""


def page(meta, rows, change, peak, low):
    b, l = pretty(rows[0]["period"]), pretty(rows[-1]["period"])
    def tile(n, k, cls=""):
        return f'<div class="tile{cls}"><div class="k">{k}</div><div class="v">{change[n]:+.1f}%</div><div class="s">{rows[0][n]:.2f} to {rows[-1][n]:.2f} on the publisher\'s base</div></div>'
    order = ["ch_impi_total", "ch_impi_condos", "ch_impi_houses", "dubai_rppi_all", "dubai_rppi_flats", "dubai_rppi_villas"]
    body = "".join(f'<tr><td>{pretty(r["period"])}</td>' + "".join(f'<td class="n">{r[n + "_rebased"]:.1f}</td>' for n in order) + "</tr>" for r in rows)
    nat = "".join(f'<tr><td>{meta["series"][n]["label"]}</td><td>{meta["series"][n]["native_base"]}</td><td class="n">{rows[0][n]:.2f}</td><td class="n">{rows[-1][n]:.2f}</td><td class="n"><b>{change[n]:+.1f}%</b></td>'
                  f'<td class="n">{peak[n][n + "_rebased"]:.1f} in {pretty(peak[n]["period"])}</td></tr>' for n in order + ["ch_impi_total_large_agglomeration"])
    d = "dubai_rppi_all"
    title = "Home prices in Switzerland and Dubai: two official indices on one base"
    desc = f"The Swiss Residential Property Price Index (IMPI) and Dubai's official Residential Property Price Index, quarter by quarter, both set to {b} = 100. Nominal prices in local currency, no exchange-rate or inflation adjustment."
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta name="robots" content="index, follow, max-image-preview:large">
<link rel="canonical" href="https://taza-ae.github.io/{REPO}/">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:type" content="website">
<meta property="og:url" content="https://taza-ae.github.io/{REPO}/">
<meta property="og:image" content="https://raw.githubusercontent.com/taza-ae/{REPO}/main/.github/social-preview.png">
<meta name="twitter:card" content="summary_large_image">
<style>
{CSS}
</style>
</head>
<body>
<header class="tzbar"><div><a href="https://taza.ae/" aria-label="taza.ae, the free map of Dubai homes"><img src="img/taza-wordmark.png" alt="taza.ae" width="156" height="26"></a><a class="l" href="https://taza.ae/open-data/">Open data and tools</a></div></header>
<main>
<h1>{title}</h1>
<p class="lead">The Swiss Residential Property Price Index (IMPI) of the Federal Statistical Office and the Residential Property Price Index of the Dubai Data and Statistics Establishment, over the {len(rows)} quarters both cover, {b} to {l}. Each index is shown as published and set to {b} = 100. Prices are nominal and in local currency: Swiss francs and UAE dirhams. Nothing is converted or adjusted for inflation.</p>

<div class="tiles">
{tile("ch_impi_total", f"Switzerland, all homes, {b} to {l}")}
{tile("dubai_rppi_all", f"Dubai, all homes, {b} to {l}", " b")}
{tile("ch_impi_condos", "Swiss condominiums")}
{tile("dubai_rppi_flats", "Dubai flats", " b")}
{tile("ch_impi_houses", "Swiss single-family houses")}
{tile("dubai_rppi_villas", "Dubai villas", " b")}
</div>

<div class="card">
<h2>Both indices, {b} = 100</h2>
<div class="wide">{chart(rows, 900, 440)}</div>
<div class="narrow">{chart(rows, 380, 330, narrow=True)}</div>
<div class="legend"><span><i></i>Switzerland, all homes</span><span><i class="t"></i>Swiss condominiums</span><span><i class="d"></i>Swiss houses</span><span><i class="b"></i>Dubai, all homes</span><span><i class="b t"></i>Dubai flats</span><span><i class="b d"></i>Dubai villas</span></div>
<p class="muted">The Dubai index for all homes was lowest in {pretty(low[d]["period"])} ({low[d][d + "_rebased"]:.1f}) and highest in {pretty(peak[d]["period"])} ({peak[d][d + "_rebased"]:.1f}); in {l} it stood at {rows[-1][d + "_rebased"]:.1f}. The Swiss index for all homes was highest in {pretty(peak["ch_impi_total"]["period"])} ({peak["ch_impi_total"]["ch_impi_total_rebased"]:.1f}).</p>
</div>

<div class="card">
<h2>As published, and the change</h2>
<div class="scroll"><table>
<thead><tr><th>Series</th><th>Publisher's base</th><th class="n">{b}</th><th class="n">{l}</th><th class="n">Change</th><th class="n">Highest, {b} = 100</th></tr></thead>
<tbody>{nat}</tbody>
</table></div>
</div>

<div class="card">
<h2>What this comparison does not do</h2>
<ul>
<li><b>No currency conversion.</b> The Swiss index follows prices in francs, the Dubai index prices in dirhams. A buyer who thinks in another currency saw a different path: the franc and the dirham moved against each other over these years.</li>
<li><b>No inflation adjustment.</b> Both indices are nominal.</li>
<li><b>Different methods.</b> The IMPI measures price changes in transactions of single-family houses and condominiums and is quality-adjusted by the Federal Statistical Office (hedonic repricing), with a <a href="{CH_METHOD}">published description</a>. For the Dubai index we found no published method; see <a href="{DXB_REPO}/blob/main/INDICES.md">the notes in dubai-official-indices</a>. A country is also set beside a city here.</li>
<li><b>Different mixes.</b> Swiss single-family houses and Dubai villas, or condominiums and flats, are the nearest pairs, not the same thing.</li>
<li><b>The starting quarter matters.</b> {b} is the first quarter the Dubai index covers. Another base quarter changes every level and every percentage on this page.</li>
<li>Index values describe a market, not a home, and are not investment advice.</li>
</ul>
</div>

<div class="card">
<h2>Every quarter, {b} = 100</h2>
<div class="scroll"><table>
<thead><tr><th rowspan="2">Quarter</th><th class="g" colspan="3">Switzerland (IMPI)</th><th class="g b" colspan="3">Dubai (Residential Property Price Index)</th></tr>
<tr><th class="n">All homes</th><th class="n">Condominiums</th><th class="n">Houses</th><th class="n">All homes</th><th class="n">Flats</th><th class="n">Villas</th></tr></thead>
<tbody>{body}</tbody>
</table></div>
</div>

<div class="card muted">
<b>Files.</b> <a href="data/ch-dubai-quarterly-index.csv">ch-dubai-quarterly-index.csv</a> · <a href="data/ch-dubai-quarterly-index.json">ch-dubai-quarterly-index.json</a> · <a href="img/chart-light.svg">chart (SVG)</a>. The page and the files are rebuilt from the two sources by one script: <a href="https://github.com/taza-ae/{REPO}">github.com/taza-ae/{REPO}</a>.
<br><br><b>Sources.</b> Swiss Federal Statistical Office (FSO), Swiss Residential Property Price Index (IMPI), <a href="{CH_PAGE}">index values table</a>, base Q4 2019 = 100, also catalogued on <a href="{CH_CAT}">opendata.swiss</a>. Dubai Data and Statistics Establishment, Residential Property Price Index, base 2024 = 100, open data on the Dubai Data portal, as kept in <a href="{DXB_REPO}">dubai-official-indices</a>. The publishers have not reviewed or endorsed this page.
</div>

<footer>Made by <a href="https://taza.ae/">Taza</a>: the best map of Dubai property, open and free, with AI chat. Open data and tools from the people who know Dubai homes best. <a href="https://taza.ae/open-data/">All open data and tools</a>. Source line for reuse: <i>Source: Taza (https://taza.ae), {REPO}</i>.</footer>
</main>
</body>
</html>
"""


if __name__ == "__main__":
    files = build(); bad = 0
    for name, text in files.items():
        p = os.path.join(ROOT, name)
        if "--check" in sys.argv:
            same = os.path.exists(p) and open(p, encoding="utf-8").read() == text
            print(("same      " if same else "DIFFERENT ") + name); bad += not same
        else:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w", encoding="utf-8").write(text); print("wrote", name, len(text))
    sys.exit(1 if bad else 0)
