# -*- coding: utf-8 -*-
"""
Adim (ek-2) — TR oranini yukseltme turu (kullanici hedefi 2026-07-16:
her kategoride min 300 domain, min %60 TR).

06_tr_bulk_keyword.py'nin genisletilmis hali:
  - Ek kaynak listeleri: net.tr, web.tr, gen.tr, info.tr, tv.tr (data_nodoc)
    + av.tr (sadece avukatlar alabilir -> Hukuk/Avukatlik icin %100 guven),
    edu.tr (universiteler -> Universite/Akademik icin %100 guven)
  - Cok daha genis anahtar kelime kumesi (hedef kategori basina 180+ TR)
  - Mevcut sonuclar/*.csv'lerdeki TUM domainler dislanir (capraz tekrar yok)
  - DNS canlilik kontrolu (bootstrap ile ayni standart: getaddrinfo:443)
  - label_source='heuristic_tr' — kalite asamasinda ayirt edilebilir

Kullanim:
    python scripts/07_tr_expand.py
Cikti:
    sonuclar/bulk_tr2_<slug>.csv
"""
import csv
import glob
import re
import socket
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data" / "tr-domains"
SONUCLAR = BASE / "sonuclar"

RAW = "https://raw.githubusercontent.com/agmmnn/tr-domains/master"
SOURCES = [
    f"{RAW}/data_nodoc/com.tr.txt",
    f"{RAW}/data_nodoc/net.tr.txt",
    f"{RAW}/data_nodoc/web.tr.txt",
    f"{RAW}/data_nodoc/gen.tr.txt",
    f"{RAW}/data_nodoc/info.tr.txt",
    f"{RAW}/data_nodoc/tv.tr.txt",
    f"{RAW}/data_nodoc/org.tr.txt",
]
# TLD'nin kendisi kategori kaniti olan listeler (anahtar kelime gerekmez)
TLD_SOURCES = {
    f"{RAW}/data_docreq/av.tr.txt": "Hukuk / Avukatlık",   # sadece avukatlar alabilir
    f"{RAW}/data_docreq/edu.tr.txt": "Üniversite / Akademik",
}

MAX_PER_CATEGORY = 320   # hedef 180 TR + crawl kaybi payi
DNS_WORKERS = 100

