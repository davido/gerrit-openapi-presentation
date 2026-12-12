#!/usr/bin/env python3
"""Build a self-contained HTML slide deck from a Markdown source.

The Markdown is the reviewable source of truth (hand it to Codex); this script
is the presentation layer (CSS/JS template). Mirrors the OpenAPI pipeline:
one source in, one generated artifact out.

Usage:  python3 build.py presentation.md presentation.html

Slide syntax (slides separated by a line containing only `---`):
  > text        eyebrow (mono label above the title)
  >> text       act eyebrow (amber, for the "Act III" slides)
  # text        slide title  (h1, title slide)
  ## text       slide title  (h2)
  - text        bullet (collected into a styled list)
  ~ text         lede paragraph (muted)
  @ label       footer label override (else derived from the eyebrow)
  ```html ...```  raw HTML passthrough (for the flow / map / timeline slides)
Inline: **bold** -> emphasised, `code` -> code chip, *em* -> italic.
"""
import base64
import html
import os
import re
import sys

CSS = r"""
  :root{
    --ink:#0b111b;--ink2:#111a28;--surface:#17222f;--surface2:#1d2a3a;
    --line:#2a3a4e;--text:#e8eef4;--muted:#93a6ba;--faint:#6b7f94;
    --teal:#2dd4bf;--teal-dim:#15463f;--fork:#5aa0e6;--vanilla:#34d399;
    --amber:#f5b64a;--rose:#f1737a;
    --mono:ui-monospace,"SF Mono",SFMono-Regular,Menlo,Consolas,"Liberation Mono",monospace;
    --sans:-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;
  }
  *{box-sizing:border-box} html{scroll-behavior:smooth} body{margin:0}
  .deck{background:radial-gradient(1200px 600px at 80% -10%,#16283a 0%,transparent 55%),radial-gradient(900px 500px at -10% 110%,#122032 0%,transparent 55%),var(--ink);
    color:var(--text);font-family:var(--sans);-webkit-font-smoothing:antialiased;scroll-snap-type:y mandatory;height:100vh;overflow-y:auto}
  @media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
  .slide{scroll-snap-align:start;min-height:100vh;display:flex;flex-direction:column;justify-content:center;padding:clamp(28px,6vw,88px);position:relative;border-bottom:1px solid rgba(255,255,255,.03)}
  .wrap{width:100%;max-width:1040px;margin:0 auto}
  .eyebrow{font-family:var(--mono);font-size:12px;letter-spacing:.22em;text-transform:uppercase;color:var(--teal);display:flex;align-items:center;gap:12px;margin:0 0 22px}
  .eyebrow::before{content:"";width:28px;height:1px;background:var(--teal);opacity:.7}
  .eyebrow.act{color:var(--amber)} .eyebrow.act::before{background:var(--amber)}
  h1{font-size:clamp(34px,6.6vw,76px);line-height:1.02;letter-spacing:-.02em;margin:0;font-weight:800;text-wrap:balance}
  h2{font-size:clamp(25px,4.2vw,46px);line-height:1.08;letter-spacing:-.015em;margin:0 0 26px;font-weight:750;text-wrap:balance}
  .lede{font-size:clamp(16px,2.1vw,22px);color:var(--muted);line-height:1.5;max-width:64ch;margin:18px 0 0}
  .kicker{color:var(--teal)} strong.hl{color:var(--text);font-weight:700}
  .meta{display:flex;flex-wrap:wrap;gap:10px 26px;margin-top:40px;font-family:var(--mono);font-size:13px;color:var(--muted)}
  .meta b{color:var(--text);font-weight:600}
  .byline{margin-top:30px;font-family:var(--mono);font-size:12.5px;color:var(--faint);letter-spacing:.04em}
  .hook{margin-top:22px;font-size:17px;line-height:1.55;color:var(--vanilla);max-width:780px} .hook b{color:var(--teal);font-weight:700}
  ul.points{list-style:none;padding:0;margin:8px 0 0;display:grid;gap:13px}
  ul.points li{position:relative;padding-left:26px;font-size:clamp(15px,2vw,20px);line-height:1.45;color:#d4dfe9}
  ul.points li::before{content:"";position:absolute;left:0;top:.6em;width:9px;height:9px;border:1.5px solid var(--teal);border-radius:2px;transform:rotate(45deg)}
  code,.m{font-family:var(--mono);font-size:.86em;background:rgba(45,212,191,.09);color:#a9ece2;padding:2px 7px;border-radius:5px;border:1px solid rgba(45,212,191,.16)}
  .two{display:grid;grid-template-columns:1fr 1fr;gap:24px} @media(max-width:760px){.two{grid-template-columns:1fr}}
  .card{background:linear-gradient(180deg,var(--surface),var(--ink2));border:1px solid var(--line);border-radius:14px;padding:22px 24px}
  .card h3{margin:0 0 10px;font-size:18px;letter-spacing:.01em} .card p{margin:0;color:var(--muted);font-size:14.5px;line-height:1.5}
  .tag{font-family:var(--mono);font-size:11px;letter-spacing:.14em;text-transform:uppercase;color:var(--faint)}
  .flow{display:flex;align-items:stretch;flex-wrap:wrap;margin-top:12px}
  .node{flex:1 1 150px;min-width:140px;background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:16px;text-align:center}
  .node .nt{font-family:var(--mono);font-size:12px;color:var(--faint);text-transform:uppercase;letter-spacing:.12em}
  .node .nm{font-size:15px;margin-top:6px;color:#dfe8f0;font-weight:600;overflow-wrap:anywhere;word-break:break-word}
  .node.hub{border-color:var(--teal);background:linear-gradient(180deg,rgba(45,212,191,.12),rgba(45,212,191,.03));box-shadow:0 0 0 1px rgba(45,212,191,.25),0 10px 40px -18px rgba(45,212,191,.6)}
  .node.hub .nm{color:var(--teal)}
  .arrow{display:flex;align-items:center;justify-content:center;color:var(--teal);font-size:22px;padding:0 10px;flex:0 0 auto} @media(max-width:720px){.arrow{transform:rotate(90deg);width:100%;padding:6px 0}}
  .fanout{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-top:14px} @media(max-width:720px){.fanout{grid-template-columns:repeat(2,1fr)}}
  .leaf{background:var(--ink2);border:1px dashed var(--line);border-radius:10px;padding:12px;text-align:center;font-size:13px;color:var(--muted)}
  .leaf b{display:block;color:#dbe6ef;font-size:14px;margin-bottom:2px}
  .mapcols{display:grid;grid-template-columns:0.85fr 1.7fr;gap:22px} @media(max-width:820px){.mapcols{grid-template-columns:1fr}}
  .col h3{display:flex;align-items:center;gap:10px;margin:0 0 14px;font-size:15px;font-family:var(--mono);letter-spacing:.08em;text-transform:uppercase}
  .dot{width:10px;height:10px;border-radius:50%} .dot.f{background:var(--fork)} .dot.v{background:var(--vanilla)} .dot.a{background:var(--amber)}
  .chips{display:flex;flex-wrap:wrap;gap:8px}
  .chip{font-family:var(--mono);font-size:12px;padding:6px 10px;border-radius:7px;border:1px solid var(--line);background:var(--ink2);color:#cdd9e4;white-space:nowrap}
  .chip.f{border-left:3px solid var(--fork)} .chip.v{border-left:3px solid var(--vanilla)} .chip.a{border-left:3px solid var(--amber)}
  .grp{margin-bottom:15px} .grp .tag{display:block;margin-bottom:7px}
  .stats{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;margin-top:10px} @media(max-width:720px){.stats{grid-template-columns:repeat(2,1fr)}}
  .stat{border:1px solid var(--line);border-radius:12px;padding:18px;background:var(--surface)}
  .stat .n{font-size:clamp(28px,5vw,44px);font-weight:800;letter-spacing:-.02em;font-variant-numeric:tabular-nums;color:var(--teal)}
  .stat .l{color:var(--muted);font-size:13px;margin-top:4px;line-height:1.35}
  .pill{display:inline-flex;gap:8px;align-items:center;font-family:var(--mono);font-size:12px;color:var(--vanilla);border:1px solid rgba(52,211,153,.3);background:rgba(52,211,153,.08);padding:4px 10px;border-radius:999px}
  .timeline{display:flex;flex-wrap:wrap;margin-top:14px}
  .tl{flex:1 1 150px;min-width:140px;border-top:2px solid var(--line);padding:16px 14px 0;position:relative}
  .tl::before{content:"";position:absolute;top:-7px;left:0;width:12px;height:12px;border-radius:50%;background:var(--ink);border:2px solid var(--teal)}
  .tl.bad::before{border-color:var(--rose)} .tl.good::before{border-color:var(--vanilla)}
  .tl .v{font-family:var(--mono);font-size:12px;color:var(--teal);letter-spacing:.08em}
  .tl .h{font-weight:700;font-size:15px;margin:6px 0 4px} .tl .d{color:var(--muted);font-size:13px;line-height:1.4}
  .tl .verdict{font-family:var(--mono);font-size:11px;margin-top:8px;display:inline-block}
  .verdict.nogo{color:var(--rose)} .verdict.go{color:var(--vanilla)}
  .defect{border-left:3px solid var(--rose)} .defect .tag{color:var(--rose)}
  .gapcrown{text-align:center;font-family:var(--mono);letter-spacing:.14em;text-transform:uppercase;color:#06231f;font-weight:800;background:linear-gradient(90deg,var(--teal),var(--vanilla));border-radius:10px;padding:13px}
  .gapup{text-align:center;color:var(--teal);font-size:15px;line-height:1;opacity:.8}
  .gaprow{display:grid;grid-template-columns:104px 1fr;gap:14px;align-items:stretch}
  .gaprow .ly{font-family:var(--mono);font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:var(--faint);display:flex;align-items:center}
  .gap2{display:grid;grid-template-columns:1fr 1fr;gap:10px} @media(max-width:620px){.gap2{grid-template-columns:1fr}}
  .gapblk{border:1px solid var(--line);border-radius:10px;padding:11px 14px;background:var(--surface);text-align:center}
  .gapblk b{display:block;font-family:var(--mono);font-size:13.5px;color:#dfe8f0}
  .gapblk small{color:var(--muted);font-size:11.5px}
  .gapblk.found{border-color:var(--teal);background:linear-gradient(180deg,rgba(45,212,191,.12),rgba(45,212,191,.03))}
  .gapblk.contract{border-left:3px solid var(--vanilla)} .gapblk.human{border-left:3px solid var(--fork)}
  .gapblk.agent{border-left:3px solid var(--teal)} .gapblk.skill{border-left:3px solid var(--amber)}
  .diagram{margin:14px 0 0;text-align:center}
  .diagram img{max-width:100%;max-height:60vh;border-radius:12px;border:1px solid var(--line);background:#fff;box-shadow:0 20px 60px -30px rgba(0,0,0,.8)}
  .diagram.small{margin-top:10px} .diagram.small img{max-height:16vh}
  .diagram.med{margin-top:10px} .diagram.med img{max-height:50vh}
  .diagram.big{margin-top:6px} .diagram.big img{max-height:74vh}
  .outline{list-style:none;margin:12px 0 0;padding:0;display:grid;grid-template-columns:1fr 1fr;gap:10px 48px}
  .outline li{display:flex;gap:16px;align-items:baseline;padding:12px 2px;border-top:1px solid var(--line)}
  .outline .cn{font-family:var(--mono);color:var(--teal);font-size:15px;font-weight:700;min-width:30px}
  .outline b{display:block;font-size:17px;color:var(--text);font-weight:650;margin-bottom:3px;font-family:var(--mono)}
  .outline .d{display:block;font-size:12.5px;color:var(--muted);line-height:1.45}
  .tlbig{text-align:center;margin:6px 0 26px}
  .tlbig .big{display:block;font-size:92px;font-weight:800;color:var(--teal);line-height:1;letter-spacing:-.02em}
  .tlbig .lbl{display:block;font-size:15px;color:var(--vanilla);margin-top:12px}
  .tlrow{display:flex;flex-direction:column;align-items:stretch;gap:0;max-width:640px;margin:0 auto}
  .tlstep{border-top:2px solid var(--line);padding:16px 22px}
  .tlstep.done{border-top-color:var(--teal)}
  .tlstep b{display:block;font-size:26px;color:var(--text);margin:0 0 5px;letter-spacing:-.01em}
  .tlstep.done b{color:var(--teal)}
  .tlstep .who{display:block;font-size:13px;color:var(--muted);line-height:1.5}
  .tlarr{display:flex;align-items:center;justify-content:center;color:var(--teal);font-size:22px;padding:4px 0}
  .statrow{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;margin-top:10px}
  .stat{border:1px solid var(--line);border-radius:12px;padding:16px 18px;background:rgba(255,255,255,.02)}
  .stat .n{display:block;font-size:42px;font-weight:800;color:var(--teal);line-height:1;letter-spacing:-.02em}
  .stat .k{display:block;font-size:14px;color:var(--text);margin-top:8px;font-weight:600}
  .stat .s{display:block;font-size:11.5px;color:var(--muted);margin-top:3px}
  .stab{width:100%;border-collapse:collapse;font-size:13px;font-variant-numeric:tabular-nums;margin-top:18px}
  .stab th{text-align:right;color:var(--faint);font-family:var(--mono);font-size:11px;text-transform:uppercase;letter-spacing:.09em;padding:7px 14px;border-bottom:1px solid var(--line)}
  .stab th:first-child,.stab td:first-child{text-align:left}
  .stab td{text-align:right;padding:7px 14px;color:#cdd9e4;border-bottom:1px solid rgba(255,255,255,.04)}
  .stab td:first-child{font-family:var(--mono);color:#dfe8f0}
  .stab tr.tot td{color:var(--teal);font-weight:700;border-bottom:none}
  .chain{max-width:800px;margin:14px auto 0}
  .clayer{display:flex;align-items:center;gap:20px;border:1px solid var(--line);border-radius:14px;padding:16px 24px;background:rgba(255,255,255,.02)}
  .clayer .role{font-family:var(--mono);font-size:11px;letter-spacing:.14em;text-transform:uppercase;color:var(--faint);min-width:90px}
  .clayer .body b{display:block;font-family:var(--mono);font-size:20px;color:#eaf1f8;font-weight:700}
  .clayer .body em{display:block;font-style:normal;font-size:12.5px;color:var(--muted);margin-top:4px}
  .clayer .op{margin-left:auto;font-family:var(--mono);font-size:11px;color:var(--teal);border:1px solid rgba(52,211,153,.35);background:rgba(52,211,153,.08);padding:5px 12px;border-radius:999px;white-space:nowrap}
  .clayer.base{border-color:rgba(52,211,153,.55);background:rgba(52,211,153,.09)}
  .clayer.base .body b{color:var(--teal)}
  .cjoin{text-align:center;color:var(--teal);font-family:var(--mono);font-size:11px;letter-spacing:.16em;text-transform:uppercase;padding:8px 0;opacity:.85}
  .codecols{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:10px} @media(max-width:860px){.codecols{grid-template-columns:1fr}} .codecols>pre{min-width:0} .codecols code.block{font-size:10.5px;line-height:1.5}
  pre{margin:0;background:#070b12;border:1px solid var(--line);border-radius:12px;padding:15px 16px;overflow-x:auto}
  pre .lang{font-family:var(--mono);font-size:11px;letter-spacing:.14em;text-transform:uppercase;color:var(--faint);display:block;margin-bottom:10px}
  code.block{display:block;background:none;border:none;padding:0;color:#d4e2e0;font-family:var(--mono);font-size:12.5px;line-height:1.6;white-space:pre}
  .kw{color:#7fb2ff} .str{color:#8fd99a} .fn{color:#f5b64a} .cm{color:#607488;font-style:italic} .ty{color:#2dd4bf}
  .foot{position:absolute;left:clamp(28px,6vw,88px);right:clamp(28px,6vw,88px);bottom:22px;display:flex;justify-content:space-between;align-items:center;font-family:var(--mono);font-size:11.5px;color:var(--faint);letter-spacing:.06em}
  .progress{position:fixed;top:0;left:0;height:3px;background:var(--teal);width:0;z-index:50;transition:width .2s ease;box-shadow:0 0 12px rgba(45,212,191,.7)}
  .hint{position:fixed;right:14px;top:12px;font-family:var(--mono);font-size:11px;color:var(--faint);z-index:50;opacity:.6}
  @media print{
    .deck{height:auto;overflow:visible;display:block;-webkit-print-color-adjust:exact;print-color-adjust:exact}
    .slide{min-height:auto;page-break-after:always;break-after:page;border:none}
    .slide:last-child{page-break-after:auto;break-after:auto}
    .progress,.hint{display:none}
  }
"""

