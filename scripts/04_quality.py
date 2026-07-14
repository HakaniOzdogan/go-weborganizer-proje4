# -*- coding: utf-8 -*-
"""
Adim 6 — Kalite kontrol (md/04-veri-semasi-kalite-kontrol.md kurallari):
  - text_content 50 kelimeden kisaysa satiri ele
  - title ve text_content ikisi de bossa satiri ele
  - bos language alanini crawl'daki tespit edilen dille doldur
  - language ile tespit edilen dil uyusmuyorsa rapora yaz (satir tutulur, elle bakilir)

Girdi : output/crawl_sonuclar.jsonl
Cikti : output/zenginlestirilmis_veri_seti.csv  (9 sutunlu final sema)
        output/dil_uyusmazligi.csv
        output/kalite_raporu.txt
"""
import csv
import json
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
INPUT = BASE / "output" / "crawl_sonuclar.jsonl"
FINAL = BASE / "output" / "zenginlestirilmis_veri_seti.csv"
LANG_REPORT = BASE / "output" / "dil_uyusmazligi.csv"
QC_REPORT = BASE / "output" / "kalite_raporu.txt"

MIN_WORDS = 50
SCHEMA = ["url", "domain", "title", "meta_description", "text_content",
          "category", "label_source", "language", "collected_at"]


def load_current_domains() -> dict:
    """Birlesmis listede su an olan domain -> guncel kategori eslemesi.
    Liste guncellenince (taksonomi degisikligi, dedupe yeniden calisimi vb.)
    JSONL'deki eski/stale kategori etiketlerinin final veri setine
    sizmasini engeller — kategori JSONL'den degil buradan alinir."""
    merged = BASE / "output" / "birlesmis_domainler.csv"
    if not merged.exists():
        return {}
    with open(merged, newline="", encoding="utf-8") as f:
        return {row["domain"]: row["category"] for row in csv.DictReader(f)}


def main():
    kept, dropped = [], Counter()
    mismatches = []
    total = ok = 0
    current = load_current_domains()

    # Retry sonrasi ayni domain birden fazla kayda sahip olabilir -> sadece
    # en son denemeyi say (istatistiklerin eski basarisiz denemelerle sisirilmemesi icin)
    latest: dict[str, dict] = {}
    with open(INPUT, encoding="utf-8") as f:
        for line in f:
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            latest[r["domain"]] = r

    for r in latest.values():
        total += 1
        if current and r["domain"] not in current:
            dropped["listeden_cikmis"] += 1
            continue
        if not r.get("success"):
            dropped["crawl_basarisiz"] += 1
            continue
        ok += 1
        title = r.get("title", "")
        text = r.get("text_content", "")
        if not title and not text:
            dropped["bos_icerik"] += 1
            continue
        if len(text.split()) < MIN_WORDS:
            dropped["kisa_icerik"] += 1
            continue

        # Kategori JSONL'deki (crawl anindaki) degil, guncel birlesmis
        # listedeki degeri kullanir — taksonomi/dedupe degisikliklerini yansitir
        category = current.get(r["domain"], r["category"]) if current else r["category"]

        lang = r.get("language") or ""
        detected = r.get("detected_language") or ""
        if not lang and detected:
            lang = detected  # bos dil alanini tespitle doldur
        elif lang and detected and lang != detected:
            mismatches.append({"domain": r["domain"], "beklenen": lang,
                               "tespit": detected, "category": category})

        kept.append({
            "url": r.get("url", f"https://{r['domain']}"),
            "domain": r["domain"],
            "title": title,
            "meta_description": r.get("meta_description", ""),
            "text_content": text,
            "category": category,
            "label_source": r.get("label_source", ""),
            "language": lang,
            "collected_at": r.get("collected_at", ""),
        })

    with open(FINAL, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=SCHEMA)
        w.writeheader()
        w.writerows(kept)

    with open(LANG_REPORT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["domain", "beklenen", "tespit", "category"])
        w.writeheader()
        w.writerows(mismatches)

    cat_counts = Counter(r["category"] for r in kept)
    tr = sum(1 for r in kept if r["language"] == "tr")
    lines = [
        f"Toplam JSONL kaydi : {total}",
        f"Basarili crawl     : {ok}",
        f"Final veri seti    : {len(kept)} satir -> {FINAL.name}",
        f"Elenenler          : {dict(dropped)}",
        f"Dil uyusmazligi    : {len(mismatches)} (bkz. {LANG_REPORT.name})",
        f"TR orani           : {tr}/{len(kept)}"
        + (f" (%{100*tr/len(kept):.1f})" if kept else ""),
        "",
        "Kategori dagilimi:",
    ]
    for cat, n in cat_counts.most_common():
        lines.append(f"  {n:5d}  {cat}")
    report = "\n".join(lines)
    QC_REPORT.write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
