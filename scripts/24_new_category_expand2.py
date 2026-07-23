# -*- coding: utf-8 -*-
"""
60 -> 66 genisleme icin domain kesfi (2026-07-23, kullanici talebi):
categorify.org karsilastirmasindan bulunan 6 yeni kategori + Arama
Motorlari icin takviye (95 domain, 150 esiginin altinda).

Girdi : Tranco top-1M
Cikti : sonuclar/bulk_newcat2_<slug>.csv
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
MAX_PER_CATEGORY = 400
DNS_WORKERS = 100

RULES = [
    (r"petshop|petstore|petcare|animalrescue|animalshelter|petclinic|"
     r"evcilhayvan|hayvansever|patiler",
     "Evcil Hayvan / Hayvanlar"),
    (r"politics|political|electionnews|siyaset|siyasihaber|secimhaberleri",
     "Siyaset"),
    (r"funnyvideos|comedycentral|joke|mizah|karikatur|eglencelisite",
     "Mizah / Eğlenceli İçerik"),
    (r"photogallery|photoshare|photocommunity|fotografci|fotografpaylasim",
     "Fotoğrafçılık / Görsel Paylaşım"),
    (r"restaurantguide|diningguide|restoranrehberi|mekanrehberi|yemekmekani",
     "Restoran / Mekan Rehberi"),
    (r"urlshortener|linkshortener|shortlink|urlkisaltici|linkkisaltici",
     "URL Kısaltıcı"),
    (r"searchengine|searchportal|aramamotoru|metasearch",
     "Arama Motorları"),
]

# URL Kisaltici / Arama Motorlari yapisal olarak dunyada az sayida gercek
# uye barindiran nis kategoriler — regex yetersiz kalirsa bilinen buyuk
# oyunculari elle ekliyoruz (dogal tavan var, 150'ye zorlamak junk katar).
MANUAL_SEEDS = {
    "URL Kısaltıcı": [
        "bit.ly", "tinyurl.com", "ow.ly", "is.gd", "buff.ly", "cutt.ly",
        "rebrandly.com", "goo.gl", "shorte.st", "adf.ly", "t.co", "bl.ink",
        "shorturl.at", "v.gd", "clck.ru", "qr.net", "rb.gy", "tiny.cc",
    ],
    "Arama Motorları": [
        "duckduckgo.com", "ecosia.org", "startpage.com", "qwant.com",
        "yandex.com", "baidu.com", "ask.com", "dogpile.com", "search.brave.com",
        "presearch.com", "you.com", "swisscows.com", "mojeek.com", "gigablast.com",
        "yahoo.com", "perplexity.ai", "brave.com",
    ],
    # 2026-07-23: bu 4 kategori marka-odakli (domain adinda anahtar kelime
    # gecmiyor) — WebSearch ile bulunan gercek, taninmis siteler elle eklendi.
    "Fotoğrafçılık / Görsel Paylaşım": [
        "flickr.com", "500px.com", "behance.net", "adobeportfolio.com",
        "pixpa.com", "slickpic.com", "unsplash.com", "smugmug.com",
        "photobucket.com", "pixieset.com", "format.com", "zenfolio.com",
    ],
    "Restoran / Mekan Rehberi": [
        "yelp.com", "tripadvisor.com", "zomato.com", "opentable.com",
        "foursquare.com", "theinfatuation.com", "resy.com", "michelin.com",
        "zagat.com", "yemeksepeti.com", "restoranlar.com",
    ],
    "Evcil Hayvan / Hayvanlar": [
        "chewy.com", "petfinder.com", "adoptapet.com", "akc.org",
        "iheartdogs.com", "dogtime.com", "thesprucepets.com", "petguide.com",
        "dogster.com", "petmd.com", "rover.com", "wagwalking.com",
    ],
    "Siyaset": [
        "realclearpolitics.com", "thehill.com", "ballotpedia.org",
        "votesmart.org", "politico.com", "axios.com", "rollcall.com",
        "politifact.com", "opensecrets.org",
    ],
}

COMPILED = [(re.compile(p, re.I), c) for p, c in RULES]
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


def slugify(cat):
    return re.sub(r"[^a-z0-9]+", "-", cat.lower().translate(
        str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU"))).strip("-")


def main():
    existing = load_existing()
    print(f"mevcut havuz: {len(existing):,}")
    by_cat = {cat: [] for _, cat in RULES}
    with zipfile.ZipFile(TRANCO_ZIP) as z:
        with z.open(z.namelist()[0]) as f:
            for line in io.TextIOWrapper(f, encoding="utf-8"):
                _, _, dom = line.strip().partition(",")
                d = dom.lower()
                if not d or d in existing or not DOMAIN_RE.match(d) or not is_registrable(d):
                    continue
                label = d.replace("-", "").replace(".", "")
                for rx, cat in COMPILED:
                    if rx.search(label):
                        if len(by_cat[cat]) < MAX_PER_CATEGORY * 3:
                            by_cat[cat].append(d)
                        break

    for cat, seeds in MANUAL_SEEDS.items():
        for s in seeds:
            if s not in existing and s not in by_cat[cat]:
                by_cat[cat].append(s)

    total = 0
    for cat, doms in sorted(by_cat.items()):
        print(f"  {cat}: {len(doms)} aday, DNS kontrolu...")
        alive = dns_alive(doms)[:MAX_PER_CATEGORY]
        if not alive:
            print(f"    UYARI: canli domain bulunamadi")
            continue
        out = SONUCLAR / f"bulk_newcat2_{slugify(cat)}.csv"
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["domain", "category", "language", "label_source"])
            for d in alive:
                w.writerow([d, cat, "", "heuristic_tranco"])
        total += len(alive)
        print(f"    -> {len(alive)} canli -> {out.name}")
    print(f"\nToplam yeni domain: {total}")


if __name__ == "__main__":
    main()
