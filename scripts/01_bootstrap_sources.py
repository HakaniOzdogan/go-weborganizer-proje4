# -*- coding: utf-8 -*-
"""
Adim 2 — Hazir kaynak bootstrap:
UT1 Blacklist (dsi.ut-capitole.fr) kategorilerini indirir, Tranco top-1M ile
kesistirip populer domainleri onceliklendirerek kategori basina ornekler alir.

Cikti: sonuclar/bootstrap_[kategori-slug].csv  (domain,category,language,label_source)

Kullanim:
    python scripts/01_bootstrap_sources.py            # tum eslenmis kategoriler
    python scripts/01_bootstrap_sources.py adult vpn  # sadece secilen UT1 kategorileri
"""
import csv
import io
import random
import re
import sys
import tarfile
import zipfile
from pathlib import Path

import requests

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data"
SONUCLAR = BASE / "sonuclar"

UT1_URL = "https://dsi.ut-capitole.fr/blacklists/download/{cat}.tar.gz"
TRANCO_URL = "https://tranco-list.eu/top-1m.csv.zip"

# Kategori basina hedef ornek sayisi (15k toplam hedefi icin buyutuldu — pool
# kucukse sample_category zaten mevcut olani dondurur, hata vermez)
TARGET_PER_CATEGORY = 350
# Hedefin ne kadari Tranco-populer domainlerden secilir (kalan rastgele)
TRANCO_SHARE = 280

# Havuzu cok buyuk olan kategoriler icin ozel (daha yuksek) hedef —
# UT1 pool boyutlari: adult 4.5M, phishing 239K, proxy 109K, jobsearch 60K,
# shopping 37K, games 33K, gambling 32K — bu kategorilerde 350 sinira gerek yok
BIG_POOL_TARGET = {
    "adult": 2500, "gambling": 1800, "phishing": 800, "proxy": 1500,
    "vpn": 1500, "jobsearch": 1200, "shopping": 1800, "games": 1500,
}

# Bu kategorilerde populerlik onceligi TERS calisir: listedeki populer domainler
# genelde hack'lenmis mesru siteler / paylasimli platformlardir (or. telegra.ph,
# bet365.com UT1 phishing listesinde). Tranco top-100k'dakiler DISLANIR,
# kalandan rastgele orneklenir.
ADVERSE_CATEGORIES = {"Phishing", "Malware / Zararlı Yazılım"}
ADVERSE_TRANCO_CUTOFF = 100_000

# UT1 kategorisi -> bizim taksonomideki kategori adi (01-taksonomi.md ile birebir)
# Sadece guvenle eslesenler var; belirsizler (sports, audio-video vb.) bilerek yok —
# onlar Adim 3'te LLM/WebSearch ile toplanacak.
UT1_MAPPING = {
    "adult":           "Yetişkin İçerik",
    "gambling":        "Kumar / Bahis",
    "dating":          "Arkadaşlık / Flört",
    "phishing":        "Phishing",
    # NOT: UT1 "malware" arsivi phishing listesinin birebir kopyasi cikti (dogrulandi:
    # 150/150 ayni domain) -> malware icin URLhaus (abuse.ch) kullaniliyor, asagida.
    # NOT: UT1 "violence" da "agressif"in kopyasi -> Siddet Icerigi Adim 3'te WebSearch ile.
    "warez":           "Korsan İçerik / Warez",
    "drogue":          "Uyuşturucu",           # UT1'de drugs kategorisinin adi "drogue"
    "agressif":        "Nefret Söylemi",
    "proxy":           "Proxy / VPN",
    "vpn":             "Proxy / VPN",
    # NOT: "doh" kaynagi cikarildi — DoH uc noktalari web sitesi degil DNS sunucusu,
    # pilotta 1/7 basari verdi. Anonimlestirici Araclar WebSearch ile toplanacak.
    "bank":            "Bankacılık",
    "bitcoin":         "Kripto Para",
    "press":           "Genel Haber",
    "shopping":        "E-ticaret (Genel)",
    "games":           "Oyun (Gaming)",
    "social_networks": "Sosyal Ağ",
    "chat":            "Mesajlaşma",
    "webmail":         "Webmail / E-posta",
    "ads":             "Reklam / Analitik Ağları",
    "jobsearch":       "Kariyer / İş Bulma",
    # --- 2026-07-16 genislemesi (300/kategori hedefi): yeni UT1 eslemeleri ---
    # "forums" artik Topluluk Platformlari'na esleniyor (Forum kategorisi
    # 2026-07-16'da taksonomiden cikarildi; forum siteleri topluluk platformudur)
    "forums":                   "Topluluk Platformları",
    "blog":                     "Blog / Kişisel Yayıncılık",
    "audio-video":              "Video Streaming",
    "radio":                    "Müzik",
    "webradio":                 "Müzik",
    "celebrity":                "Magazin / Dedikodu",
    "astrology":                "Magazin / Dedikodu",
    "cooking":                  "Beslenme / Diyet",
    "sports":                   "Spor Haberleri",
    "webhosting":               "Hosting / Domain",
    "filehosting":              "Bulut Hizmetleri",
    "translation":              "Dil Öğrenme",
    "associations_religieuses": "Din / Maneviyat",
    "financial":                "Yatırım / Borsa",
    "dangerous_material":       "Silah",
    # residential_proxies 404 veriyor (2026-07-16 denendi)
    # URL kisaltici/yonlendiriciler hedefi gizler -> anonimlestirici araclara en yakin sinif
    "shortener":                "Anonimleştirici Araçlar",
    "strict_redirector":        "Anonimleştirici Araçlar",
    "strong_redirector":        "Anonimleştirici Araçlar",
    "sect":                     "Din / Maneviyat",
    "manga":                    "Kitap / E-kitap",
}

