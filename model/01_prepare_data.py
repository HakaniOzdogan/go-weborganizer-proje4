# -*- coding: utf-8 -*-
"""
Faz 0 — Egitim verisi hazirligi.

md/egitim-plani konusmasindaki Faz 0 karsiligi:
  1. text_content'teki Markdown link/gorsel gurultusunu temizler
     (menu/nav linkleri modelin yuzeysel kalip ogrenmesine yol aciyordu —
     pilotta Isvecce kumar sitesi ornegi buna isaret etmisti)
  2. Dil uyusmazliklarini cozer: language alani detected_language ile
     degistirilir (langdetect gercek metne bakiyor, orijinal etiket
     bootstrap/websearch asamasindan kalma tahmindi)
  3. label_source guven agirligi atar: llm_search/ut1/urlhaus = 1.0,
     heuristic_tr = 0.65 (TR bulk anahtar kelime tahmini, dogrulanmamis)

Girdi : output/zenginlestirilmis_veri_seti.csv
Cikti : model/data/egitim_hazir.csv (ayni sema + sample_weight sutunu)
"""
import csv
import re
import sys
from pathlib import Path

MODEL_DIR = Path(__file__).resolve().parent
BASE = MODEL_DIR.parent
INPUT = BASE / "output" / "zenginlestirilmis_veri_seti.csv"
OUTPUT_DIR = MODEL_DIR / "data"
OUTPUT = OUTPUT_DIR / "egitim_hazir.csv"
METADATA = OUTPUT_DIR / "domain_metadata.csv"

sys.path.insert(0, str(BASE / "scripts"))
try:
    from langdetect import detect, DetectorFactory
    DetectorFactory.seed = 0
    HAS_LANGDETECT = True
except ImportError:
    HAS_LANGDETECT = False

LABEL_WEIGHTS = {
    "llm_search": 1.0,
    "ut1": 1.0,
    "urlhaus": 1.0,
    "heuristic_tr": 0.65,
    # 2026-07-16/18 genislemesinde eklenen kaynaklar:
    "openphish": 1.0,           # dogrulanmis taze phishing feed
    "phishstats": 1.0,          # dogrulanmis, domain yasi da rapor ediyor
    "phishing_database": 0.85,  # buyuk agregator, DNS-canli kontrollu ama tekil dogrulama yok
    "manuel_dogrulama": 1.0,    # elle incelenmis (aktif ogrenme turu)
    "heuristic_tranco": 0.65,   # heuristic_tr ile ayni guven seviyesi — anahtar kelime tahmini
}

# Markdown link/gorsel/nav gurultusunu temizleyen regex'ler
RE_IMG = re.compile(r"!\[[^\]]*\]\([^)]*\)")
RE_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
RE_BARE_URL = re.compile(r"https?://\S+")
RE_MULTI_WS = re.compile(r"[ \t]{2,}")
RE_MULTI_NL = re.compile(r"\n{3,}")
# Kisa navigasyon satirlari: "Home", "Login", "Skip to Main Content" gibi
RE_SHORT_NAV_LINE = re.compile(r"^\s*[-*]?\s*\S{1,25}\s*$")


def clean_text(text: str) -> str:
    if not text:
        return text
    text = RE_IMG.sub("", text)               # ![alt](url) -> sil
    text = RE_LINK.sub(r"\1", text)            # [metin](url) -> metin
    text = RE_BARE_URL.sub("", text)           # ciplak URL'ler
    lines = text.split("\n")
    kept = []
    for ln in lines:
        stripped = ln.strip()
        # 3 kelimeden kisa, buyuk ihtimalle menu/nav satiri (baslikla karismasin
        # diye sadece kucuk harfli/ozel karaktersiz kisa satirlari ele)
        word_count = len(stripped.split())
        if 0 < word_count <= 2 and len(stripped) < 20:
            continue
        kept.append(ln)
    text = "\n".join(kept)
    text = RE_MULTI_WS.sub(" ", text)
    text = RE_MULTI_NL.sub("\n\n", text)
    return text.strip()


def load_metadata() -> dict:
    """scripts/20_metadata_enrich.py ciktisi — og:type/twitter:card/keywords
    gibi sitenin KENDI BEYAN ETTIGI yapisal sinyaller (2026-07-19 kesfi:
    Crawl4AI bunlari zaten yakaliyordu, sadece kullanmiyorduk). XLM-R zaten
    bir metin modeli oldugu icin ayri bir stacking katmani kurmaya gerek
    yok — bu alanlari text'in basina kisa bir etiket olarak ekliyoruz,
    model normal dikkat mekanizmasiyla kullanir."""
    meta_of = {}
    if not METADATA.exists():
        return meta_of
    with open(METADATA, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            d = row["domain"]
            parts = []
            if row.get("og_type"):
                parts.append(f"sayfa_turu:{row['og_type']}")
            if row.get("twitter_card"):
                parts.append(f"icerik_karti:{row['twitter_card']}")
            if row.get("keywords"):
                parts.append(f"anahtar_kelimeler:{row['keywords']}")
            if parts:
                meta_of[d] = " | ".join(parts)
    return meta_of


def resolve_language(row: dict) -> str:
    detected = (row.get("detected_language") or "").strip()
    claimed = (row.get("language") or "").strip()
    # detected_language sutunu final CSV'de yok (crawl JSONL'de vardi, quality
    # asamasinda dusuruldu) -> temiz metinden yeniden tespit et
    text = row.get("text_content", "")
    if HAS_LANGDETECT and len(text) > 40:
        try:
            return detect(text[:2000])
        except Exception:
            pass
    return claimed or detected or "unknown"


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if not INPUT.exists():
        print(f"HATA: {INPUT} bulunamadi. Once scripts/04_quality.py calistir.")
        return

    meta_of = load_metadata()
    print(f"Yapisal meta veri (og:type/twitter:card/keywords): {len(meta_of)} domain icin bulundu")

    total = kept = 0
    lang_changed = meta_added = 0
    with open(INPUT, encoding="utf-8") as f_in, \
         open(OUTPUT, "w", newline="", encoding="utf-8") as f_out:
        reader = csv.DictReader(f_in)
        fieldnames = list(reader.fieldnames) + ["sample_weight"]
        writer = csv.DictWriter(f_out, fieldnames=fieldnames)
        writer.writeheader()

        for row in reader:
            total += 1
            cleaned = clean_text(row["text_content"])
            if len(cleaned.split()) < 30:
                continue  # temizlik sonrasi cok kisa kalanlari ele

            meta_tag = meta_of.get(row.get("domain", ""))
            if meta_tag:
                cleaned = f"[{meta_tag}] {cleaned}"
                meta_added += 1

            new_lang = resolve_language(row)
            if new_lang != row.get("language", ""):
                lang_changed += 1

            row["text_content"] = cleaned
            row["language"] = new_lang
            row["sample_weight"] = LABEL_WEIGHTS.get(row.get("label_source", ""), 0.8)
            writer.writerow(row)
            kept += 1

    print(f"Girdi: {total} satir")
    print(f"Cikti: {kept} satir -> {OUTPUT}")
    print(f"Temizlik sonrasi cok kisa kaldigi icin elenen: {total - kept}")
    print(f"Dil etiketi degisen: {lang_changed}")
    print(f"Yapisal meta etiketi eklenen satir: {meta_added}")


if __name__ == "__main__":
    main()