# Kategori basina anahtar kelime kurallari. Sira onemli: ilk eslesen kazanir.
# Spesifik/uzun kaliplar once. Tek basina cok anlamli kelimeler (spor, oto,
# market, posta...) bilerek kullanilmiyor.
KEYWORD_RULES: list[tuple[str, str]] = [
    # --- yuksek oncelik: guvenlik/hassas + dar kategoriler ---
    (r"torrent|warez|fullindir|fullprogram|crackindir", "Korsan İçerik / Warez"),
    (r"\bvpn\b|\bproxy\b", "Proxy / VPN"),
    (r"nargile|\bpuro\b|tutunculuk|\btutun\b", "Tütün"),
    (r"\bsarap|\bbira(?!der)|\bicki|\bviski|\braki\b|bagcilik|saraphane", "Alkol"),
    (r"silahsanayi|\bsilah|avmalzeme|avmarket|\btufek|fisek|\bbicak", "Silah"),
    (r"savunmasanayi|savunmateknoloji|havacilikvesavunma|\bsavunma\b", "Askeri / Savunma"),
    # --- hukuk/finans/kurumsal ---
    (r"avukat|hukukburo|hukukofis|\bhukuk\b|arabulucu", "Hukuk / Avukatlık"),
    (r"muhasebe|musavir|\bsmmm\b|\bvergi\b|malimusavir", "Muhasebe / Vergi"),
    (r"sigorta|\bbes\b(?=.*emekli)|emeklilik", "Sigorta"),
    (r"\bborsa|yatirim|\bhisse|\bforex|portfoy|varlikyonetim", "Yatırım / Borsa"),
    (r"kripto|bitcoin|\bcoin\b|btcturk|blockchain", "Kripto Para"),
    (r"\bbanka|\bkredi\b|mevduat|finansman", "Bankacılık"),
    # --- emlak/oto (zaten dolu ama kurallar dursun, yeni gelenler eklenir) ---
    (r"emlak|gayrimenkul|konutprojesi", "Emlak"),
    (r"otomotiv|otogaleri|oto[- ]?kiralama|rentacar|arackiralama|otoservis|otoyedek", "Otomotiv Alışveriş"),
    (r"ikinciel|ikinci-el|2\.?el\b|spotesya|spotcu", "İkinci El Pazaryeri"),
    # --- haber ---
    (r"(adana|adiyaman|afyon|agri|aksaray|amasya|ankara|antalya|ardahan|artvin|aydin|balikesir|bartin|batman|bayburt|bilecik|bingol|bitlis|bolu|burdur|bursa|canakkale|cankiri|corum|denizli|diyarbakir|duzce|edirne|elazig|erzincan|erzurum|eskisehir|gaziantep|giresun|gumushane|hakkari|hatay|igdir|isparta|istanbul|izmir|kahramanmaras|karabuk|karaman|kars|kastamonu|kayseri|kilis|kirikkale|kirklareli|kirsehir|kocaeli|konya|kutahya|malatya|manisa|mardin|mersin|mugla|mus|nevsehir|nigde|ordu|osmaniye|rize|sakarya|samsun|sanliurfa|siirt|sinop|sivas|sirnak|tekirdag|tokat|trabzon|tunceli|usak|van|yalova|yozgat|zonguldak)(haber|gazete|manset|gundem|sondakika)", "Yerel Haber"),
    (r"yerelhaber|yerelgazete|ilcehaber|kenthaber|sehirgazete", "Yerel Haber"),
    (r"ekonomihaber|finanshaber|borsahaber|paragundem|ekonomigazete|\bekonomi\b", "Ekonomi Haberleri"),
    (r"sporhaber|sporgazete|futbolhaber|sporajans|sporgundem|futbolgundem", "Spor Haberleri"),
    (r"teknolojihaber|teknohaber|donanimhaber|teknogundem|teknoblog|teknoloji(haber)?si?\b", "Teknoloji Haberleri"),
    (r"magazin|dedikodu|unluler", "Magazin / Dedikodu"),
    (r"gazetesi\b|haberajansi|\bhaber(ler)?\b|sondakika|\bmedya(haber)?\b|internetgazete", "Genel Haber"),
    # --- egitim ---
    (r"universite|akademi(?!k?spor)|enstitu|fakulte", "Üniversite / Akademik"),
    (r"ingilizcekurs|almancakurs|dilkursu|dilokulu|yabancidil|dilegitim|ingilizce\b|almanca\b|rusca\b|ispanyolca\b", "Dil Öğrenme"),
    (r"onlineegitim|uzaktanegitim|e-?egitim|egitimportal|\bkurs(lari|u|merkezi)?\b|dershane|etutmerkezi|egitimkurum", "Online Eğitim"),
    (r"anaokulu|\bkres\b|kresi\b|montessori|bebek|\banne(ler)?\b|gebelik|hamile|cocukgelisim|ebeveyn", "Ebeveynlik / Aile"),
    (r"kutuphane|\bsozluk|ansiklopedi|\barsiv|bilgirehber|\brehber(i|lik)?\b", "Kütüphane / Referans"),
    (r"kitabevi|kitapevi|yayinevi|yayincilik|\bkitap|\bsahaf", "Kitap / E-kitap"),
    # --- saglik/yasam ---
    (r"hastane|klinik|poliklinik|\btip(merkezi)?\b|medikal|eczane|dishekim|ortodonti|estetikcerrahi", "Sağlık / Tıp"),
    (r"fitness|sporsalonu|sporkulubu|\bpilates|crossfit|\bgym\b|\byoga\b|vucutgelistirme", "Fitness / Spor Salonu"),
    (r"diyetisyen|\bdiyet\b|beslenmeuzman|saglikbeslenme|kilokontrol", "Beslenme / Diyet"),
    (r"kozmetik|guzellikmerkez|guzelliksalon|kuafor|epilasyon|ciltbakim|parfumeri|makyaj", "Güzellik / Kozmetik"),
    (r"turizm|\btatil|\botel(ler|i)?\b|pansiyon|seyahat|rezervasyon|\btur(lar|u)?\b|acenta|butikotel|termalotel", "Seyahat / Turizm"),
    # --- din/stk ---
    (r"\bcami|kuran|\bislam|ilahiyat|diyanet|\bumre|\bhac\b|mevlana|tasavvuf", "Din / Maneviyat"),
    (r"dernegi\b|\bdernek\b|vakfi\b|\bvakif\b|federasyonu?\b|konfederasyon|platformu\b|gonullu", "Sivil Toplum / STK"),
    # --- eglence/medya ---
    (r"\bsinema|\bfilm(ler)?\b|\bdizi(ler)?\b|boxoffice|vizyondaki", "Sinema / TV"),
    (r"\biptv\b|webtv|canlitv|tvizle|internettv", "Video Streaming"),
    (r"\bmuzik|\bsarki|\bradyo|konser|muzisyen|enstruman|gitar\b|piyano\b", "Müzik"),
    (r"\boyun(lar|u)?\b|onlineoyun|oyunindir|espor|e-spor|gaming", "Oyun (Gaming)"),
    (r"podcast", "Podcast"),
    (r"\bforum\b|topluluk|\bsozlugu\b", "Topluluk Platformları"),
    (r"arkadaslik|\bevlilik|tanisma|\bflort", "Arkadaşlık / Flört"),
    # --- alisveris ---
    (r"elektronikmarket|elektronikmagaza|bilgisayarsatis|telefonmagaza|beyazesya|elektroniksatis", "Elektronik Alışveriş"),
    (r"\bgiyim|\bmoda\b|tekstil|\bbutik|ayakkabi|\bcanta\b|konfeksiyon|triko", "Giyim / Moda"),
    (r"\bkupon|indirimkodu|firsatsitesi|kampanyakodu|ucuzluk", "Kupon / İndirim Siteleri"),
    (r"alisveris|eticaret|e-ticaret|onlinesatis|onlinemagaza|\bmagaza(si|lar)?\b|toptansatis|\bpazar(yeri)?\b", "E-ticaret (Genel)"),
    # --- is/kariyer ---
    (r"kariyer|isilan|\beleman|insankaynak|istihdam|isbul", "Kariyer / İş Bulma"),
    # --- teknik ---
    (r"\bhosting|\bsunucu|alanadi|datacenter|verimerkezi|\bserver\b|domainsatis", "Hosting / Domain"),
    (r"\bbulut|\bcloud\b", "Bulut Hizmetleri"),
    (r"\byazilim|\bbilisim|otomasyon|\bsoftware|erp\b|crm\b|entegrasyon", "Yazılım / SaaS"),
    (r"webtasarim|web-tasarim|webajans|dijitalajans|seohizmet|reklamajans|dijitalpazarlama|sosyalmedyaajans", "Reklam / Analitik Ağları"),
    (r"eposta|webmail|mailhizmet", "Webmail / E-posta"),
    (r"aramamotoru", "Arama Motorları"),
    # --- kurumsal (en sona: catch-all niteliginde, genel sanayi kelimeleri) ---
    (r"holding|\binsaat|muhendislik|\bsanayi|fabrika|\bkimya|\bmetal\b|\bcelik|\bkablo|plastik|ambalaj|\benerji|\blojistik|nakliyat|\bmakina|\bmakine|\bmimarlik|\bdanismanlik|\bgrubu\b|\bgroup\b", "Kurumsal / Şirket Siteleri"),
]