JS = r"""
  var deck=document.getElementById('deck'),prog=document.getElementById('prog');
  var slides=[].slice.call(document.querySelectorAll('.slide'));
  function update(){var h=deck.scrollHeight-deck.clientHeight;prog.style.width=(h>0?(deck.scrollTop/h*100):0)+'%';}
  deck.addEventListener('scroll',update);update();
  function reduceMo(){return !!(window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches);}
  function beh(){return reduceMo()?'auto':'smooth';}
  // nearest slide by offset, so tall slides at small viewports never skip
  function curIdx(){var y=deck.scrollTop,best=0,bd=Infinity;for(var i=0;i<slides.length;i++){var d=Math.abs(slides[i].offsetTop-y);if(d<bd){bd=d;best=i;}}return best;}
  function go(d){var n=Math.max(0,Math.min(slides.length-1,curIdx()+d));slides[n].scrollIntoView({behavior:beh()});}
  window.addEventListener('keydown',function(e){
    if(e.key==='ArrowDown'||e.key==='PageDown'||e.key===' '){e.preventDefault();go(1);}
    else if(e.key==='ArrowUp'||e.key==='PageUp'){e.preventDefault();go(-1);}
    else if(e.key==='Home'){e.preventDefault();slides[0].scrollIntoView({behavior:beh()});}
    else if(e.key==='End'){e.preventDefault();slides[slides.length-1].scrollIntoView({behavior:beh()});}});
"""


