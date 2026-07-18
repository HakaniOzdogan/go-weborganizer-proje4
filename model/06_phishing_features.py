# -*- coding: utf-8 -*-
"""
Phishing tespiti — adim 2: URL-sozluksel ozellik cikarici.

Neden ayri bir model: 2026-07-15 degerlendirmesinde XLM-R (metin-icerik
modeli) Phishing'de F1 0.05'e coktu (baseline TF-IDF 0.47 idi) — cunku
phishing sayfalari taklit ettikleri gercek siteyle AYNI metni tasiyor,
XLM-R semantik olarak "dogru" ama guvenlik acisindan yanlis kategoriye
(Kumar/Bahis, Kariyer/Is Bulma) yonleniyor (bkz. output/proje_raporu_final.png
"Kritik Bulgular"). Cozum: sayfa ICERIGINE degil, DOMAIN ADININ KENDISINE
bakan ayri, hafif bir siniflandirici — crawl gerektirmez, mevcut CSV'lerden
dogrudan calisir.

Ozellikler (hepsi sadece domain string'inden, ag erisimi gerekmez):
  - uzunluk, nokta/tire sayisi, rakam orani, entropi
  - supheli TLD (.tk/.xyz/.top/.click/... — ucretsiz/kolay kayit)
  - punycode (xn--) / IP-benzeri etiket
  - giris/guvenlik anahtar kelimeleri (EN+TR: login, verify, secure,
    account, giris, dogrula, hesap, guvenlik, sifre...)
  - marka benzerligi: Tranco top-500 markaya en yakin Levenshtein mesafesi
    (typosquat sinyali: "gara nti-giris.xyz" gibi neredeyse-ayni-ama-degil)

Cikti: model/data/phishing_features.csv
"""
import csv
import glob
import math
import re
import sys
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
SONUCLAR = BASE / "sonuclar"
DATA = BASE / "model" / "data"
TRANCO_ZIP = BASE / "data" / "tranco" / "top-1m.csv.zip"

sys.path.insert(0, str(BASE / "scripts"))
from taxonomy import priority  # noqa: E402 — dedupe'ta 02_merge_dedupe.py ile AYNI oncelik kurali

SUSPICIOUS_TLDS = {
    "tk", "ml", "ga", "cf", "gq", "xyz", "top", "click", "link", "loan",
    "work", "party", "review", "download", "racing", "win", "bid", "men",
    "date", "stream", "accountant", "science", "faith", "cricket", "trade",
}

# 2026-07-18 kesfi: phishing setinde %31.1 (digerlerinde %0.02) —
# saldirganlar ucretsiz hosting/PaaS alt-domainlerini yogun kullaniyor
# (kendi domain kaydi + WHOIS izi birakmamak icin). Tek basina cok guclu.
FREE_HOSTING_PLATFORMS = (
    "000webhostapp.com", "000webhost.com", "weebly.com", "weeblysite.com",
    "pages.dev", "workers.dev", "github.io", "netlify.app", "vercel.app",
    "glitch.me", "firebaseapp.com", "web.app", "herokuapp.com", "repl.co",
    "blogspot.com", "wixsite.com", "sites.google.com", "godaddysites.com",
    "yolasite.com", "webflow.io",
)

KEYWORDS = [
    "login", "signin", "secure", "verify", "verification", "account",
    "update", "confirm", "wallet", "support", "billing", "webscr", "cmd",
    "giris", "dogrula", "hesap", "guvenlik", "sifre", "onay", "destek",
    "odeme", "kimlik", "banka", "kart",
]

WORD_RE = re.compile(r"[a-z0-9]+")


def entropy(s: str) -> float:
    if not s:
        return 0.0
    from collections import Counter
    counts = Counter(s)
    n = len(s)
    return -sum((c / n) * math.log2(c / n) for c in counts.values())


def levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
        prev = cur
    return prev[-1]


def load_top_brands(n: int = 500) -> list[str]:
    """Tranco top-N'den ikinci-seviye etiketleri (marka adaylari) cikar."""
    brands = []
    with zipfile.ZipFile(TRANCO_ZIP) as z:
        with z.open(z.namelist()[0]) as f:
            for i, line in enumerate(f):
                if i >= n:
                    break
                _, _, dom = line.decode("utf-8").strip().partition(",")
                label = dom.split(".")[0]
                if len(label) >= 4:  # cok kisa etiketler (a.co gibi) yanlis pozitif uretir
                    brands.append(label)
    return brands


def registrable_label(domain: str) -> str:
    """example.com -> example ; sub.example.co.uk -> example"""
    labels = domain.split(".")
    second = {"co", "com", "org", "net", "gov", "edu", "ac", "mil", "gen",
              "web", "info", "biz", "or", "ne"}
    if len(labels) >= 3 and labels[-2] in second:
        return labels[-3]
    if len(labels) >= 2:
        return labels[-2]
    return labels[0]


