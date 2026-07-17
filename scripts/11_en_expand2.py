# -*- coding: utf-8 -*-
"""
Adim (ek-6) — Tranco 2. mini gecis: kalan 300-alti kategoriler icin
dar hedefli kaliplar (10_en_expand.py'nin devami).
  - buyuk sehir adlari + haber eki -> Yerel Haber
  - .fm TLD'si -> Podcast (anchor.fm, player.fm gelenegi; agirlikli ses/podcast)
  - "developer" -> API / Dokumantasyon
Cikti: sonuclar/bulk_en2_<slug>.csv
"""
import csv
import glob
import io
import re
import socket
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
TRANCO_ZIP = BASE / "data" / "tranco" / "top-1m.csv.zip"
SONUCLAR = BASE / "sonuclar"
MAX_PER_CATEGORY = 150
DNS_WORKERS = 100

CITIES = ("london|manchester|birmingham|leeds|liverpool|glasgow|edinburgh|bristol|"
          "newyork|nyc|chicago|denver|seattle|miami|dallas|houston|atlanta|boston|"
          "philadelphia|phoenix|vegas|portland|sacramento|detroit|minneapolis|"
          "sydney|melbourne|brisbane|perth|auckland|toronto|vancouver|montreal|calgary|"
          "dublin|berlin|hamburg|munich|koeln|frankfurt|paris|lyon|marseille|"
          "madrid|barcelona|roma|milano|napoli|amsterdam|rotterdam|brussels|"
          "vienna|zurich|geneva|stockholm|oslo|copenhagen|helsinki|warsaw|prague|"
          "mumbai|delhi|bangalore|chennai|kolkata|karachi|lahore|dubai|singapore|"
          "hongkong|tokyo|osaka|seoul|shanghai|beijing|jakarta|manila|bangkok|"
          "capetown|johannesburg|nairobi|lagos|cairo|saopaulo|riodejaneiro|"
          "mexicocity|buenosaires|santiago|lima|bogota")

RULES = [
    (re.compile(rf"({CITIES})(news|live|post|times|herald|gazette|tribune|daily|today|journal)", re.I), "Yerel Haber"),
    (re.compile(r"developer", re.I), "API / Dokümantasyon"),
]
FM_CAT = "Podcast"

DOMAIN_RE = re.compile(r"^[a-z0-9.-]+\.[a-z]{2,}$")
SECOND_LEVELS = {"co", "com", "org", "net", "gov", "edu", "ac", "mil", "gen",
                 "web", "info", "biz", "or", "ne"}


def is_registrable(domain: str) -> bool:
    labels = domain.split(".")
    return len(labels) == 2 or (len(labels) == 3 and labels[1] in SECOND_LEVELS)


def load_existing() -> set[str]:
    existing = set()
    for f in glob.glob(str(SONUCLAR / "*.csv")):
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
        except OSError:
            return None
    with ThreadPoolExecutor(max_workers=DNS_WORKERS) as ex:
        return [d for d in ex.map(check, domains) if d]


def slugify(cat):
    return re.sub(r"[^a-z0-9]+", "-", cat.lower().translate(
        str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU"))).strip("-")


def main():
    existing = load_existing()
    print(f"mevcut: {len(existing):,}")
    by_cat: dict[str, list[str]] = {}
    with zipfile.ZipFile(TRANCO_ZIP) as z:
        with z.open(z.namelist()[0]) as f:
            for line in io.TextIOWrapper(f, encoding="utf-8"):
                _, _, dom = line.strip().partition(",")
                d = dom.lower()
                if not d or d in existing or not DOMAIN_RE.match(d) or not is_registrable(d):
                    continue
                label = d.replace("-", "").replace(".", "")
                cat = None
                if d.endswith(".fm"):
                    cat = FM_CAT
                else:
                    for rx, c in RULES:
                        if rx.search(label):
                            cat = c
                            break
                if cat:
                    lst = by_cat.setdefault(cat, [])
                    if len(lst) < MAX_PER_CATEGORY * 2:
                        lst.append(d)
    total = 0
    for cat, doms in sorted(by_cat.items()):
        alive = dns_alive(doms)[:MAX_PER_CATEGORY]
        if not alive:
            continue
        out = SONUCLAR / f"bulk_en2_{slugify(cat)}.csv"
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["domain", "category", "language", "label_source"])
            for d in alive:
                w.writerow([d, cat, "", "heuristic_tranco"])
        total += len(alive)
        print(f"  {cat}: {len(doms)} aday -> {len(alive)} canli")
    print(f"Toplam: {total}")


if __name__ == "__main__":
    main()
