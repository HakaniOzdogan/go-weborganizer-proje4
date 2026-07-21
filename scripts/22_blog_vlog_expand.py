# -*- coding: utf-8 -*-
"""
"Blog / Kisisel Yayincilik" veri kapsamini vlog/kisisel video kanallarini
da icerecek sekilde genisletir (2026-07-21, kullanici talebi) — YENI
kategori ACILMADI, sadece bu mevcut kategoriye ait domain havuzu
buyutuluyor ki egitim verisi vlog-tarzi siteleri de gorsun.

19/21_*.py ile ayni yontem: Tranco domain adi TR+EN anahtar-kelime
regex eslesmesi + DNS canlilik kontrolu.

Cikti: sonuclar/bulk_vlog_blog-kisisel-yayincilik.csv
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
MAX_DOMAINS = 400
DNS_WORKERS = 100
CATEGORY = "Blog / Kişisel Yayıncılık"

PATTERN = re.compile(
    r"vlog|vlogger|vlogging|dailyvlog|travelvlog|lifevlog|myvlog|"
    r"kisiselblog|vlogcu|blogumsu|gunlugum",
    re.I,
)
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


def main():
    existing = load_existing()
    print(f"mevcut havuz: {len(existing):,}")
    candidates = []
    with zipfile.ZipFile(TRANCO_ZIP) as z:
        with z.open(z.namelist()[0]) as f:
            for line in io.TextIOWrapper(f, encoding="utf-8"):
                _, _, dom = line.strip().partition(",")
                d = dom.lower()
                if not d or d in existing or not DOMAIN_RE.match(d) or not is_registrable(d):
                    continue
                label = d.replace("-", "").replace(".", "")
                if PATTERN.search(label):
                    candidates.append(d)
                    if len(candidates) >= MAX_DOMAINS * 3:
                        break
    print(f"aday: {len(candidates)}, DNS kontrolu...")
    alive = dns_alive(candidates)[:MAX_DOMAINS]
    if not alive:
        print("UYARI: canli domain bulunamadi")
        return
    out = SONUCLAR / "bulk_vlog_blog-kisisel-yayincilik.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["domain", "category", "language", "label_source"])
        for d in alive:
            w.writerow([d, CATEGORY, "", "heuristic_tranco"])
    print(f"-> {len(alive)} canli -> {out.name}")


if __name__ == "__main__":
    main()
