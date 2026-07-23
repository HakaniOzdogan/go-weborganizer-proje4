# -*- coding: utf-8 -*-
"""Ortak taksonomi tanimi — md/01-taksonomi.md ile birebir ayni 57 kategori.

Tarihce:
- Sizdet Icerigi cikarildi (2026-07-14): gercek dunya arzi ~8 domain.
- Forum + Malware / Zararli Yazilim cikarildi (2026-07-16): iki model
  mimarisinde de ~0.10-0.19 F1'de takildi.
- 65 -> 57 sadelestirme (2026-07-19): confusion matrix'te tutarli sekilde
  birbirine karisan (dolayisiyla makro F1'i asagi ceken) 8 kategori cifti
  birlestirildi. Amac: kategori sinirlarini netlestirip makro F1'i yukseltmek.
  Birlesmeler asagidaki MERGE_MAP'te. Eski isim tasiyan CSV'ler (sonuclar/*.csv)
  02_merge_dedupe.py'de bu harita uzerinden otomatik yeniden etiketlenir.
- 57 -> 60 genisleme (2026-07-21, kullanici talebi): gercek dunya web
  trafiginde onemli hacim tasiyan ama mevcut 57'nin hicbirine dogal
  oturmayan 3 konu kumesi eklendi: Yemek Tarifleri / Mutfak (Beslenme/Diyet
  nutrisyon odakli, tarif siteleri farkli bir kume), Forum / Soru-Cevap
  (Sosyal Ag/Topluluk genel sosyal aglar icin, forum/QA yapisal olarak
  farkli — confusion matrix'te bu ayrimin zaten net olmadigi gorulmustu),
  Hava Durumu (hicbir kategoriye dogal oturmuyor).
- 60 -> 66 genisleme (2026-07-23, kullanici talebi): categorify.org'un
  71-kategorilik listesiyle karsilastirma sonucu bulunan 6 gercek eksik
  eklendi: Evcil Hayvan / Hayvanlar, Siyaset, Mizah / Eglenceli Icerik,
  Fotografcilik / Gorsel Paylasim, Restoran / Mekan Rehberi (Yemek
  Tarifleri'nden farkli — mekan odakli, tarif odakli degil), URL
  Kisaltici.
- 66 -> 64 (2026-07-23, ayni gun, kullanici talebi): Fotografcilik/Gorsel
  Paylasim (15 domain) ve URL Kisaltici (7 domain) cikarildi — bu ikisinin
  dunya capinda gercek uye sayisi dogal olarak cok az, 150 esigine
  zorlamak junk/ilgisiz domain eklemek anlamina gelirdi. Arama Motorlari
  (98 domain) ayni sebeple istisna tutulup KORUNDU (kullanici karari)."""

# Eski kategori adi -> yeni (birlesik) kategori adi. Listelenmeyenler aynen kalir.
MERGE_MAP = {
    "Genel Haber": "Genel / Yerel Haber",
    "Yerel Haber": "Genel / Yerel Haber",
    "E-ticaret (Genel)": "E-ticaret / Elektronik",
    "Elektronik Alışveriş": "E-ticaret / Elektronik",
    "Otomotiv Alışveriş": "Otomotiv / İkinci El",
    "İkinci El Pazaryeri": "Otomotiv / İkinci El",
    "Bankacılık": "Bankacılık / Sigorta",
    "Sigorta": "Bankacılık / Sigorta",
    "Sosyal Ağ": "Sosyal Ağ / Topluluk",
    "Topluluk Platformları": "Sosyal Ağ / Topluluk",
    "Proxy / VPN": "Proxy / VPN / Anonimleştirici",
    "Anonimleştirici Araçlar": "Proxy / VPN / Anonimleştirici",
    "Yazılım / SaaS": "Yazılım / Bulut Hizmetleri",
    "Bulut Hizmetleri": "Yazılım / Bulut Hizmetleri",
    "Geliştirici Araçları": "Geliştirici Araçları / API",
    "API / Dokümantasyon": "Geliştirici Araçları / API",
}


