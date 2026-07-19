# -*- coding: utf-8 -*-
"""
Genel sistem buyutmesi (2026-07-19, kullanici talebi): zayif kategori
odakli 18_weak_category_expand.py'den SONRA, artik TUM sisteme yayilan
genis bir Tranco top-1M taramasi. Amac: toplam domain havuzunu buyutmek
(500-800 "tatli nokta" disina cikan Kariyer/E-ticaret/Otomotiv/Proxy-VPN/
Phishing haric — bkz. proje hafizasi, oraya dokunulmuyor).

Cikti: sonuclar/bulk_broad_<slug>.csv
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
TRANCO_ZIP = BASE / "data" / "tranco" / "top-1m.csv.zip"
SONUCLAR = BASE / "sonuclar"
MAX_PER_CATEGORY = 350
DNS_WORKERS = 100

# Kariyer/E-ticaret/Otomotiv/Proxy-VPN/Phishing BILEREK yok — veri analizi
# bu 5'te hacmin artik yardimci olmadigini gosterdi (800-1200 bucket F1
# ortalamasi 300-800'den daha kotu)
RULES = [
    (r"newsportal|newsdesk|newsroom|breakingnews|worldnews", "Genel Haber"),
    (r"townnews|regionalnews|countynews|districtnews", "Yerel Haber"),
    (r"stockmarket|marketreport|financedaily|businessdaily", "Ekonomi Haberleri"),
    (r"sportsdesk|sportsnetwork|sportsupdate|footballnews|basketballnews", "Spor Haberleri"),
    (r"techreview|gadgetnews|innovationdaily|startupnews", "Teknoloji Haberleri"),
    (r"gossipnews|celebnews|entertainmentdaily|showbiznews", "Magazin / Dedikodu"),
    (r"fashionstore|apparelshop|clothingline|boutiqueshop", "Giyim / Moda"),
    (r"realtygroup|propertygroup|homesales|realestateagent", "Emlak"),
    (r"secondhandshop|preownedstore|thriftshop|resaleshop", "İkinci El Pazaryeri"),
    (r"dealsdaily|savingsclub|discountclub|bargainhunter", "Kupon / İndirim Siteleri"),
    (r"onlinebanking|savingsbank|creditunion|digitalbank", "Bankacılık"),
    (r"tradingview|investorplace|stockpicks|equityresearch", "Yatırım / Borsa"),
    (r"cryptoexchange|tokensale|defiplatform|nftmarketplace", "Kripto Para"),
    (r"insuregroup|coveragefinder|policyquote", "Sigorta"),
    (r"taxadvisor|accountingfirm|bookkeepingservice", "Muhasebe / Vergi"),
    (r"holdinggroup|enterprisegroup|conglomerate", "Kurumsal / Şirket Siteleri"),
    (r"musicstream|indiemusic|musiclabel|recordlabel", "Müzik"),
    (r"gamingnews|esportsnews|gamezone|gamerhub", "Oyun (Gaming)"),
    (r"cinemanews|filmreview|movieblog|tvreview", "Sinema / TV"),
    (r"ebookstore|digitalreads|bookclub|readinglist", "Kitap / E-kitap"),
    (r"talkshow|radioshow|audiostory|storytelling", "Podcast"),
    (r"datingapp|matchmaking|singlesnetwork", "Arkadaşlık / Flört"),
    (r"communityforum|networkinggroup|memberclub", "Topluluk Platformları"),
    (r"elearning|skillbuilder|coursehub|trainingplatform", "Online Eğitim"),
    (r"collegeportal|campusnews|studentportal", "Üniversite / Akademik"),
    (r"referencelibrary|infohub|factbase", "Kütüphane / Referans"),
    (r"languagelearning|vocabularybuilder|grammarhelp", "Dil Öğrenme"),
    (r"medicalcenter|healthclinic|wellnesscenter", "Sağlık / Tıp"),
    (r"gymclub|workoutplan|trainingcenter", "Fitness / Spor Salonu"),
    (r"nutritionplan|dietplan|mealplanner", "Beslenme / Diyet"),
    (r"skincareshop|cosmeticstore|beautysalon", "Güzellik / Kozmetik"),
    (r"parentingtips|familyplanning|childcareservice", "Ebeveynlik / Aile"),
    (r"traveldeals|vacationplanner|tourpackage", "Seyahat / Turizm"),
    (r"governmentportal|publicservice|citygov", "Devlet Kurumları"),
    (r"lawfirm|legalservice|attorneygroup", "Hukuk / Avukatlık"),
    (r"charityfoundation|nonprofitorg|volunteergroup", "Sivil Toplum / STK"),
    (r"faithcommunity|spiritualcenter|ministrygroup", "Din / Maneviyat"),
    (r"defensegroup|militarynews|securityforce", "Askeri / Savunma"),
    (r"casinoclub|bettingsite|wagerclub", "Kumar / Bahis"),
    (r"wineshop|breweryco|distilleryco", "Alkol"),
    (r"vapeshop|cigarlounge|tobaccoshop", "Tütün"),
    (r"gunshop|firearmstore|ammosupply", "Silah"),
    (r"drugpolicy|harmreduction|rehabcenter", "Uyuşturucu"),
    (r"cybersecuritygroup|infosecgroup|securityresearch", "Geliştirici Araçları"),
    (r"documentationhub|devguide|apihub", "API / Dokümantasyon"),
    (r"marketingagency|adnetwork|mediabuying", "Reklam / Analitik Ağları"),
    (r"emailservice|mailprovider|inboxapp", "Webmail / E-posta"),
    (r"domainregistrar|dnsprovider|serverfarm", "Hosting / Domain"),
    (r"cloudplatform|cloudservice|cloudsolutions", "Bulut Hizmetleri"),
]

COMPILED = [(re.compile(p, re.I), c) for p, c in RULES]
DOMAIN_RE = re.compile(r"^[a-z0-9.-]+\.[a-z]{2,}$")
SECOND_LEVELS = {"co", "com", "org", "net", "gov", "edu", "ac", "mil", "gen",
                 "web", "info", "biz", "or", "ne"}


def is_registrable(d):
    labels = d.split(".")
    return len(labels) == 2 or (len(labels) == 3 and labels[1] in SECOND_LEVELS)


def load_existing():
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
    print(f"mevcut: {len(existing):,}")
    by_cat = {}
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
                        lst = by_cat.setdefault(cat, [])
                        if len(lst) < MAX_PER_CATEGORY * 2:
                            lst.append(d)
                        break
    total = 0
    for cat, doms in sorted(by_cat.items()):
        alive = dns_alive(doms)[:MAX_PER_CATEGORY]
        if not alive:
            continue
        out = SONUCLAR / f"bulk_broad_{slugify(cat)}.csv"
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["domain", "category", "language", "label_source"])
            for d in alive:
                w.writerow([d, cat, "", "heuristic_tranco"])
        total += len(alive)
        print(f"  {cat}: {len(doms)} aday -> {len(alive)} canli")
    print(f"Toplam: {total}")


if __name__ == "__main__":
    main()
