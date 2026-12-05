"""Bundle docs/*.md into one self-contained HTML page (docs/blueprint.html)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
docs = sorted((ROOT / "docs").glob("[0-9][0-9]-*.md"))
payload = [{"id": p.stem, "md": p.read_text(encoding="utf-8")} for p in docs]
data = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")

html = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AutoValor AI Blueprint</title>
<link href="https://fonts.googleapis.com/css2?family=Inter+Tight:wght@600;700&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<style>
/* VOICE work: a technical blueprint for founders, engineers and investors
   IDEA a bound specification binder: tabbed sections, ruled tables, exact diagrams
   PICTURE the architecture diagram and the feasibility verdict on the first screen
   COLOUR white / graphite, steel band, cobalt for links and diagrams
   TYPE Inter Tight titles + Inter text
   LAYOUT sticky section list on the left at laptop width; a scrolling row of links on phones */
:root{color-scheme:light dark;--bg:light-dark(#fff,#0f1214);--ink:light-dark(#0b0d0e,#eef1f3);--mute:light-dark(#56616b,#9aa6b0);--line:light-dark(#dde2e6,#2a3136);--panel:light-dark(#f2f4f6,#171b1e);--steel:light-dark(#d5dbe0,#1c2125);--acc:light-dark(#1d4ed8,#7aa2ff)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}html{scroll-padding-top:80px}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 Inter,system-ui,sans-serif;overflow-x:clip}
header{background:var(--steel);padding:22px max(4vw,16px)}
header h1{font:700 clamp(28px,4vw,42px)/1.08 "Inter Tight",sans-serif;letter-spacing:-.02em;margin:0}
header p{margin:6px 0 0;color:var(--mute);max-width:75ch}
.wrap{display:grid;grid-template-columns:250px minmax(0,1fr);gap:40px;max-width:1280px;margin:auto;padding:24px max(4vw,16px) 80px}
nav{position:sticky;top:16px;align-self:start;display:grid;gap:2px}
nav a{color:var(--ink);text-decoration:none;padding:7px 10px;border-radius:8px;font-size:14px}
nav a:hover{background:var(--panel)}
article{max-width:900px}
section{border-bottom:1px solid var(--line);padding-bottom:28px;margin-bottom:28px}
h1,h2,h3{font-family:"Inter Tight",Inter,sans-serif;letter-spacing:-.02em;line-height:1.2}
article h1{font-size:30px;margin:0 0 14px}article h2{font-size:21px;margin:28px 0 10px}article h3{font-size:17px;margin:20px 0 8px}
a{color:var(--acc)}
.tw{overflow-x:auto;margin:12px 0}
table{border-collapse:collapse;width:100%;font-size:14px}
th{text-align:left;font-weight:600;border-bottom:2px solid var(--ink);padding:7px 8px;white-space:nowrap}
td{border-bottom:1px solid var(--line);padding:7px 8px;vertical-align:top}
code{font:13px/1.5 ui-monospace,Menlo,monospace;background:var(--panel);padding:1px 5px;border-radius:4px;overflow-wrap:anywhere}
pre{background:var(--panel);padding:14px;border-radius:10px;overflow-x:auto}pre code{background:none;padding:0}
blockquote{margin:12px 0;padding:8px 16px;border-left:3px solid var(--acc);background:var(--panel);border-radius:0 8px 8px 0}
.mermaid{background:#fff;border:1px solid var(--line);border-radius:10px;padding:12px;overflow-x:auto;margin:12px 0;color:#000}
@media(max-width:900px){.wrap{grid-template-columns:minmax(0,1fr)}nav{position:static;display:flex;overflow-x:auto;gap:4px}nav a{flex:none;background:var(--panel)}}
</style></head><body>
<header><h1>AutoValor AI: technical and commercial blueprint</h1>
<p>Feasible to build, but it only succeeds commercially if lawful data access is secured first. MVP: about 1,710 hours (USD 34,200 at USD 20/h). Includes architecture, data model, valuation engine, API, security, roadmap, costs, licensing and launch plan. All market data is synthetic.</p></header>
<div class="wrap"><nav id="toc" aria-label="Sections"></nav><article id="doc"><p>Loading…</p></article></div>
<script id="payload" type="application/json">__DATA__</script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/marked/12.0.2/marked.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"></script>
<script>
{
const docs = JSON.parse(document.getElementById('payload').textContent);
const doc = document.getElementById('doc'), toc = document.getElementById('toc');
const r = new marked.Renderer();
r.code = (code, lang) => lang === 'mermaid' ? `<div class="mermaid">${code.replace(/</g,'&lt;')}</div>`
  : `<pre><code>${code.replace(/&/g,'&amp;').replace(/</g,'&lt;')}</code></pre>`;
r.table = (h, b) => `<div class="tw"><table><thead>${h}</thead><tbody>${b}</tbody></table></div>`;
marked.use({renderer: r});
doc.innerHTML = docs.map(d => `<section id="${d.id.replace(/^\\d+-/,'s-')}">${marked.parse(d.md)}</section>`).join('');
toc.innerHTML = docs.map(d => { const t = (d.md.match(/^# (.+)$/m) || [,d.id])[1]; return `<a href="#${d.id.replace(/^\\d+-/,'s-')}">${t.replace(/</g,'&lt;')}</a>`; }).join('');
try { mermaid.initialize({startOnLoad:false, theme:'neutral', securityLevel:'strict'}); mermaid.run({querySelector:'.mermaid'}); } catch (e) {}
}
</script></body></html>"""
out = ROOT / "docs" / "blueprint.html"
out.write_text(html.replace("__DATA__", data), encoding="utf-8")
print("wrote", out)