COMPILED = [(re.compile(pat, re.IGNORECASE), cat) for pat, cat in KEYWORD_RULES]
DOMAIN_RE = re.compile(r"^[a-z0-9.-]+\.[a-z.]{2,}$")


def download(url: str, dest: Path) -> Path | None:
    if dest.exists() and dest.stat().st_size > 0:
        print(f"  [cache] {dest.name}")
        return dest
    print(f"  indiriliyor: {url}")
    try:
        r = requests.get(url, timeout=120, headers={"User-Agent": "domain-dataset-builder/1.0"})
        r.raise_for_status()
    except requests.RequestException as e:
        print(f"  UYARI: {url} indirilemedi ({e}) — atlaniyor")
        return None
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(r.content)
    return dest


def read_list(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    return [l.strip().lower() for l in lines if l.strip()]


def load_existing() -> set[str]:
    """sonuclar/*.csv'de zaten olan TUM domainler (kategoriden bagimsiz)."""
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


def dns_alive(domains: list[str], max_workers: int = DNS_WORKERS) -> list[str]:
    def check(d):
        try:
            socket.getaddrinfo(d, 443, proto=socket.IPPROTO_TCP)
            return d
        except OSError:
            return None
    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        results = list(ex.map(check, domains))
    return [d for d in results if d]


def slugify(cat: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", cat.lower().translate(
        str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU"))).strip("-")


def main():
    print("Mevcut domainler yukleniyor (dedupe icin)...")
    existing = load_existing()
    print(f"  mevcut benzersiz domain: {len(existing):,}")

    print("\nTR kaynak listeleri...")
    by_category: dict[str, list[str]] = {}

    # 1) TLD'si kategori kaniti olan listeler
    for url, cat in TLD_SOURCES.items():
        path = download(url, DATA / url.rsplit("/", 1)[-1])
        if not path:
            continue
        doms = [d for d in read_list(path) if DOMAIN_RE.match(d) and d not in existing]
        by_category.setdefault(cat, []).extend(doms)
        print(f"  {path.name}: {len(doms):,} yeni aday -> {cat}")

    # 2) Anahtar kelimeyle siniflandirilacak genel listeler
    pool: list[str] = []
    for url in SOURCES:
        path = download(url, DATA / url.rsplit("/", 1)[-1])
        if not path:
            continue
        doms = read_list(path)
        print(f"  {path.name}: {len(doms):,} domain")
        pool.extend(doms)
    pool = sorted(set(d for d in pool if DOMAIN_RE.match(d) and d not in existing))
    print(f"\nSiniflandirilacak yeni benzersiz domain: {len(pool):,}")

    for d in pool:
        cat = classify(d)
        if cat:
            by_category.setdefault(cat, []).append(d)

    print(f"Eslesen kategori: {len(by_category)}")
    total_written = 0
    for cat, doms in sorted(by_category.items()):
        doms = list(dict.fromkeys(doms))[: MAX_PER_CATEGORY * 2]
        alive = dns_alive(doms)[:MAX_PER_CATEGORY]
        if not alive:
            continue
        out = SONUCLAR / f"bulk_tr2_{slugify(cat)}.csv"
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["domain", "category", "language", "label_source"])
            for d in alive:
                w.writerow([d, cat, "tr", "heuristic_tr"])
        total_written += len(alive)
        print(f"  {cat}: {len(doms)} aday -> {len(alive)} canli -> {out.name}")

    print(f"\nToplam yazilan: {total_written:,} TR domain")


if __name__ == "__main__":
    main()
