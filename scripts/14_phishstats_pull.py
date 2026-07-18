# -*- coding: utf-8 -*-
"""
Phishing tespiti — 1. kademe (3/3): PhishStats'tan zengin veri cekimi.

PhishStats API'si (anahtar gerektirmiyor) OpenPhish'in aksine domain
basina ZATEN HESAPLANMIS domain yasi (domain_registered_n_days_ago) ve
SSL bilgisi de veriyor — kendi WHOIS turumuza ek, ucretsiz bir dogrulama
kaynagi. Sayfalama ile (_p parametresi) coklu sayfa cekilir.

Cikti:
  sonuclar/phishstats_phishing.csv        (domain,category,language,label_source)
  model/data/phishstats_domain_age.csv    (domain, domain_age_days_reported)
"""
import csv
import time
from pathlib import Path
from urllib.parse import urlparse

import requests

BASE = Path(__file__).resolve().parent.parent
SONUCLAR = BASE / "sonuclar"
DATA = BASE / "model" / "data"
API = "https://api.phishstats.info/api/phishing"
N_PAGES = 60  # ~6000 kayit (siteye asiri yuk bindirmemek icin makul bir tavan)


def main():
    domains: dict[str, int | None] = {}
    print(f"PhishStats'tan {N_PAGES} sayfa cekiliyor...")
    for p in range(N_PAGES):
        try:
            r = requests.get(API, params={"_p": p, "_size": 100}, timeout=20,
                             headers={"User-Agent": "research/1.0"})
            r.raise_for_status()
            rows = r.json()
        except Exception as e:
            print(f"  sayfa {p}: HATA {e} — atlaniyor")
            continue
        if not rows:
            print(f"  sayfa {p}: bos, durduruluyor")
            break
        for row in rows:
            d = (row.get("domain") or "").strip().lower()
            if not d:
                continue
            age = row.get("domain_registered_n_days_ago")
            try:
                age = int(age) if age not in (None, "", "N/A") else None
            except (TypeError, ValueError):
                age = None
            if d not in domains or (age is not None and domains[d] is None):
                domains[d] = age
        if (p + 1) % 10 == 0:
            print(f"  {p+1}/{N_PAGES} sayfa, {len(domains)} benzersiz domain")
        time.sleep(0.15)  # nazik olmak icin kucuk gecikme

    print(f"\nToplam benzersiz domain: {len(domains)}")
    n_with_age = sum(1 for v in domains.values() if v is not None)
    print(f"Domain yasi bilinen: {n_with_age}")

    out1 = SONUCLAR / "phishstats_phishing.csv"
    with open(out1, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["domain", "category", "language", "label_source"])
        for d in domains:
            w.writerow([d, "Phishing", "", "phishstats"])
    print(f"Yazildi: {out1}")

    out2 = DATA / "phishstats_domain_age.csv"
    with open(out2, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["domain", "domain_age_days_reported"])
        for d, age in domains.items():
            if age is not None:
                w.writerow([d, age])
    print(f"Yazildi: {out2}")


if __name__ == "__main__":
    main()
