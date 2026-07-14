# -*- coding: utf-8 -*-
"""
Adim 7 — Inceleme raporu:
Crawl ciktisindan kategori basina bir HTML sayfasi uretir; her domain
tiklaninca acilan blok icinde cekilen metnin tamamini gosterir.
Amac: model egitimine girecek veriyi domain domain gozle inceleyebilmek.

Girdi : output/crawl_sonuclar.jsonl
Cikti : output/inceleme/index.html + output/inceleme/[kategori].html
"""
import csv
import html
import json
import re
from collections import defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
INPUT = BASE / "output" / "crawl_sonuclar.jsonl"
OUTDIR = BASE / "output" / "inceleme"

CSS = """
:root { --bg:#fff; --fg:#1a1a1a; --muted:#666; --card:#f6f6f6; --border:#ddd; --ok:#1a7f37; --fail:#c62828; --accent:#0b5cad; }
@media (prefers-color-scheme: dark) {
  :root { --bg:#16181c; --fg:#e6e6e6; --muted:#9aa0a6; --card:#1f2227; --border:#33373d; --ok:#4caf50; --fail:#ef5350; --accent:#64a8e0; }
}
* { box-sizing:border-box; }
body { margin:0 auto; max-width:960px; padding:24px 16px; background:var(--bg); color:var(--fg);
       font:15px/1.55 system-ui,-apple-system,'Segoe UI',sans-serif; }
h1 { font-size:1.4em; } a { color:var(--accent); }
input[type=search] { width:100%; padding:10px 12px; margin:12px 0 20px; font-size:15px;
  border:1px solid var(--border); border-radius:8px; background:var(--card); color:var(--fg); }
details { border:1px solid var(--border); border-radius:8px; margin-bottom:10px; background:var(--card); }
summary { padding:10px 14px; cursor:pointer; display:flex; flex-wrap:wrap; gap:10px; align-items:baseline; }
summary .dom { font-weight:600; } summary .t { color:var(--muted); font-size:.9em; flex:1; min-width:120px;
  overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.badge { font-size:.75em; padding:1px 8px; border-radius:10px; border:1px solid var(--border); color:var(--muted); }
.badge.ok { color:var(--ok); border-color:var(--ok); } .badge.fail { color:var(--fail); border-color:var(--fail); }
.body { padding:0 14px 14px; } .meta { color:var(--muted); font-size:.9em; margin-bottom:8px; }
pre { white-space:pre-wrap; word-break:break-word; background:var(--bg); border:1px solid var(--border);
  border-radius:6px; padding:12px; max-height:420px; overflow:auto; font-size:13px; }
table { border-collapse:collapse; width:100%; } td,th { padding:8px 10px; border-bottom:1px solid var(--border); text-align:left; }
.num { text-align:right; } .small { color:var(--muted); font-size:.85em; }
"""

JS = """
function filtre(q){ q=q.toLowerCase();
  document.querySelectorAll('details[data-domain]').forEach(d=>{
    d.style.display = d.dataset.domain.includes(q) ? '' : 'none'; });}
"""


def slugify(name: str) -> str:
    tr_map = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    s = name.translate(tr_map).lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def page(title: str, body: str) -> str:
    return (f"<!doctype html><html lang='tr'><head><meta charset='utf-8'>"
            f"<meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{html.escape(title)}</title><style>{CSS}</style>"
            f"<script>{JS}</script></head><body>{body}</body></html>")