def features_for(domain: str, brands: list[str]) -> dict:
    label = registrable_label(domain)
    tld = domain.split(".")[-1]
    words = WORD_RE.findall(domain)
    n_digits = sum(c.isdigit() for c in domain)

    # brand-benzerligi: label'a en yakin markaya Levenshtein mesafesi
    # (aciklama: label markanin BIREBIR AYNISI ise typosquat degil, gercek
    # site olabilir -> mesafe 0 ozel olarak 99 ile isaretlenir, "cok yakin
    # ama tam degil" (1-2) as?l typosquat sinyalidir)
    best_dist = 99
    if 4 <= len(label) <= 20:
        for b in brands:
            if abs(len(b) - len(label)) > 3:
                continue
            d = levenshtein(label, b)
            if d < best_dist and b != label:
                best_dist = d
    near_brand = 1 if best_dist <= 2 else 0

    text_l = domain.lower()
    kw_hits = sum(1 for k in KEYWORDS if k in text_l)
    is_free_hosting = 1 if any(
        text_l.endswith(fh) or f".{fh}" in text_l for fh in FREE_HOSTING_PLATFORMS
    ) else 0

    return {
        "len_domain": len(domain),
        "len_label": len(label),
        "n_dots": domain.count("."),
        "n_hyphens": domain.count("-"),
        "n_digits": n_digits,
        "digit_ratio": n_digits / max(len(domain), 1),
        "entropy": round(entropy(domain), 3),
        "n_words": len(words),
        "suspicious_tld": 1 if tld in SUSPICIOUS_TLDS else 0,
        "is_punycode": 1 if "xn--" in domain else 0,
        "keyword_hits": kw_hits,
        "has_keyword": 1 if kw_hits > 0 else 0,
        "brand_min_dist": best_dist,
        "near_brand_typosquat": near_brand,
        "starts_with_digit": 1 if domain[:1].isdigit() else 0,
        "subdomain_depth": max(domain.count(".") - 1, 0),
        "is_free_hosting": is_free_hosting,
    }


def load_all() -> list[dict]:
    rows = []
    for f in glob.glob(str(SONUCLAR / "*.csv")):
        with open(f, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                d = (row.get("domain") or "").strip().lower()
                c = (row.get("category") or "").strip()
                if d and c:
                    rows.append({"domain": d, "category": c,
                                "label_source": (row.get("label_source") or "").strip()})
    return rows


def main():
    print("Marka listesi yukleniyor (Tranco top-500)...")
    brands = load_top_brands(500)
    print(f"  {len(brands)} marka")

    print("Tum domainler okunuyor...")
    rows = load_all()
    # Ayni domain birden fazla dosyada farkli kategoriyle gecebilir (ör. bir
    # domain once yanlislikla "Kariyer/Is Bulma" toplanmis, sonra elle
    # dogrulanip manuel_phishing_dogrulama.csv'de "Phishing" olarak
    # duzeltilmis). Naif "ilk gorulen kazanir" glob sirasina (alfabetik)
    # bagli oldugu icin yanlis sonuc verebilir — 02_merge_dedupe.py'deki
    # AYNI oncelik kuralini (Grup I/Phishing her zaman kazanir) kullaniyoruz.
    by_domain: dict[str, list[dict]] = {}
    for r in rows:
        by_domain.setdefault(r["domain"], []).append(r)
    uniq = []
    for domain, cands in by_domain.items():
        if len(cands) == 1:
            uniq.append(cands[0])
            continue
        # Elle dogrulanan kayit, ayni oncelik seviyesinde bile (or. Grup I
        # ici Proxy/VPN vs Phishing catismasi) HER ZAMAN kazanir — bu bir
        # insanin domaine bakip verdigi kesin karar, sezgisel toplamadan
        # daha guvenilir.
        manual = [c for c in cands if c.get("label_source") == "manuel_dogrulama"]
        if manual:
            uniq.append(manual[0])
            continue
        best_p = max(priority(c["category"]) for c in cands)
        winner = next(c for c in cands if priority(c["category"]) == best_p)
        uniq.append(winner)
    print(f"  {len(uniq)} benzersiz domain")

    n_phish = sum(1 for r in uniq if r["category"] == "Phishing")
    print(f"  Phishing pozitif: {n_phish}")

    out = DATA / "phishing_features.csv"
    fieldnames = None
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = None
        for i, r in enumerate(uniq):
            feats = features_for(r["domain"], brands)
            feats["domain"] = r["domain"]
            feats["is_phishing"] = 1 if r["category"] == "Phishing" else 0
            if writer is None:
                fieldnames = list(feats.keys())
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
            writer.writerow(feats)
            if (i + 1) % 5000 == 0:
                print(f"  {i+1}/{len(uniq)}")
    print(f"Yazildi: {out}")


if __name__ == "__main__":
    main()