ASSET_DIR = "."
_MIME = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
         "svg": "image/svg+xml", "webp": "image/webp", "gif": "image/gif"}


def img_data_uri(path):
    """Inline a local image as a base64 data URI (the artifact CSP blocks remote hosts)."""
    full = path if os.path.isabs(path) else os.path.join(ASSET_DIR, path)
    with open(full, "rb") as fh:
        b64 = base64.b64encode(fh.read()).decode("ascii")
    mime = _MIME.get(path.rsplit(".", 1)[-1].lower(), "image/png")
    return f"data:{mime};base64,{b64}"


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"&amp;(#?[0-9a-zA-Z]+;)", r"&\1", s)  # keep entities like &rarr; &amp; &#8594;
    s = re.sub(r"\*\*(.+?)\*\*", r'<strong class="hl">\1</strong>', s)
    s = re.sub(r"==(.+?)==", r'<span class="kicker">\1</span>', s)
    s = re.sub(r"`(.+?)`", r"<code>\1</code>", s)
    s = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<em>\1</em>", s)
    return s


def render_slide(block, idx, total):
    lines = block.split("\n")
    eyebrow = eyebrow_cls = foot = None
    parts, bullets = [], []

    def flush():
        if bullets:
            parts.append('<ul class="points">' + "".join(bullets) + "</ul>")
            bullets.clear()

    i = 0
    while i < len(lines):
        s = lines[i].strip()
        if s.startswith("```html"):
            flush()
            raw = []
            i += 1
            while i < len(lines) and lines[i].strip() != "```":
                raw.append(lines[i])
                i += 1
            parts.append("\n".join(raw))
        elif s.startswith(">> "):
            eyebrow, eyebrow_cls = s[3:], "eyebrow act"
        elif s.startswith("> "):
            eyebrow, eyebrow_cls = s[2:], "eyebrow"
        elif s.startswith("## "):
            flush(); parts.append(f"<h2>{inline(s[3:])}</h2>")
        elif s.startswith("# "):
            flush(); parts.append(f"<h1>{inline(s[2:])}</h1>")
        elif s.startswith("- "):
            bullets.append(f"<li>{inline(s[2:])}</li>")
        elif s.startswith("~ "):
            flush(); parts.append(f'<p class="lede">{inline(s[2:])}</p>')
        elif s.startswith("!img "):
            flush()
            spec = s[5:].strip().split("|")
            src_path = spec[0].strip()
            alt = spec[1].strip() if len(spec) > 1 else ""
            figcls = ("diagram " + (spec[2].strip() if len(spec) > 2 else "")).strip()
            parts.append(f'<figure class="{figcls}"><img alt="{html.escape(alt)}" '
                         f'src="{img_data_uri(src_path)}"></figure>')
        elif s.startswith("@ "):
            foot = s[2:]
        i += 1
    flush()
    if eyebrow:
        parts.insert(0, f'<p class="{eyebrow_cls}">{inline(eyebrow)}</p>')
    if foot is None:
        foot = (eyebrow or "").split("—")[0].strip() or "slide"
    inner = "\n      ".join(parts)
    return (f'  <section class="slide"><div class="wrap">\n      {inner}\n    </div>'
            f'<div class="foot"><span>{html.escape(foot)}</span>'
            f'<span>{idx:02d} / {total:02d}</span></div></section>')


def build(md):
    blocks = [b for b in re.split(r"\n---\n", md.strip()) if b.strip()]
    total = len(blocks)
    slides = "\n".join(render_slide(b, n + 1, total) for n, b in enumerate(blocks))
    return (f"<title>Gerrit OpenAPI Pipeline</title>\n<style>{CSS}</style>\n"
            f'<div class="progress" id="prog"></div>\n<div class="deck" id="deck">\n'
            f"{slides}\n</div>\n"
            f'<div class="hint">&uarr; &darr; / space to navigate</div>\n'
            f"<script>{JS}</script>\n")


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else "presentation.md"
    out = sys.argv[2] if len(sys.argv) > 2 else "presentation.html"
    ASSET_DIR = os.path.dirname(os.path.abspath(src)) or "."
    with open(src, encoding="utf-8") as f:
        md = f.read()
    # Emit pure ASCII (any non-ASCII char becomes a numeric entity) so the deck
    # renders correctly whatever charset the host page declares.
    with open(out, "w", encoding="ascii", errors="xmlcharrefreplace") as f:
        f.write(build(md))
    n = len(re.split(r"\n---\n", md.strip()))
    print(f"built {out} <- {src}  ({n} slides)")
