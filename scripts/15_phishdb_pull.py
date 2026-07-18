# -*- coding: utf-8 -*-
"""
Phishing tespiti — 1. kademe (3/3, devam): mitchellkrogza/Phishing.Database.

391k+ "su an aktif" phishing domaini iceren, surekli guncellenen bir
agregator repo (OpenPhish, PhishTank, URLhaus, Google Safe Browsing gibi
kaynaklari birlestiriyor). Tamamini almak sinif dengesini asiri bozar
(391k pozitif vs 36k'lik mevcut tum veri setimiz) -> rastgele bir
orneklem alinir, DNS canlilik kontrolunden gecirilir.

Not: cok sayida kayit ucretsiz hosting alt-domaini (000webhostapp.com,
weeblysite.com, pages.dev, workers.dev) — bu kendisi zaten guclu bir
phishing sinyali, ozellik cikariminda ayri bir "free_hosting_platform"
bayragi eklemeyi degerli kilar (bkz. 16_phishing_train_v2.py).

Cikti: sonuclar/phishdb_phishing.csv (domain,category,language,label_source)
"""
import csv
import random
import socket
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

BASE = Path(__file__).resolve().parent.parent
SONUCLAR = BASE / "sonuclar"
SRC = "https://raw.githubusercontent.com/mitchellkrogza/Phishing.Database/master/phishing-domains-ACTIVE.txt"
SAMPLE_SIZE = 8000
DNS_WORKERS = 150


def dns_alive(domains: list[str]) -> list[str]:
    def check(d):
        try:
            socket.getaddrinfo(d, 443, proto=socket.IPPROTO_TCP)
            return d
        except (OSError, UnicodeError, ValueError):
            return None
    with ThreadPoolExecutor(max_workers=DNS_WORKERS) as ex:
        return [d for d in ex.map(check, domains) if d]


def main():
    print("Phishing.Database indiriliyor...")
    r = requests.get(SRC, timeout=60, headers={"User-Agent": "research/1.0"})
    r.raise_for_status()
    lines = [l.strip().lower() for l in r.text.splitlines() if l.strip() and not l.startswith("#")]
    print(f"  {len(lines):,} toplam domain")

    random.seed(42)
    sample = random.sample(lines, min(SAMPLE_SIZE, len(lines)))
    print(f"  {len(sample)} rastgele ornek secildi, DNS kontrolu basliyor...")

    alive = dns_alive(sample)
    print(f"  {len(alive)}/{len(sample)} canli")

    out = SONUCLAR / "phishdb_phishing.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["domain", "category", "language", "label_source"])
        for d in alive:
            w.writerow([d, "Phishing", "", "phishing_database"])
    print(f"Yazildi: {out}")


if __name__ == "__main__":
    main()
