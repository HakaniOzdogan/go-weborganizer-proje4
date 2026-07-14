# -*- coding: utf-8 -*-
"""
Adim (ek) — TR bulk kaynak + yuksek-guven anahtar kelime etiketleme:
agmmnn/tr-domains reposundan (~200k gercek, aktif .tr domain) anahtar
kelimeyle kategori tahmini yapar. SADECE cok az anlamli/dusuk belirsizlikli
kelimeler kullanilir (kullanici talebi: >=%75 guven olmayan kelime kullanilmaz).

Onemli fark: burada domain GERCEK (repo tarafindan dogrulanmis, biz ayrica
DNS kontrolu de yapiyoruz) ama KATEGORI tahmini WebSearch kadar guvenilir
degil -> label_source='heuristic_tr' ile ayirt edilir, 04_quality.py veya
elle inceleme asamasinda filtrelenebilir.

Kullanim:
    python scripts/06_tr_bulk_keyword.py
"""
import re
import socket
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data" / "tr-domains"
SONUCLAR = BASE / "sonuclar"

SOURCES = [
    "https://raw.githubusercontent.com/agmmnn/tr-domains/master/data_nodoc/com.tr.txt",
    "https://raw.githubusercontent.com/agmmnn/tr-domains/master/data_nodoc/org.tr.txt",
    "https://raw.githubusercontent.com/agmmnn/tr-domains/master/data_docreq/gov.tr.txt",
]

MAX_PER_CATEGORY = 900  # her kategori icin ust sinir (kalite/hiz dengesi)

# SADECE yuksek-guven (~%75+), dusuk-belirsizlik Turkce anahtar kelimeler.
# Cok anlamli/riskli kelimeler (spor, oto, vakif, posta, indirim, oyun...)
# BILEREK disarida birakildi.
# Sozluk sirasi onemli: once daha spesifik/uzun kelimeler kontrol edilir.
KEYWORD_RULES: list[tuple[str, str]] = [
    # Hukuk
    (r"avukat|hukukburosu|\bhukuk\b", "Hukuk / Avukatlık"),
    # Emlak
    (r"emlak|gayrimenkul", "Emlak"),
    # Sigorta
    (r"sigorta", "Sigorta"),
    # Muhasebe / Vergi
    (r"muhasebe|malimusavir|mmmusavirlik", "Muhasebe / Vergi"),
    # Sağlık / Tıp
    (r"hastane|klinik|poliklinik|diyetisyen", "Sağlık / Tıp"),
    # Diş/eczane cok spesifik ama taksonomide ayri kategori yok -> Saglik/Tip
    (r"eczane|dishekimi|dentist", "Sağlık / Tıp"),
    # Beslenme / Diyet
    (r"diyetkolik|beslenme|kalorihesap|diyetlist", "Beslenme / Diyet"),
    # Güzellik / Kozmetik
    (r"kozmetik|guzellikmerkezi|guzelliksalon", "Güzellik / Kozmetik"),
    # Fitness (sadece spor+salon/fitness kombinasyonu — "spor" tek basina degil)
    (r"fitnesscenter|sporsalonu|pilatesstudyo", "Fitness / Spor Salonu"),
    # Din / Maneviyat
    (r"diyanet|ilahiyat|camii?\b|kuran|dinimizislam", "Din / Maneviyat"),
    # Sivil Toplum / STK — sadece acik "dernegi" sonu, "vakif" tek basina alinmadi
    (r"dernegi\b|sivilTOPLUM", "Sivil Toplum / STK"),
    # Kitap / E-kitap
    (r"kitapevi|kitabevi|kitapyurdu|kitapsitesi", "Kitap / E-kitap"),
    # Müzik
    (r"muzikmarket|muzikdinle|muzikindir", "Müzik"),
    # Kütüphane / Referans
    (r"sozluk|ansiklopedi|kutuphane", "Kütüphane / Referans"),
    # Yatırım / Borsa
    (r"borsa|yatirimfon|araciKurum", "Yatırım / Borsa"),
    # Bankacılık
    (r"bankasi\b|\bbanka\b", "Bankacılık"),
    # Kripto Para
    (r"kripto|bitcoin|kriptopara", "Kripto Para"),
    # Elektronik Alışveriş
    (r"elektronikmarket|elektronikalisveris", "Elektronik Alışveriş"),
    # Otomotiv Alışveriş — sadece acik "otomotiv", tek basina "oto" degil
    (r"otomotiv|oto[- ]?galeri", "Otomotiv Alışveriş"),
    # İkinci El Pazaryeri
    (r"ikinciel|ikinci-el", "İkinci El Pazaryeri"),
    # Tütün
    (r"tutun\b|sigarasitesi", "Tütün"),
    # Alkol
    (r"sarapevi|rakievi|biraevi|alkolsatis", "Alkol"),
    # Askeri / Savunma
    (r"savunmasanayi|savunmateknoloji", "Askeri / Savunma"),
    # Silah
    (r"avmarket|avtufek|silahborsa", "Silah"),
    # Podcast
    (r"podcast", "Podcast"),
    # Sinema / TV
    (r"sinemalar\b|filmizle|dizi izle|diziizle", "Sinema / TV"),
    # Seyahat / Turizm
    (r"turizmacentasi|otelrezervasyon|tatilsitesi", "Seyahat / Turizm"),
    # Hosting / Domain
    (r"hosting|alanadi|domainsatis", "Hosting / Domain"),
    # Bulut Hizmetleri
    (r"bulutbilisim|cloudhizmet", "Bulut Hizmetleri"),
    # Yazılım / SaaS
    (r"yazilimevi|yazilimsirketi|yazilimfirmasi", "Yazılım / SaaS"),
    # Giyim / Moda
    (r"giyimmagaza|modabutik|tekstilmagaza", "Giyim / Moda"),
    # Kupon / İndirim
    (r"kuponsitesi|indirimkuponu|kuponkod", "Kupon / İndirim Siteleri"),
    # Forum
    (r"forumsitesi|\bforum\b", "Forum"),
    # Devlet Kurumları (gov.tr zaten TLD ile geliyor ama org.tr'de de olabilir)
    (r"belediyesi\b", "Devlet Kurumları"),
    # --- 2. tur genisletme: hala yuksek-guven, dusuk-belirsizlik ekler ---
    (r"bankasi\b", "Bankacılık"),
    (r"avukatlik|hukukofisi", "Hukuk / Avukatlık"),
    (r"gazetesi\b|haberajansi", "Genel Haber"),
    (r"sporhaber|sporgazetesi", "Spor Haberleri"),
    (r"ekonomihaber|finanshaber", "Ekonomi Haberleri"),
    (r"teknolojihaber|teknohaber", "Teknoloji Haberleri"),
    (r"yerelhaber", "Yerel Haber"),
    (r"giyimmagazasi|tekstilfirmasi|modaevi", "Giyim / Moda"),
    (r"elektronikci|beyazesya", "Elektronik Alışveriş"),
    (r"muzikgrubu|muzikaletleri|muzikokulu", "Müzik"),
    (r"yazilimsirketi|yazilimevi|bilisimsirketi", "Yazılım / SaaS"),
    (r"oyunmagazasi|oyunsitesi", "Oyun (Gaming)"),
    (r"otelcilik|turizmacenta", "Seyahat / Turizm"),
    (r"eczaneler\b", "Sağlık / Tıp"),
    (r"anaokulu|kresi\b", "Ebeveynlik / Aile"),
    (r"dilkursu|dilokulu", "Dil Öğrenme"),
    (r"muhasebeci\b|mmmusaviri", "Muhasebe / Vergi"),
    (r"emlakcisi|gayrimenkulcu", "Emlak"),
    # --- 3. tur genisletme: kullanicinin "min 100/kategori" hedefi icin ---
    (r"\bblogu?\b", "Blog / Kişisel Yayıncılık"),
    (r"\bmagazin\b", "Magazin / Dedikodu"),
    (r"onlineegitim|uzaktanegitim|edukasyon", "Online Eğitim"),
    (r"\bpilates\b|\bcrossfit\b", "Fitness / Spor Salonu"),
    (r"diyetisyeni?\b", "Beslenme / Diyet"),
    (r"borsahaber|hisseyorum", "Ekonomi Haberleri"),
    (r"\bturizm\b|tatilkoyu", "Seyahat / Turizm"),
    (r"annecocuk|cocukgelisimi", "Ebeveynlik / Aile"),
    (r"elektronikmagaza", "Elektronik Alışveriş"),
    (r"yazilimhizmetleri|yazilimdanismanlik", "Yazılım / SaaS"),
    (r"muzikyayin|muzikstudyo", "Müzik"),
]