def canonical(category: str) -> str:
    """Eski/ham kategori adini guncel taksonomideki isme cevirir."""
    return MERGE_MAP.get(category, category)


CATEGORIES = [
    # Grup A — Haber & Medya (7)
    "Genel / Yerel Haber", "Ekonomi Haberleri", "Spor Haberleri",
    "Teknoloji Haberleri", "Magazin / Dedikodu", "Blog / Kişisel Yayıncılık",
    "Siyaset",
    # Grup B — Alışveriş & Ticaret (5)
    "E-ticaret / Elektronik", "Giyim / Moda", "Emlak",
    "Otomotiv / İkinci El", "Kupon / İndirim Siteleri",
    # Grup C — Finans & İş (5)
    "Bankacılık / Sigorta", "Yatırım / Borsa", "Kripto Para",
    "Muhasebe / Vergi", "Kurumsal / Şirket Siteleri",
    # Grup D — Eğlence & Medya (6)
    "Video Streaming", "Müzik", "Oyun (Gaming)", "Sinema / TV",
    "Kitap / E-kitap", "Podcast",
    # Grup E — Sosyal & İletişim (4)
    "Sosyal Ağ / Topluluk", "Mesajlaşma", "Arkadaşlık / Flört", "Forum / Soru-Cevap",
    # Grup F — Eğitim & Referans (5)
    "Online Eğitim", "Üniversite / Akademik", "Kütüphane / Referans",
    "Dil Öğrenme", "Kariyer / İş Bulma",
    # Grup G — Sağlık & Yaşam Tarzı (7)
    "Sağlık / Tıp", "Fitness / Spor Salonu", "Beslenme / Diyet",
    "Güzellik / Kozmetik", "Ebeveynlik / Aile", "Seyahat / Turizm",
    "Yemek Tarifleri / Mutfak", "Restoran / Mekan Rehberi", "Evcil Hayvan / Hayvanlar",
    # Grup H — Hukuk, Devlet & Kurumsal (5)
    "Devlet Kurumları", "Hukuk / Avukatlık", "Sivil Toplum / STK",
    "Din / Maneviyat", "Askeri / Savunma",
    # Grup I — Hassas / Güvenlik (10)
    "Yetişkin İçerik", "Kumar / Bahis", "Alkol", "Tütün", "Silah",
    "Uyuşturucu", "Nefret Söylemi", "Phishing",
    "Korsan İçerik / Warez", "Proxy / VPN / Anonimleştirici",
    # Grup J — Teknik & Altyapı (6)
    "Yazılım / Bulut Hizmetleri", "Geliştirici Araçları / API",
    "Hosting / Domain", "Reklam / Analitik Ağları",
    "Arama Motorları", "Webmail / E-posta",
    # Grup K — Diğer (2)
    "Hava Durumu", "Mizah / Eğlenceli İçerik",
]

# Grup I — capraz kategori cakismasinda her zaman kazanir (guvenlik oncelikli)
GROUP_I = {
    "Yetişkin İçerik", "Kumar / Bahis", "Alkol", "Tütün", "Silah",
    "Uyuşturucu", "Nefret Söylemi", "Phishing",
    "Korsan İçerik / Warez", "Proxy / VPN / Anonimleştirici",
}

# Genel/catch-all kategoriler — spesifik bir kategoriyle cakisirsa kaybeder
GENERIC = {
    "Genel / Yerel Haber", "E-ticaret / Elektronik", "Kurumsal / Şirket Siteleri",
    "Yazılım / Bulut Hizmetleri", "Blog / Kişisel Yayıncılık",
}


def priority(category: str) -> int:
    """Cakisma cozum onceligi: buyuk olan kazanir."""
    if category in GROUP_I:
        return 3
    if category in GENERIC:
        return 1
    return 2
