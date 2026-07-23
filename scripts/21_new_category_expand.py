# -*- coding: utf-8 -*-
"""
Yeni 3 kategori icin domain kesfi (2026-07-21, kullanici talebi):
Yemek Tarifleri / Mutfak, Forum / Soru-Cevap, Hava Durumu — 57->60
genisleme, bkz. scripts/taxonomy.py tarihce notu.

19_broad_expand.py ile ayni yontem: Tranco top-1M domain adi uzerinde
TR+EN anahtar-kelime regex eslesmesi + DNS canlilik kontrolu.

Cikti: sonuclar/bulk_newcat_<slug>.csv
"""
import csv
import io
import re
import socket
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
TRANCO_ZIP = BASE / "data" / "tranco" / "top-1m.csv.zip"
SONUCLAR = BASE / "sonuclar"
MAX_PER_CATEGORY = 400
DNS_WORKERS = 100

RULES = [
    # Yemek Tarifleri / Mutfak
    # NOT: "asci" (asci->ascii/datascience/scientific ile carpisiyordu) VE
    # bare "tasty" (abtasty.com gibi yanlis eslesmeler) BILEREK CIKARILDI —
    # 2026-07-22 spot-check'te 15 orneklik bir orneklemin ~10'u yanlisti.
    (r"recipe|recipes|cooking|cookbook|foodblog|yummyfood|tastyfood|"
     r"tarifleri|yemektarifi|mutfak|lezzetli",
     "Yemek Tarifleri / Mutfak"),
    # Forum / Soru-Cevap
    # NOT: bare "answers" cikarildi (astrologyanswers.com gibi yanlis
    # eslesmeler) — "questionand/qanda/soruyanit" gibi daha spesifik
    # kaliplarla degistirildi.
    (r"forum|forums|questionand|qanda|discussboard|"
     r"soruyanit|soru-cevap|forumu",
     "Forum / Soru-Cevap"),
    # Hava Durumu
    (r"weather|forecast|climate|meteo|meteorolog|"
     r"havadurumu|hava-durumu|meteoroloji",
     "Hava Durumu"),
]

COMPILED = [(re.compile(p, re.I), c) for p, c in RULES]
DOMAIN_RE = re.compile(r"^[a-z0-9.-]+\.[a-z]{2,}$")
SECOND_LEVELS = {"co", "com", "org", "net", "gov", "edu", "ac", "mil", "gen",
                 "web", "info", "biz", "or", "ne"}


def is_registrable(d):
    labels = d.split(".")
    return len(labels) == 2 or (len(labels) == 3 and labels[1] in SECOND_LEVELS)


def load_existing():
    existing = set()
    for f in SONUCLAR.glob("*.csv"):
        with open(f, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                d = (row.get("domain") or "").strip().lower()
                if d.startswith("www."):
                    d = d[4:]
                if d:
                    existing.add(d)
    return existing


def dns_alive(domains):
    def check(d):
        try:
            socket.getaddrinfo(d, 443, proto=socket.IPPROTO_TCP)
            return d
        except (OSError, UnicodeError, ValueError):
            return None
    with ThreadPoolExecutor(max_workers=DNS_WORKERS) as ex:
        return [d for d in ex.map(check, domains) if d]


def slugify(cat):
    return re.sub(r"[^a-z0-9]+", "-", cat.lower().translate(
        str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU"))).strip("-")


def main():
    existing = load_existing()
    print(f"mevcut havuz: {len(existing):,}")
    by_cat = {}
    with zipfile.ZipFile(TRANCO_ZIP) as z:
        with z.open(z.namelist()[0]) as f:
            for line in io.TextIOWrapper(f, encoding="utf-8"):
                _, _, dom = line.strip().partition(",")
                d = dom.lower()
                if not d or d in existing or not DOMAIN_RE.match(d) or not is_registrable(d):
                    continue
                label = d.replace("-", "").replace(".", "")
                for rx, cat in COMPILED:
                    if rx.search(label):
                        lst = by_cat.setdefault(cat, [])
                        if len(lst) < MAX_PER_CATEGORY * 3:
                            lst.append(d)
                        break
    total = 0
    for cat, doms in sorted(by_cat.items()):
        print(f"  {cat}: {len(doms)} aday, DNS kontrolu...")
        alive = dns_alive(doms)[:MAX_PER_CATEGORY]
        if not alive:
            print(f"    UYARI: canli domain bulunamadi")
            continue
        out = SONUCLAR / f"bulk_newcat_{slugify(cat)}.csv"
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["domain", "category", "language", "label_source"])
            for d in alive:
                w.writerow([d, cat, "", "heuristic_tranco"])
        total += len(alive)
        print(f"    -> {len(alive)} canli -> {out.name}")
    print(f"\nToplam yeni domain: {total}")


if __name__ == "__main__":
    main()