DOMAIN_RE = re.compile(r"^[a-z0-9.-]+\.[a-z]{2,}$")

# Iki parcali ulke TLD'lerinin yaygin ikinci seviyeleri (co.uk, com.tr, ...)
SECOND_LEVELS = {"co", "com", "org", "net", "gov", "edu", "ac", "mil", "gen",
                 "web", "info", "biz", "av", "bel", "pol", "k12", "or", "ne"}


def is_registrable(domain: str) -> bool:
    """Alt-domainleri ele: api.msn.com, s1.soft88.click gibi girdiler olu/HTML'siz
    cikiyor (pilot bulgusu) ve etiket kalitesini dusuruyor."""
    labels = domain.split(".")
    if len(labels) == 2:
        return True
    if len(labels) == 3 and labels[1] in SECOND_LEVELS:
        return True  # ornek.com.tr, example.co.uk
    return False


def slugify(name: str) -> str:
    tr_map = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    s = name.translate(tr_map).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s


def download(url: str, dest: Path) -> Path:
    if dest.exists() and dest.stat().st_size > 0:
        print(f"  [cache] {dest.name}")
        return dest
    print(f"  indiriliyor: {url}")
    r = requests.get(url, timeout=120, headers={"User-Agent": "domain-dataset-builder/1.0"})
    r.raise_for_status()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(r.content)
    return dest


def load_tranco() -> dict:
    """domain -> rank sozlugu (top 1M)."""
    zpath = download(TRANCO_URL, DATA / "tranco" / "top-1m.csv.zip")
    ranks = {}
    with zipfile.ZipFile(zpath) as z:
        name = z.namelist()[0]
        with z.open(name) as f:
            for line in io.TextIOWrapper(f, encoding="utf-8"):
                rank, _, dom = line.strip().partition(",")
                if dom:
                    ranks[dom.lower()] = int(rank)
    print(f"Tranco yuklendi: {len(ranks):,} domain")
    return ranks


def load_ut1_domains(cat: str) -> list:
    tpath = download(UT1_URL.format(cat=cat), DATA / "ut1" / f"{cat}.tar.gz")
    domains = set()
    with tarfile.open(tpath, "r:gz") as tar:
        for member in tar.getmembers():
            if member.name.endswith("/domains") or member.name == "domains":
                f = tar.extractfile(member)
                if not f:
                    continue
                for raw in io.TextIOWrapper(f, encoding="utf-8", errors="ignore"):
                    d = raw.strip().lower()
                    if d.startswith("www."):
                        d = d[4:]
                    if DOMAIN_RE.match(d) and "/" not in d and is_registrable(d):
                        domains.add(d)
    return sorted(domains)


def dns_alive(domains: list, max_workers: int = 60) -> list:
    """DNS'i cozulen domainleri sirayi koruyarak dondur. UT1 listeleri bayat —
    pilotta hatalarin yarisi ERR_NAME_NOT_RESOLVED cikti; olu domainlere
    tarayici zamani harcamamak icin ucuz on-kontrol."""
    import socket
    from concurrent.futures import ThreadPoolExecutor

    def check(d):
        try:
            socket.getaddrinfo(d, 443, proto=socket.IPPROTO_TCP)
            return d
        except OSError:
            return None

    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        results = list(ex.map(check, domains))
    return [d for d in results if d]