def domain_block(r: dict) -> str:
    e = html.escape
    ok = r.get("success")
    badge = "<span class='badge ok'>ok</span>" if ok else "<span class='badge fail'>hata</span>"
    lang = r.get("detected_language") or r.get("language") or "?"
    src = r.get("label_source", "")
    if ok:
        shown = len(r.get("text_content") or "")
        total = r.get("text_full_chars", shown)
        raw = r.get("raw_file")
        boyut = f"eğitim metni {shown:,} krk / toplam {total:,} krk"
        if raw:
            boyut += f" &nbsp;—&nbsp; <a href='../{e(raw)}'>ham metnin tamamını aç</a>"
        elif total > shown:
            boyut += " (ham dosya yok — eski pilot kaydı)"
        body = (f"<div class='meta'>URL: <a href='{e(r.get('url',''))}' rel='noreferrer'>{e(r.get('url',''))}</a>"
                f" &nbsp;|&nbsp; dil: {e(lang)} &nbsp;|&nbsp; kaynak: {e(src)}<br>"
                f"Meta açıklama: {e(r.get('meta_description') or '—')}<br>{boyut}</div>"
                f"<pre>{e(r.get('text_content') or '(boş)')}</pre>")
        title_part = e(r.get("title") or "")
    else:
        body = f"<div class='meta'>Hata: {e(r.get('error','?'))} &nbsp;|&nbsp; kaynak: {e(src)}</div>"
        title_part = ""
    return (f"<details data-domain='{e(r['domain'])}'><summary>{badge}"
            f"<span class='dom'>{e(r['domain'])}</span><span class='t'>{title_part}</span>"
            f"<span class='badge'>{e(lang)}</span></summary>"
            f"<div class='body'>{body}</div></details>")


def load_current_categories() -> dict:
    """Domain -> guncel kategori eslemesi (taksonomi/dedupe degisikliklerini
    yansitir; JSONL'deki crawl-anindaki stale kategoriye guvenilmez)."""
    merged = BASE / "output" / "birlesmis_domainler.csv"
    if not merged.exists():
        return {}
    with open(merged, newline="", encoding="utf-8") as f:
        return {row["domain"]: row["category"] for row in csv.DictReader(f)}


def main():
    OUTDIR.mkdir(parents=True, exist_ok=True)
    current = load_current_categories()
    # Retry sonrasi ayni domain birden fazla kayda sahip olabilir (eski basarisiz
    # deneme + yeni deneme) -> sadece en son denemeyi goster
    latest: dict[str, dict] = {}
    with open(INPUT, encoding="utf-8") as f:
        for line in f:
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            latest[r["domain"]] = r

    by_cat = defaultdict(list)
    for r in latest.values():
        if current and r["domain"] not in current:
            continue  # taksonomiden cikarilmis kategoriye ait / listeden dusmus
        cat = current.get(r["domain"], r.get("category", "?"))
        by_cat[cat].append(r)

    index_rows = []
    for cat in sorted(by_cat):
        recs = sorted(by_cat[cat], key=lambda r: (not r.get("success"), r["domain"]))
        n_ok = sum(1 for r in recs if r.get("success"))
        slug = slugify(cat)
        blocks = "\n".join(domain_block(r) for r in recs)
        body = (f"<p><a href='index.html'>&larr; indeks</a></p><h1>{html.escape(cat)}</h1>"
                f"<p class='small'>{len(recs)} domain, {n_ok} başarılı crawl</p>"
                f"<input type='search' placeholder='domain ara...' oninput='filtre(this.value)'>"
                f"{blocks}")
        (OUTDIR / f"{slug}.html").write_text(page(cat, body), encoding="utf-8")
        oran = f"%{100*n_ok/len(recs):.0f}" if recs else "-"
        index_rows.append(f"<tr><td><a href='{slug}.html'>{html.escape(cat)}</a></td>"
                          f"<td class='num'>{len(recs)}</td><td class='num'>{n_ok}</td>"
                          f"<td class='num'>{oran}</td></tr>")

    total = sum(len(v) for v in by_cat.values())
    total_ok = sum(1 for v in by_cat.values() for r in v if r.get("success"))
    body = (f"<h1>Veri Seti İnceleme</h1>"
            f"<p class='small'>Toplam {total} domain, {total_ok} başarılı crawl "
            f"(%{100*total_ok/total:.0f})</p>" if total else "<h1>Veri Seti İnceleme</h1><p>Veri yok</p>")
    body += ("<table><tr><th>Kategori</th><th class='num'>Domain</th>"
             "<th class='num'>Başarılı</th><th class='num'>Oran</th></tr>"
             + "".join(index_rows) + "</table>")
    (OUTDIR / "index.html").write_text(page("Veri Seti İnceleme", body), encoding="utf-8")
    print(f"{len(by_cat)} kategori sayfası + index -> {OUTDIR}")


if __name__ == "__main__":
    main()
