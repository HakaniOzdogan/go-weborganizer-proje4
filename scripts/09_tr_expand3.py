# -*- coding: utf-8 -*-
"""
Adim (ek-4) — TR genisletme 3. gecis: kalan TR acikli kategorilere
son damar kaliplari. 07/08 ile ayni altyapi, sadece kurallar farkli.

Cikti: sonuclar/bulk_tr4_<slug>.csv (label_source=heuristic_tr)
"""
import csv
import glob
import re
import socket
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data" / "tr-domains"
SONUCLAR = BASE / "sonuclar"

LOCAL_LISTS = ["com.tr.txt", "net.tr.txt", "web.tr.txt", "gen.tr.txt",
               "info.tr.txt", "tv.tr.txt", "org.tr.txt"]
MAX_PER_CATEGORY = 320
DNS_WORKERS = 100

KEYWORD_RULES: list[tuple[str, str]] = [
    # fitness spor'dan ONCE (yoksa "sporsalonu" Spor Haberleri'ne kacar)
    (r"sporsalon|sporcenter|sportcenter|fitness|pilates|kondisyon|jimnastik|karate|taekwondo|\bboks|dovussanat|vucutgelistirme|sporakademi", "Fitness / Spor Salonu"),
    (r"\bspor|futbol|basketbol|voleybol|atletizm|gures", "Spor Haberleri"),
    (r"kulub|kulup|toplulugu", "Topluluk Platformları"),
    (r"tarif|mutfagi|mutfak", "Beslenme / Diyet"),
    (r"tercume|ceviri|mutercim", "Dil Öğrenme"),
    (r"iktisat|doviz|altinfiyat|piyasa|enflasyon", "Ekonomi Haberleri"),
    (r"risale|medrese|kurankursu|ilahiyatci|iman\b|hidayet|islamiyet", "Din / Maneviyat"),
    (r"hurda|cikma(parca)?|eskimoto", "İkinci El Pazaryeri"),
    (r"kursu\b|akademisi\b|egitimi\b|sertifika", "Online Eğitim"),
    (r"\bwiki|rehberi\b|ansiklopedisi|kilavuz", "Kütüphane / Referans"),
    (r"produksiyon|yapimcilik|filmyapim|yapimevi|senaryo", "Sinema / TV"),
    (r"\bepin|itemsatis|oyunhile|oyunkod", "Oyun (Gaming)"),
    (r"cicek|hediye|hediyelik", "E-ticaret (Genel)"),
    (r"internethizmet|internetservis|\bisp\b|fibernet", "Hosting / Domain"),
    (r"katilimbankasi|finanskurum|odemesistem|\bpos\b|sanalpos", "Bankacılık"),
    (r"tufekci|fisekcilik|avmalzemeleri|silahsan", "Silah"),
    (r"savunmasistem|defenceturk|harp\b|askerlik", "Askeri / Savunma"),
    (r"plakci|korosu|sazevi|muzikaletisatis|muzikmarketi", "Müzik"),
    (r"firsatlari|kampanyalari|indirimleri", "Kupon / İndirim Siteleri"),
]

COMPILED = [(re.compile(pat, re.IGNORECASE), cat) for pat, cat in KEYWORD_RULES]
DOMAIN_RE = re.compile(r"^[a-z0-9.-]+\.[a-z.]{2,}$")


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


def classify(domain: str) -> str | None:
    label = domain.replace("-", "").replace(".", "")
    for pattern, category in COMPILED:
        if pattern.search(label) or pattern.search(domain):
            return category
    return None


def dns_alive(domains: list[str]) -> list[str]:
    def check(d):
        try:
            socket.getaddrinfo(d, 443, proto=socket.IPPROTO_TCP)
            return d
        except OSError:
            return None
    with ThreadPoolExecutor(max_workers=DNS_WORKERS) as ex:
        return [d for d in ex.map(check, domains) if d]


def slugify(cat: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", cat.lower().translate(
        str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU"))).strip("-")


def main():
    print("Mevcut domainler yukleniyor...")
    existing = load_existing()
    print(f"  mevcut: {len(existing):,}")

    pool = []
    for name in LOCAL_LISTS:
        p = DATA / name
        if p.exists():
            pool.extend(l.strip().lower() for l in
                        p.read_text(encoding="utf-8", errors="ignore").splitlines() if l.strip())
    pool = sorted(set(d for d in pool if DOMAIN_RE.match(d) and d not in existing))
    print(f"Aday havuzu: {len(pool):,}")

    by_category: dict[str, list[str]] = {}
    for d in pool:
        cat = classify(d)
        if cat:
            by_category.setdefault(cat, []).append(d)

    total = 0
    for cat, doms in sorted(by_category.items()):
        doms = doms[: MAX_PER_CATEGORY * 2]
        alive = dns_alive(doms)[:MAX_PER_CATEGORY]
        if not alive:
            continue
        out = SONUCLAR / f"bulk_tr4_{slugify(cat)}.csv"
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["domain", "category", "language", "label_source"])
            for d in alive:
                w.writerow([d, cat, "tr", "heuristic_tr"])
        total += len(alive)
        print(f"  {cat}: {len(doms)} aday -> {len(alive)} canli")
    print(f"\nToplam: {total:,} TR domain")


if __name__ == "__main__":
    main()
