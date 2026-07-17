# -*- coding: utf-8 -*-
"""
Adim (ek-5) — EN/global genisletme: Tranco top-1M uzerinde anahtar kelime
siniflandirmasi. TR'de ise yarayan yontemin (07-09) kuresel versiyonu —
domain adindaki acik kelime kategori kanitidir ("podcast", "coupon",
"cigar", "gym", "church"...). Sadece toplami 300'un altinda kalan
kategoriler hedeflenir.

Tranco zaten populer/canli listesi ama yine de DNS kontrolu yapilir
(bootstrap ile ayni standart). label_source='heuristic_tranco'.

Cikti: sonuclar/bulk_en_<slug>.csv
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
DATA = BASE / "data"
SONUCLAR = BASE / "sonuclar"
TRANCO_ZIP = DATA / "tranco" / "top-1m.csv.zip"

MAX_PER_CATEGORY = 260
DNS_WORKERS = 100

# Sira onemli: spesifik kaliplar once. Sadece acigi olan kategoriler.
KEYWORD_RULES: list[tuple[str, str]] = [
    (r"podcast", "Podcast"),
    (r"apidocs|api-docs|apiportal|openapi|swagger|graphql|restapi|webapi|apihub|devportal|developerportal|apireference", "API / Dokümantasyon"),
    (r"military|defenc|defens|airforce|warfare|veteran|soldier", "Askeri / Savunma"),
    (r"coupon|promocode|discountcode|voucher|cashback|gutschein|rabatt|dealsite|hotdeals|bestdeals", "Kupon / İndirim Siteleri"),
    (r"cigar|tobacco|vape|vaping|ecig|hookah|shisha|snus|smokeshop", "Tütün"),
    (r"\bwine|whisky|whiskey|vodka|\bbeer|brewery|brewing|distillery|liquor|spirits|tequila|cocktail|winery", "Alkol"),
    (r"webmail|mailbox|tempmail|temp-mail|disposablemail|securemail|encryptedmail|freemail|mailservice|emailprovider", "Webmail / E-posta"),
    (r"gunshop|firearm|\bammo|rifle|pistol|tactical|airsoft|holster|gunstore|shootingrange", "Silah"),
    (r"encyclopedia|dictionar|thesaurus|library|glossary|\bwiki(?!leaks)", "Kütüphane / Referans"),
    (r"hosting|\bvps\b|dedicatedserver|registrar|colocation|nameserver|webhost", "Hosting / Domain"),
    (r"messenger|messaging|\bchat\b|chatroom|livechat|videocall|videochat", "Mesajlaşma"),
    (r"\bgym\b|fitness|crossfit|pilates|\byoga\b|workout|bodybuilding|personaltrainer", "Fitness / Spor Salonu"),
    (r"secondhand|preowned|pre-owned|refurbished|usedcar|classified|thrift|consignment|fleamarket", "İkinci El Pazaryeri"),
    (r"devops|opensource|programming|compiler|debugger|codereview|\bcoding|devtool|sourcecode", "Geliştirici Araçları"),
    (r"church|bible|islam|quran|koran|mosque|gospel|christian|catholic|buddhis|hindu|torah|synagog|jewish|faith\b|prayer", "Din / Maneviyat"),
    (r"beauty|cosmetic|makeup|skincare|\bsalon\b|\bspa\b|perfume|fragrance|haircare|nailsalon", "Güzellik / Kozmetik"),
    (r"\bmovie|cinema|\bfilms?\b|boxoffice|screenplay", "Sinema / TV"),
    (r"parenting|babycare|pregnan|toddler|newborn|childcare|daycare|preschool|kindergarten", "Ebeveynlik / Aile"),
    (r"learnenglish|learnspanish|learnfrench|learngerman|vocabulary|grammar\b|linguist|polyglot|languagelearn", "Dil Öğrenme"),
    (r"\beconom|financenews|financialnews|marketwatch|stockmarket|marketnews", "Ekonomi Haberleri"),
    (r"\bforum|community|discussionboard|messageboard", "Topluluk Platformları"),
    (r"searchengine|metasearch", "Arama Motorları"),
    (r"localnews|citynews|regionalnews", "Yerel Haber"),
]

COMPILED = [(re.compile(pat, re.IGNORECASE), cat) for pat, cat in KEYWORD_RULES]
DOMAIN_RE = re.compile(r"^[a-z0-9.-]+\.[a-z]{2,}$")

SECOND_LEVELS = {"co", "com", "org", "net", "gov", "edu", "ac", "mil", "gen",
                 "web", "info", "biz", "av", "bel", "pol", "k12", "or", "ne"}


def is_registrable(domain: str) -> bool:
    labels = domain.split(".")
    if len(labels) == 2:
        return True
    if len(labels) == 3 and labels[1] in SECOND_LEVELS:
        return True
    return False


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

    print("Tranco okunuyor...")
    by_category: dict[str, list[str]] = {}
    n_seen = 0
    with zipfile.ZipFile(TRANCO_ZIP) as z:
        name = z.namelist()[0]
        with z.open(name) as f:
            for line in io.TextIOWrapper(f, encoding="utf-8"):
                _, _, dom = line.strip().partition(",")
                d = dom.lower()
                if not d or d in existing or not DOMAIN_RE.match(d) or not is_registrable(d):
                    continue
                n_seen += 1
                cat = classify(d)
                if cat:
                    lst = by_category.setdefault(cat, [])
                    if len(lst) < MAX_PER_CATEGORY * 2:  # Tranco-sirali: populer once
                        lst.append(d)
    print(f"Taranan yeni domain: {n_seen:,} | eslesen kategori: {len(by_category)}")

    total = 0
    for cat, doms in sorted(by_category.items()):
        alive = dns_alive(doms)[:MAX_PER_CATEGORY]
        if not alive:
            continue
        out = SONUCLAR / f"bulk_en_{slugify(cat)}.csv"
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["domain", "category", "language", "label_source"])
            for d in alive:
                w.writerow([d, cat, "", "heuristic_tranco"])
        total += len(alive)
        print(f"  {cat}: {len(doms)} aday -> {len(alive)} canli")
    print(f"\nToplam: {total:,} domain")


if __name__ == "__main__":
    main()