def sample_category(domains: list, ranks: dict, category: str = "", target: int = None) -> list:
    """Hedefin ~3 kati aday sec, DNS on-kontrolunden gecenlerden hedefi doldur."""
    random.seed(42)  # tekrarlanabilir orneklem
    target = target or TARGET_PER_CATEGORY
    oversample = target * 3
    if category in ADVERSE_CATEGORIES:
        # Populer domainler = buyuk ihtimalle hack'lenmis mesru siteler -> disla
        pool = [d for d in domains if ranks.get(d, 10**9) > ADVERSE_TRANCO_CUTOFF]
        cands = random.sample(pool, min(oversample, len(pool)))
    else:
        # Once Tranco'da olanlar (populerlik sirasiyla), kalani rastgele
        in_tranco = sorted((d for d in domains if d in ranks), key=lambda d: ranks[d])
        rest = [d for d in domains if d not in ranks]
        cands = in_tranco[:oversample]
        need = oversample - len(cands)
        if need > 0 and rest:
            cands += random.sample(rest, min(need, len(rest)))
    alive = dns_alive(cands)
    print(f"    DNS kontrol: {len(cands)} aday -> {len(alive)} yasiyor")
    return alive[:target]


URLHAUS_URL = "https://urlhaus.abuse.ch/downloads/hostfile/"


def load_urlhaus_domains() -> list:
    """URLhaus (abuse.ch) aktif malware dagitim domainleri — hostfile formati."""
    path = download(URLHAUS_URL, DATA / "urlhaus" / "hostfile.txt")
    domains = set()
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        raw = raw.strip()
        if not raw or raw.startswith("#"):
            continue
        parts = raw.split()
        d = parts[-1].lower()
        if d.startswith("www."):
            d = d[4:]
        if DOMAIN_RE.match(d) and is_registrable(d):
            domains.add(d)
    return sorted(domains)


def guess_language(domain: str) -> str:
    return "tr" if domain.endswith(".tr") else ""  # bos = crawl asamasinda tespit edilecek


def main():
    only = set(sys.argv[1:])
    cats = {k: v for k, v in UT1_MAPPING.items() if not only or k in only}
    ranks = load_tranco()
    SONUCLAR.mkdir(exist_ok=True)

    # Ayni taksonomi kategorisine birden fazla UT1 kategorisi dusebilir (proxy+vpn)
    by_category: dict[str, set] = {}
    cat_target: dict[str, int] = {}
    for ut1_cat, our_cat in cats.items():
        print(f"\nUT1 '{ut1_cat}' -> '{our_cat}'")
        try:
            domains = load_ut1_domains(ut1_cat)
        except requests.HTTPError as e:
            print(f"  UYARI: indirilemedi ({e}) — atlaniyor")
            continue
        print(f"  toplam {len(domains):,} domain")
        by_category.setdefault(our_cat, set()).update(domains)
        t = BIG_POOL_TARGET.get(ut1_cat, TARGET_PER_CATEGORY)
        cat_target[our_cat] = max(cat_target.get(our_cat, 0), t)

    if not only or "urlhaus" in only:
        print("\nURLhaus -> 'Malware / Zararlı Yazılım'")
        try:
            mal = load_urlhaus_domains()
            print(f"  toplam {len(mal):,} domain")
            by_category["Malware / Zararlı Yazılım"] = set(mal)
        except requests.HTTPError as e:
            print(f"  UYARI: indirilemedi ({e}) — atlaniyor")

    print("\n--- Ornekleme ve CSV yazimi ---")
    for our_cat, domain_set in by_category.items():
        picked = sample_category(sorted(domain_set), ranks, our_cat, cat_target.get(our_cat))
        out = SONUCLAR / f"bootstrap_{slugify(our_cat)}.csv"
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["domain", "category", "language", "label_source"])
            for d in picked:
                w.writerow([d, our_cat, guess_language(d), "ut1"])
        tranco_hits = sum(1 for d in picked if d in ranks)
        print(f"  {our_cat}: {len(picked)} domain ({tranco_hits} Tranco-populer) -> {out.name}")

    print("\nBitti.")


if __name__ == "__main__":
    main()
