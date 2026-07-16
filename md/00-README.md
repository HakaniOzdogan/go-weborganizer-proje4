# Domain Toplama Sistemi — Genel Bakış

## Amaç
60+ kategorilik taksonomiye göre, hem Türkçe hem yabancı, gerçek ve doğrulanmış domain listeleri toplamak; bu domainlerin içeriğini Crawl4AI ile zenginleştirip model eğitimine hazır bir veri seti oluşturmak.

## Ürün Referansı: Categorify.org
Nihai sitemizin kategori mantığı ve kullanıcı deneyimi, categorify.org'un yaklaşımına benzer olacak: bir domain sorgulandığında kategori + güvenlik seviyesi döndüren bir yapı. Bu dosya seti, o ürünün **arkasındaki veri setini** oluşturmayı hedefliyor — categorify.org'un kendisi kullanılmıyor, sadece kategori şeması ve ürün mantığı referans alınıyor.

## Crawl4AI'ın Rolü
GitHub: github.com/unclecode/crawl4ai

Bu dosya setinden çıkan domain listeleri (CSV formatında), Crawl4AI'a girdi olarak verilecek. Crawl4AI her domain için:
- Sayfa başlığı, meta açıklama
- Temiz gövde metni (Fit Markdown)
- Dil tespiti

çıkaracak. Teknik detay ve kod iskeleti: `03-crawl4ai-entegrasyon.md`

## Dosya Yapısı
```
00-README.md                          — bu dosya
01-taksonomi.md                       — 65 kategorilik tam liste ve tanımlar
02-domain-toplama-prompt-sablonu.md   — genel kullanım talimatı
03-crawl4ai-entegrasyon.md            — içerik zenginleştirme pipeline'ı
04-veri-semasi-kalite-kontrol.md      — çıktı formatı ve doğrulama kuralları
gruplar/
  05-grup-A-haber-medya.md
  06-grup-B-alisveris-ticaret.md
  07-grup-C-finans-is.md
  08-grup-D-eglence-medya.md
  09-grup-E-sosyal-iletisim.md
  10-grup-F-egitim-referans.md
  11-grup-G-saglik-yasam.md
  12-grup-H-hukuk-devlet-kurumsal.md
  13-grup-I-hassas-guvenlik-kategorileri.md
  14-grup-J-teknik-altyapi.md
```

## Kullanım Akışı (Güncel — 2026-07-13, otomatize edildi)
Toplama artık hibrit ve script tabanlı; manuel sohbet akışı yalnızca alternatif olarak duruyor:
1. `python scripts/01_bootstrap_sources.py` — UT1 Blacklist + URLhaus + Tranco'dan 21 kategori için hazır domain listeleri (`sonuclar/bootstrap_*.csv`)
2. Kalan kategoriler + Türkçe takviyesi: Claude Code içinde WebSearch ile toplama (`sonuclar/websearch_*.csv`, ilerleme: `sonuclar/DURUM.md`)
3. `python scripts/02_merge_dedupe.py` — birleştirme, öncelik kurallı dedupe, denge raporu (`output/birlesmis_domainler.csv`)
4. `python scripts/03_crawl.py` — Crawl4AI ile içerik zenginleştirme (resume destekli, `output/crawl_sonuclar.jsonl`)
5. `python scripts/04_quality.py` — kalite kuralları, final veri seti (`output/zenginlestirilmis_veri_seti.csv`)
6. `python scripts/05_inceleme_raporu.py` — domain domain gözle inceleme için HTML rapor (`output/inceleme/index.html`)

### Eski (manuel) akış
Grup dosyalarındaki (05-14) promptlar hâlâ geçerli — bir kategoriyi elle, ayrı bir Claude sohbetinde toplamak istersen kullanılabilir; çıktıyı `sonuclar/[kategori].csv` olarak kaydetmen yeterli, merge script'i otomatik alır.

## Neden Grup Dosyaları (Tek Tek 66 Değil)
Kategori başına ayrı dosya açmak yönetilemez hale gelirdi. Bunun yerine tematik olarak yakın kategorileri (6-13 kategori) tek dosyada topladım — her dosya tek oturumda çalıştırılabilir, aynı zamanda mantıksal bir gruplama sağlıyor (ör. hassas/güvenlik kategorileri kendi dosyasında, ayrı dikkatle ele alınıyor).
