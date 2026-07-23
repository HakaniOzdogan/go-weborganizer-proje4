# -*- coding: utf-8 -*-
"""
150 esigine ulasmak icin son tur (2026-07-23, kullanici talebi): Restoran,
Evcil Hayvan, Siyaset, Mizah — genisletilmis Tranco anahtar-kelime taramasi
+ WebSearch'ten bulunan gercek buyuk siteler (manuel tohum).

Girdi : Tranco top-1M + manuel tohum listesi
Cikti : sonuclar/bulk_push150_<slug>.csv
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
MAX_PER_CATEGORY = 500
DNS_WORKERS = 100

# Onceki turdan daha genis anahtar kelime setleri
RULES = [
    (r"petshop|petstore|petcare|animalrescue|animalshelter|petclinic|"
     r"petforum|petblog|petadopt|dogcare|catcare|dogforum|catforum|"
     r"animalwelfare|animalhospital|petinsurance|"
     r"evcilhayvan|hayvansever|patiler|hayvanbarinagi|kopekbakimi",
     "Evcil Hayvan / Hayvanlar"),
    (r"politics|political|electionnews|votebuilder|electioncampaign|"
     r"politicalparty|partypolitics|congressnews|senatenews|"
     r"siyaset|siyasi|secimhaberleri|partihaberleri|meclishaber",
     "Siyaset"),
    (r"funnyvideos|comedycentral|jokesdaily|memesdaily|satirenews|"
     r"funnypictures|humorsite|mizah|karikatur|eglencelisite|komikvideo",
     "Mizah / Eğlenceli İçerik"),
    (r"restaurantguide|diningguide|foodguide|restaurantfinder|"
     r"restoranrehberi|mekanrehberi|yemekmekani|nerede.*yenir",
     "Restoran / Mekan Rehberi"),
]

MANUAL_SEEDS = {
    "Restoran / Mekan Rehberi": [
        "openrice.com", "tabelog.com", "dianping.com", "chope.co",
        "eatigo.com", "thefork.com", "quandoo.de", "timeout.com",
        "eater.com", "chowhound.com", "gayot.com", "restaurantji.com",
        "menupages.com", "urbanspoon.com", "dimmi.com.au", "wolt.com",
        "booking.com", "sortedfood.com", "toptable.co.uk",
    ],
    "Evcil Hayvan / Hayvanlar": [
        "pawtalk.net", "petforums.co.uk", "puppyleaks.com", "aspca.org",
        "americanhumane.org", "hopeforpaws.org", "bestfriends.org",
        "humanesociety.org", "petplace.com", "vetstreet.com",
        "trupanion.com", "petsecure.com", "catster.com", "petfooddirect.com",
        "purina.com", "royalcanin.com", "chewy.com",
    ],
    "Mizah / Eğlenceli İçerik": [
        "theonion.com", "babylonbee.com", "clickhole.com", "thedailymash.co.uk",
        "newsthump.com", "cracked.com", "9gag.com", "memebase.com",
        "cheezburger.com", "knowyourmeme.com", "boredpanda.com", "ifunny.co",
        "reddit.com", "funnyjunk.com", "someecards.com", "collegehumor.com",
    ],
    "Siyaset": [
        "politics1.com", "electionworld.org", "opensecrets.org",
        "realclearpolitics.com", "thehill.com", "ballotpedia.org",
        "politico.eu", "euractiv.com", "cfr.org", "brookings.edu",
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
                        if len(by_cat[cat]) < MAX_PER_CATEGORY * 2:
                            by_cat[cat].append(d)
                        break

    for cat, seeds in MANUAL_SEEDS.items():
        for s in seeds:
            if s not in existing and s not in by_cat.get(cat, []):
                by_cat.setdefault(cat, []).append(s)

    total = 0
    for cat, doms in sorted(by_cat.items()):
        print(f"  {cat}: {len(doms)} aday, DNS kontrolu...")
        alive = dns_alive(doms)[:MAX_PER_CATEGORY]
        if not alive:
            print("    UYARI: canli domain bulunamadi")
            continue
        out = SONUCLAR / f"bulk_push150_{slugify(cat)}.csv"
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
