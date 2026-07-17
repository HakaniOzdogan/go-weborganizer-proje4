# -*- coding: utf-8 -*-
"""
Adim (ek-3) — TR genisletme 2. gecis.

07_tr_expand.py'deki ders: \b kelime siniri, bitisik yazimli domain
etiketlerinde ("ekonomihaber") eslesmiyor. Bu geciste:
  - sadece hala TR acigi olan kategoriler hedeflenir
  - alt-dizge (substring) kaliplari kullanilir, \b sadece gerekirse
  - .tv.tr TLD'si dogrudan Sinema/TV kaniti sayilir
  - onceki tum sonuclar (bulk_tr2 dahil) dislanir

Cikti: sonuclar/bulk_tr3_<slug>.csv (label_source=heuristic_tr)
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

CITIES = ("adana|adiyaman|afyon|agri|aksaray|amasya|ankara|antalya|ardahan|artvin|aydin|"
          "balikesir|bartin|batman|bayburt|bilecik|bingol|bitlis|bolu|burdur|bursa|"
          "canakkale|cankiri|corum|denizli|diyarbakir|duzce|edirne|elazig|erzincan|erzurum|"
          "eskisehir|gaziantep|giresun|gumushane|hakkari|hatay|igdir|isparta|istanbul|izmir|"
          "kahramanmaras|karabuk|karaman|kars|kastamonu|kayseri|kilis|kirikkale|kirklareli|"
          "kirsehir|kocaeli|konya|kutahya|malatya|manisa|mardin|mersin|mugla|mus|nevsehir|"
          "nigde|ordu|osmaniye|rize|sakarya|samsun|sanliurfa|siirt|sinop|sivas|sirnak|"
          "tekirdag|tokat|trabzon|tunceli|usak|van|yalova|yozgat|zonguldak")

# 2. gecis kurallari — SADECE TR acigi olan kategoriler. Sira onemli.
KEYWORD_RULES: list[tuple[str, str]] = [
    # dar/oncelikli
    (r"esigara|e-sigara|sigara|nargile|puro", "Tütün"),
    (r"tekelbayi|tekelshop|sarapci|bagevi|viski|\bbira(?!der)", "Alkol"),
    (r"avcilik|silahci|fisekci|bicakci", "Silah"),
    (r"askeri|milliSavunma|harbiye", "Askeri / Savunma"),
    (r"oyun(?!cak)", "Oyun (Gaming)"),
    (r"izle\b|canliyayin|livestream", "Video Streaming"),
    (r"podcast|sesliyayin", "Podcast"),
    (r"forum|sozluk(?!gov)", "Topluluk Platformları"),
    (r"blog|gunluk\b", "Blog / Kişisel Yayıncılık"),
    # haber turleri (Genel Haber'den once denenmeli — burada Genel Haber kurali yok zaten)
    (r"ekonomi|finans(?!alkiralama)|borsagundem|parapiyasa", "Ekonomi Haberleri"),
    (r"futbol|basketbol|voleybol|sporkulubu|sportif|sporgundem", "Spor Haberleri"),
    (r"teknoloji|teknohaber|donanim|mobilhaber", "Teknoloji Haberleri"),
    (rf"({CITIES})(gundem|medya|basin|olay|postasi|ekspres|sesi|ajans|manset|sondakika)", "Yerel Haber"),
    (r"yerelgundem|kentgazete|ilcegazete", "Yerel Haber"),
    (r"astroloji|burclar|unluler|paparazzi|magazin", "Magazin / Dedikodu"),
    # egitim/referans
    (r"ingilizce|almanca|fransizca|rusca|arapca(?!lisi)|lisan|dilakademi", "Dil Öğrenme"),
    (r"bilgi(bank|ustam|deposu|rehber|portali)|nedir\b|ansiklopedik", "Kütüphane / Referans"),
    (r"yayinlari|yayinevi|kitapci", "Kitap / E-kitap"),
    (r"egitimmerkezi|onlineders|dersane|ozelders|sinavhazirlik|kpss|yks\b|lgs\b", "Online Eğitim"),
    (r"cocuk(?!oyun)|bebe(k|s)|anneler|okuloncesi", "Ebeveynlik / Aile"),
    # saglik/yasam
    (r"organik|vejetaryen|vegan|yemektarif|saglikbeslenme|dietisyen", "Beslenme / Diyet"),
    (r"fitnes|sportcenter|sporcenter|bodybuilding|antrenor", "Fitness / Spor Salonu"),
    (r"dinihaber|islami|ilahi\b|hafizlik|imamhatip|mevlid", "Din / Maneviyat"),
    # is/finans
    (r"denetim|ymm\b|bagimsizdenetim|bordro", "Muhasebe / Vergi"),
    (r"faktoring|leasing|finansalkiralama|varlikyonetimi|tuketicifinans", "Bankacılık"),
    (r"istihdam|personelalim|memuralim|issizlik", "Kariyer / İş Bulma"),
    # medya/eglence
    (r"sarkisozu|notalar|konservatuvar|korolar|orkestra|muzikal", "Müzik"),
    (r"tiyatro|sinemasalonu|filmfestival|kisafilm|belgesel", "Sinema / TV"),
    # teknik/ticaret
    (r"elektronik|bilgisayarci|telefoncu", "Elektronik Alışveriş"),
    (r"antika|eskici|emanetci|sahibinden", "İkinci El Pazaryeri"),
    (r"indirimli|kampanyali|outletmagaza|ucuzu", "Kupon / İndirim Siteleri"),
    (r"ajans(?!spor)|mecra|medyaplan|reklamci", "Reklam / Analitik Ağları"),
    (r"webhosting|sunucubarindirma|colocation|bayihosting", "Hosting / Domain"),
    (r"eticaretsitesi|onlinealisveris|sanalmagaza|\bshop|\bstore|toptanci|satisi?\b|\bmarket(?!ing)", "E-ticaret (Genel)"),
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
    if domain.endswith(".tv.tr"):
        return "Sinema / TV"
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
        if not p.exists():
            print(f"  UYARI: {name} yok, atlaniyor")
            continue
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
        out = SONUCLAR / f"bulk_tr3_{slugify(cat)}.csv"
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
