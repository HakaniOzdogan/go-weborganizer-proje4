# -*- coding: utf-8 -*-
"""
Phishing tespiti — 1. kademe: ag-sinyalli ozellikler (WHOIS domain yasi,
TLS sertifika yasi). Sozluksel ozellikler (06_phishing_features.py) tek
basina F1 0.24'te kaldi cunku domain STRING'i phishing'i guclu ayirt
etmiyor. Sektorde en guclu tekil sinyal domain yasi (phishing domainleri
saldiridan gunler once kayit edilir); bunu dogrulamak icin ornek kontrol:
pl-837224.click (bilinen phishing) 2026-03-08 kayitli, google.com 1997.

Olcek karari: TUM 37k domain'e WHOIS cekmek ~12 saat surer ve rate-limit
riski tasir. Bunun yerine HEDEFLI bir alt kume secilir:
  - Phishing pozitiflerinin TAMAMI (~1049)
  - En cok yanlis-pozitif urettigimiz "karistirici" kategorilerden agirlikli
    negatif ornek (Kumar/Bahis, Yetiskin Icerik, E-ticaret, Oyun, Kariyer —
    bkz. model/phishing_degerlendirme.txt yanlis-pozitif analizi)
  - Genel dagilim icin kalan kategorilerden rastgele bir taban

Cikti: model/data/phishing_network_features.csv
       (domain, is_phishing, domain_age_days, cert_age_days, whois_ok, cert_ok)
"""
import csv
import glob
import random
import socket
import ssl
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import whois
from cryptography import x509
from cryptography.hazmat.backends import default_backend

BASE = Path(__file__).resolve().parent.parent
SONUCLAR = BASE / "sonuclar"
DATA = BASE / "model" / "data"
OUT = DATA / "phishing_network_features.csv"

CONFUSABLE = {"Kumar / Bahis", "Yetişkin İçerik", "E-ticaret (Genel)",
              "Oyun (Gaming)", "Kariyer / İş Bulma"}
N_CONFUSABLE = 3000
N_BASELINE = 1500
WHOIS_WORKERS = 12
CERT_WORKERS = 40
TIMEOUT = 6
NOW = datetime.now(timezone.utc)


def load_all() -> dict[str, str]:
    """domain -> category (ilk goruldugu)."""
    cat_of = {}
    for f in glob.glob(str(SONUCLAR / "*.csv")):
        with open(f, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                d = (row.get("domain") or "").strip().lower()
                c = (row.get("category") or "").strip()
                if d and c and d not in cat_of:
                    cat_of[d] = c
    return cat_of


def select_domains(cat_of: dict[str, str]) -> list[tuple[str, int]]:
    """[(domain, is_phishing)] hedefli ornekleme."""
    random.seed(42)
    phishing = [d for d, c in cat_of.items() if c == "Phishing"]
    confusable = [d for d, c in cat_of.items() if c in CONFUSABLE]
    other = [d for d, c in cat_of.items() if c not in CONFUSABLE and c != "Phishing"]

    conf_sample = random.sample(confusable, min(N_CONFUSABLE, len(confusable)))
    base_sample = random.sample(other, min(N_BASELINE, len(other)))

    rows = [(d, 1) for d in phishing] + [(d, 0) for d in conf_sample] + [(d, 0) for d in base_sample]
    random.shuffle(rows)
    return rows


def get_domain_age_days(domain: str) -> float | None:
    try:
        w = whois.whois(domain)
        cd = w.creation_date
        if isinstance(cd, list):
            cd = cd[0] if cd else None
        if cd is None:
            return None
        if cd.tzinfo is None:
            cd = cd.replace(tzinfo=timezone.utc)
        return (NOW - cd).days
    except Exception:
        return None


def get_cert_age_days(domain: str) -> float | None:
    try:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        with socket.create_connection((domain, 443), timeout=TIMEOUT) as sock:
            with ctx.wrap_socket(sock, server_hostname=domain) as ssock:
                der = ssock.getpeercert(binary_form=True)
        cert = x509.load_der_x509_certificate(der, default_backend())
        nb = cert.not_valid_before_utc
        return (NOW - nb).days
    except Exception:
        return None


def main():
    print("Domain->kategori haritasi yukleniyor...")
    cat_of = load_all()
    rows = select_domains(cat_of)
    n_phish = sum(1 for _, y in rows if y == 1)
    print(f"Secilen: {len(rows)} domain ({n_phish} phishing, {len(rows)-n_phish} negatif)")

    print(f"\nWHOIS sorgulari basliyor ({WHOIS_WORKERS} paralel, tahmini "
          f"{len(rows)/WHOIS_WORKERS*1.1/60:.0f} dk)...")
    domains = [d for d, _ in rows]
    whois_ages: dict[str, float | None] = {}
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=WHOIS_WORKERS) as ex:
        futs = {ex.submit(get_domain_age_days, d): d for d in domains}
        for i, fut in enumerate(as_completed(futs), 1):
            d = futs[fut]
            whois_ages[d] = fut.result()
            if i % 200 == 0:
                elapsed = time.time() - t0
                print(f"  {i}/{len(domains)}  ({elapsed:.0f}s, ~{elapsed/i*(len(domains)-i):.0f}s kaldi)")
    n_ok = sum(1 for v in whois_ages.values() if v is not None)
    print(f"WHOIS tamam: {n_ok}/{len(domains)} basarili ({time.time()-t0:.0f}s)")

    print(f"\nTLS sertifika sorgulari basliyor ({CERT_WORKERS} paralel)...")
    cert_ages: dict[str, float | None] = {}
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=CERT_WORKERS) as ex:
        futs = {ex.submit(get_cert_age_days, d): d for d in domains}
        for i, fut in enumerate(as_completed(futs), 1):
            d = futs[fut]
            cert_ages[d] = fut.result()
            if i % 500 == 0:
                print(f"  {i}/{len(domains)}")
    n_ok_cert = sum(1 for v in cert_ages.values() if v is not None)
    print(f"TLS tamam: {n_ok_cert}/{len(domains)} basarili ({time.time()-t0:.0f}s)")

    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["domain", "is_phishing", "domain_age_days", "cert_age_days", "whois_ok", "cert_ok"])
        for d, y in rows:
            da = whois_ages.get(d)
            ca = cert_ages.get(d)
            w.writerow([d, y, da if da is not None else "", ca if ca is not None else "",
                       1 if da is not None else 0, 1 if ca is not None else 0])
    print(f"\nYazildi: {OUT}")


if __name__ == "__main__":
    main()
