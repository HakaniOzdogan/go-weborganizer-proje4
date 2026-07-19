# -*- coding: utf-8 -*-
"""
Adim 4 — Merge + dedupe:
sonuclar/*.csv dosyalarini birlestirir, kategori adlarini dogrular,
capraz kategori cakismalarini oncelik kuraliyla cozer.

Oncelik kurali (md/04'teki "elle karar ver" yerine olceklenebilir kural):
    Grup I (hassas) > spesifik kategori > genel kategori
Esitlik durumunda cogunluk oyu; hala esitse deterministik secim yapilir ve
domain KORUNUR (buyuk siteleri kaybetmemek icin) ama output/cakismalar.csv'ye
elle gozden gecirme icin yazilir.

Cikti:
    output/birlesmis_domainler.csv   (domain,category,language,label_source)
    output/cakismalar.csv
    output/denge_raporu.csv          (kategori basina sayim)
"""
import csv
from collections import Counter
from pathlib import Path

from taxonomy import CATEGORIES, priority, canonical

BASE = Path(__file__).resolve().parent.parent
SONUCLAR = BASE / "sonuclar"
OUTPUT = BASE / "output"

VALID = set(CATEGORIES)


def load_rows():
    rows = []
    for f in sorted(SONUCLAR.glob("*.csv")):
        with open(f, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                d = (row.get("domain") or "").strip().lower()
                # Eski isimli CSV'ler (or. "Sigorta") 57'lik yeni taksonomiye
                # (or. "Bankacılık / Sigorta") burada otomatik cevrilir
                c = canonical((row.get("category") or "").strip())
                if d.startswith("www."):
                    d = d[4:]
                if not d or "." not in d:
                    continue
                if c not in VALID:
                    print(f"UYARI: gecersiz kategori '{c}' ({f.name}: {d}) — atlandi")
                    continue
                rows.append({
                    "domain": d,
                    "category": c,
                    "language": (row.get("language") or "").strip().lower(),
                    "label_source": (row.get("label_source") or "llm_search").strip(),
                    "_file": f.name,
                })
    return rows


def resolve(rows):
    by_domain: dict[str, list] = {}
    for r in rows:
        by_domain.setdefault(r["domain"], []).append(r)

    merged, conflicts = [], []
    for domain, cands in by_domain.items():
        cats = {c["category"] for c in cands}
        if len(cats) == 1:
            # ayni kategoride coklu kayit -> dili dolu olani tercih et, ilkini tut
            best = max(cands, key=lambda r: bool(r["language"]))
            merged.append(best)
            continue
        best_p = max(priority(c) for c in cats)
        winners = {c for c in cats if priority(c) == best_p}
        if len(winners) > 1:
            # Ayni oncelikte esitlik -> cogunluk oyu ile coz (facebook: 2x Sosyal Ag > 1x Forum)
            votes = Counter(c["category"] for c in cands if c["category"] in winners)
            top = votes.most_common()
            if len(top) == 1 or top[0][1] > top[1][1]:
                winners = {top[0][0]}
            else:
                # Gercek esitlik: domaini ATMA (buyuk siteleri kaybetme), deterministik sec
                # ve yine de raporla (elle gozden gecirilebilir)
                winners = {sorted(c for c, v in top if v == top[0][1])[0]}
                conflicts.extend(cands)
        win_cat = winners.pop()
        best = max((c for c in cands if c["category"] == win_cat),
                   key=lambda r: bool(r["language"]))
        merged.append(best)
    return merged, conflicts


def main():
    OUTPUT.mkdir(exist_ok=True)
    rows = load_rows()
    print(f"Okunan satir: {len(rows)} ({len(list(SONUCLAR.glob('*.csv')))} CSV)")

    merged, conflicts = resolve(rows)
    merged.sort(key=lambda r: (r["category"], r["domain"]))

    with open(OUTPUT / "birlesmis_domainler.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["domain", "category", "language", "label_source"])
        for r in merged:
            w.writerow([r["domain"], r["category"], r["language"], r["label_source"]])

    with open(OUTPUT / "cakismalar.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["domain", "category", "language", "label_source", "kaynak_dosya"])
        for r in sorted(conflicts, key=lambda r: r["domain"]):
            w.writerow([r["domain"], r["category"], r["language"], r["label_source"], r["_file"]])

    counts = Counter(r["category"] for r in merged)
    with open(OUTPUT / "denge_raporu.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["category", "count", "durum"])
        for cat in CATEGORIES:
            n = counts.get(cat, 0)
            durum = "OK" if n >= 100 else ("EKSIK" if n > 0 else "BOS")
            w.writerow([cat, n, durum])

    tr = sum(1 for r in merged if r["language"] == "tr")
    n_conf_domains = len({r['domain'] for r in conflicts})
    print(f"Birlesmis: {len(merged)} domain | Cakisma (korundu, elle gozden gecir): {n_conf_domains} domain")
    print(f"Dili bilinen TR orani: {tr}/{len(merged)} (bos dil alanlari crawl'da tespit edilecek)")
    print(f"Kategori doluluk: {sum(1 for c in CATEGORIES if counts.get(c, 0) >= 100)}/{len(CATEGORIES)} kategoride 100+")
    print("Raporlar: output/denge_raporu.csv, output/cakismalar.csv")


if __name__ == "__main__":
    main()
