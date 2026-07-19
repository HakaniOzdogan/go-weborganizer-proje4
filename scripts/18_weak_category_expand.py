# -*- coding: utf-8 -*-
"""
Zayif-F1 kategori genisletmesi (2026-07-19 karari): hacim/F1 korelasyon
analizi gosterdi ki 500-800 domain "tatli nokta" — bunun altindaki
kategorilerde hacim gercek bir kaldirac, ustundekilerde (Kariyer,
E-ticaret, Otomotiv, Proxy/VPN, Phishing) DEGIL (bkz. proje hafizasi).//
Bu script SADECE hacim-kisitli 10 kategoriyi hedefler; Tranco top-1M
uzerinde taze anahtar kelime kaliplariyla (10_en_expand.py'nin devami,
farkli/daha spesifik kaliplar).

Cikti: sonuclar/bulk_weak_<slug>.csv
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
MAX_PER_CATEGORY = 400
DNS_WORKERS = 100

RULES = [
    (r"forum|community(?!ty)|discuss|network(?!ing)ing?|friends|meetup|circle", "Sosyal Ağ"),
    (r"opensource|devcommunity|coder|programmer|codelab|hackerspace|makerspace", "Geliştirici Araçları"),
    (r"warez|crack(?!er)|keygen|torrent|nulled|repack|piratebay|leech", "Korsan İçerik / Warez"),
    (r"streamtv|livetv|iptvplay|watchseries|watchmovies|streamhub|tvshows", "Video Streaming"),
    (r"saasplatform|saastool|b2bsoftware|erpsoftware|crmsoftware|hrsoftware|paas\b", "Yazılım / SaaS"),
    (r"anonymize|anonymous(?!ly)|incognito|privacyshield|maskip|hideip", "Anonimleştirici Araçlar"),
    (r"gadgetstore|techstore|electronicsstore|computershop|phoneshop|appliancestore", "Elektronik Alışveriş"),
    (r"webhost(?!ing101)|serverhost|cloudhost|dedicatedhosting|sharedhosting|vpshosting", "Hosting / Domain"),
    (r"personalblog|myblog|dailyblog|lifeblog|travelblog|foodblog|techblog|momblog", "Blog / Kişisel Yayıncılık"),
    (r"whitesupremac|racis|extremis|radicaliz|supremacist", "Nefret Söylemi"),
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
        except (OSError, UnicodeError, ValueError):
            return None
    with ThreadPoolExecutor(max_workers=DNS_WORKERS) as ex:
        return [d for d in ex.map(check, domains) if d]


def slugify(cat):
    return re.sub(r"[^a-z0-9]+", "-", cat.lower().translate(
        str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU"))).strip("-")


def main():
    existing = load_existing()
    print(f"mevcut: {len(existing):,}")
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
                        if len(lst) < MAX_PER_CATEGORY * 2:
                            lst.append(d)
                        break
    total = 0
    for cat, doms in sorted(by_cat.items()):
        alive = dns_alive(doms)[:MAX_PER_CATEGORY]
        if not alive:
            continue
        out = SONUCLAR / f"bulk_weak_{slugify(cat)}.csv"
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