COMPILED = [(re.compile(pat, re.IGNORECASE), cat) for pat, cat in KEYWORD_RULES]

DOMAIN_RE = re.compile(r"^[a-z0-9.-]+\.[a-z.]{2,}$")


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


def load_domains() -> list[str]:
    all_domains = []
    for url in SOURCES:
        fname = url.rsplit("/", 1)[-1]
        path = download(url, DATA / fname)
        lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        domains = [l.strip().lower() for l in lines if l.strip()]
        print(f"  {fname}: {len(domains):,} domain")
        all_domains.extend(domains)
    return all_domains


def classify(domain: str) -> str | None:
    # "gov.tr" kaynaği zaten Devlet Kurumlari niteliginde
    if domain.endswith(".gov.tr"):
        return "Devlet Kurumları"
    label = domain.replace("-", "").replace(".", "")
    for pattern, category in COMPILED:
        if pattern.search(label) or pattern.search(domain):
            return category
    return None


def dns_alive(domains: list[str], max_workers: int = 80) -> list[str]:
    def check(d):
        try:
            socket.getaddrinfo(d, 443, proto=socket.IPPROTO_TCP)
            return d
        except OSError:
            return None
    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        results = list(ex.map(check, domains))
    return [d for d in results if d]


def main():
    print("TR bulk kaynak indiriliyor...")
    domains = load_domains()
    domains = sorted(set(d for d in domains if DOMAIN_RE.match(d)))
    print(f"\nToplam benzersiz domain: {len(domains):,}")

    print("Anahtar kelime siniflandirmasi...")
    by_category: dict[str, list[str]] = {}
    for d in domains:
        cat = classify(d)
        if cat:
            by_category.setdefault(cat, []).append(d)

    print(f"Eslesen kategori sayisi: {len(by_category)}")
    SONUCLAR.mkdir(exist_ok=True)
    import csv
    total_written = 0
    for cat, doms in sorted(by_category.items()):
        doms = doms[:MAX_PER_CATEGORY * 2]  # DNS kontrolunden once biraz fazla al
        alive = dns_alive(doms)[:MAX_PER_CATEGORY]
        if not alive:
            continue
        slug = re.sub(r"[^a-z0-9]+", "-", cat.lower().translate(
            str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU"))).strip("-")
        out = SONUCLAR / f"bulk_tr_{slug}.csv"
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["domain", "category", "language", "label_source"])
            for d in alive:
                w.writerow([d, cat, "tr", "heuristic_tr"])
        total_written += len(alive)
        print(f"  {cat}: {len(doms)} aday -> {len(alive)} yasiyor -> {out.name}")

    print(f"\nToplam yazilan: {total_written} domain")


if __name__ == "__main__":
    main()
