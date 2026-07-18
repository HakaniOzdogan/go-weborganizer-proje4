# -*- coding: utf-8 -*-
"""
Phishing tespiti — adim 1: taze veri.

Mevcut 800 phishing domaini UT1 blacklist'inden geliyor ve bu liste bayat —
phishing domainleri genelde saatler/gunler icinde kapatiliyor, DNS canli
kontrolunden gecenlerin bir kismi parked/redirect sayfasi (etiket gurultusu).
OpenPhish'in ucretsiz feed'i (~500 URL, surekli guncellenir) taze bir
capraz kaynak saglar. PhishTank artik anonim erisim icin API key istiyor
(2026-07-18 denendi, 404) -> atlandi.

Cikti: sonuclar/openphish_phishing.csv (domain,category,language,label_source)
"""
import csv
import socket
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

import requests

BASE = Path(__file__).resolve().parent.parent
SONUCLAR = BASE / "sonuclar"
OPENPHISH_URL = "https://openphish.com/feed.txt"


def is_registrable(domain: str) -> bool:
    labels = domain.split(".")
    second = {"co", "com", "org", "net", "gov", "edu", "ac", "mil", "gen",
              "web", "info", "biz", "or", "ne"}
    return len(labels) == 2 or (len(labels) == 3 and labels[1] in second)


def dns_alive(domains: list[str]) -> list[str]:
    def check(d):
        try:
            socket.getaddrinfo(d, 443, proto=socket.IPPROTO_TCP)
            return d
        except OSError:
            return None
    with ThreadPoolExecutor(max_workers=80) as ex:
        return [d for d in ex.map(check, domains) if d]


def main():
    print("OpenPhish feed indiriliyor...")
    r = requests.get(OPENPHISH_URL, timeout=30, headers={"User-Agent": "research/1.0"})
    r.raise_for_status()
    urls = [u.strip() for u in r.text.splitlines() if u.strip()]
    print(f"  {len(urls)} URL")

    domains = set()
    for u in urls:
        try:
            host = urlparse(u).hostname
        except ValueError:
            continue
        if not host:
            continue
        host = host.lower()
        if host.startswith("www."):
            host = host[4:]
        domains.add(host)
    print(f"  {len(domains)} benzersiz host")

    # Cok seviyeli alt-domainler (or. accounts.verify.example.com) genelde
    # kendi basina anlamli degil -> registrable domain'e indir, ama bariz
    # PHISHING sinyali tasiyan alt-domain etiketlerini (login, secure, verify)
    # olduklari gibi de tut (bunlar aslinda en degerli ornekler).
    keep = set()
    for d in domains:
        keep.add(d)
        labels = d.split(".")
        if len(labels) > 2 and not is_registrable(".".join(labels[-2:])):
            pass  # ikinci seviye TLD (co.uk vb) olabilir, dokunma
        elif len(labels) > 2:
            root = ".".join(labels[-2:])
            keep.add(root)

    print("DNS canlilik kontrolu...")
    alive = dns_alive(sorted(keep))
    print(f"  {len(alive)}/{len(keep)} canli")

    out = SONUCLAR / "openphish_phishing.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["domain", "category", "language", "label_source"])
        for d in alive:
            w.writerow([d, "Phishing", "", "openphish"])
    print(f"Yazildi: {out} ({len(alive)} domain)")


if __name__ == "__main__":
    main()
