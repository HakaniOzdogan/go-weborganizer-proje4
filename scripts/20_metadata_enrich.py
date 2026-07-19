# -*- coding: utf-8 -*-
"""
Genel kategorizasyon icin yapisal meta veri zenginlestirmesi (2026-07-19,
kullanici talebi — "phishing'de WHOIS gibi ekstra parametrelerle skoru
yukselttik, genel modelde de benzer yontem yok mu?").

Kesif: Crawl4AI zaten og:type, twitter:card, keywords, author, og:site_name
gibi alanlari yakaliyor ama 03_crawl.py SADECE title+description'i
saklayip gerisini atiyor. Ornekler:
  - trendyol.com (E-ticaret): twitter:card="product"  <- sayfa kendi
    turunu ACIKCA beyan ediyor
  - hurriyet.com.tr (Genel Haber): keywords="haber, haberler, son dakika"
    <- kategori kendi kendini soyluyor

Bu WHOIS'ten FARKLI bir yontem: tam Playwright render'i gerektirmez,
sadece HTML <head>'i okumak yeterli (requests+BeautifulSoup, cok daha
hizli — domain basina ~1-2sn, WHOIS'e benzer olcek).

Cikti: model/data/domain_metadata.csv
  (domain, og_type, twitter_card, keywords, has_keywords, meta_signal_text)
meta_signal_text: modele DOGRUDAN metin olarak eklenecek ozet
  (XLM-R zaten bir metin modeli — ayri bir stacking modeli kurmaya
  gerek yok, bu alanlari text_content'in basina eklemek yeterli, bkz.
  01_prepare_data.py'deki kullanim).
"""
import csv
import glob
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests
from bs4 import BeautifulSoup

BASE = Path(__file__).resolve().parent.parent
SONUCLAR = BASE / "sonuclar"
DATA = BASE / "model" / "data"
OUT = DATA / "domain_metadata.csv"

WORKERS = 60
TIMEOUT = 6
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) MetaEnrich/1.0"}


def load_domains() -> list[str]:
    domains = set()
    for f in glob.glob(str(SONUCLAR / "*.csv")):
        with open(f, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                d = (row.get("domain") or "").strip().lower()
                if d.startswith("www."):
                    d = d[4:]
                if d:
                    domains.add(d)
    return sorted(domains)


def fetch_meta(domain: str) -> dict | None:
    for url in (f"https://{domain}", f"https://www.{domain}"):
        try:
            r = requests.get(url, headers=HEADERS, timeout=TIMEOUT, stream=True)
            # Sadece <head> icin ilk ~50KB yeterli — tam sayfayi indirmeye gerek yok
            chunk = next(r.iter_content(50_000, decode_unicode=False), b"")
            html = chunk.decode(r.encoding or "utf-8", errors="ignore")
            soup = BeautifulSoup(html, "html.parser")

            def get_meta(name=None, prop=None):
                tag = soup.find("meta", attrs={"name": name}) if name else \
                      soup.find("meta", attrs={"property": prop})
                return (tag.get("content") or "").strip() if tag else ""

            og_type = get_meta(prop="og:type")
            og_site = get_meta(prop="og:site_name")
            tw_card = get_meta(name="twitter:card")
            keywords = get_meta(name="keywords")
            author = get_meta(name="author")
            return {
                "domain": domain, "og_type": og_type, "og_site_name": og_site,
                "twitter_card": tw_card, "keywords": keywords[:200], "author": author[:100],
            }
        except Exception:
            continue
    return None


def main():
    domains = load_domains()
    print(f"Toplam domain: {len(domains):,}")

    results = []
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = {ex.submit(fetch_meta, d): d for d in domains}
        for i, fut in enumerate(as_completed(futs), 1):
            r = fut.result()
            if r:
                results.append(r)
            if i % 1000 == 0:
                print(f"  {i}/{len(domains)}  (basarili: {len(results)})")

    print(f"\nToplam basarili: {len(results)}/{len(domains)}")
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["domain", "og_type", "og_site_name",
                                         "twitter_card", "keywords", "author"])
        w.writeheader()
        w.writerows(results)
    print(f"Yazildi: {OUT}")


if __name__ == "__main__":
    main()
