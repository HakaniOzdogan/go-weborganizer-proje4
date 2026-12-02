# Go WebOrganizer — Çok Dilli Domain Kategorilendirme Sistemi

> Bir domainin içeriğini okuyup onu **64 kategoriden** birine yerleştiren, Türkçe ve İngilizce siteleri anlayan **XLM-RoBERTa** tabanlı sınıflandırıcı. Phishing tespiti için ayrı bir hibrit dedektörü vardır. Verinin toplanmasından etiket temizliğine, eğitimden canlı test paneline kadar bütün hat bu repoda.

![Canlı test paneli: bbc.com sorgusu](staj-defteri/screenshots/2026-07-21-3-panel-bbc-success.png)

<sub>Canlı test paneli (21.07.2026, 57 kategorili ara sürüm). URL girilince sayfa çekiliyor, önce phishing dedektörü çalışıyor, sonra XLM-R kategori olasılıkları sıralanıyor.</sub>

Proje, **Arjeta Go** bünyesindeki stajımda (Temmuz 2026) geliştirildi. Ürün mantığında [categorify.org](https://categorify.org) referans alındı: bir domain sorgulanınca kategori ve güvenlik bilgisi dönüyor. Bu repo, o ürünün arkasındaki **veri setini ve modeli** oluşturuyor.

---

## Hangi sorunu çözüyor?

Web filtreleme, ebeveyn denetimi, reklam güvenliği ve kurumsal ağ politikalarında aynı soru sorulur: *Bu site ne sitesi?* Hazır listeler Türkçe sitelerde zayıf kalıyor ve hızla eskiyor. Phishing siteleri ise taklit ettikleri markanın metnini bire bir kopyaladığı için içerik okuyan modellerden kolayca kaçıyor.

Bu sistem iki ayrı modeli birlikte kullanıyor:

```
Domain / URL ─► Sayfayı çek (requests+BS4, gerekirse Playwright)
             ├─► Phishing dedektörü (domain dizgesi + char n-gram + WHOIS yaşı + TLS yaşı → XGBoost)
             │       eşiği geçerse → "Phishing" en üste
             └─► XLM-RoBERTa (başlık + meta + sayfa metni) → 64 kategori olasılığı
```

## Kısaca sonuçlar

| Ölçüm | Değer | Kaynak |
|---|---|---|
| Veri seti | **31.941** etiketli domain (train 25.166 / val 4.406 / test 2.369) | [`model/data/split_raporu.txt`](model/data/split_raporu.txt) |
| Baseline: TF-IDF + Lojistik Regresyon, test macro F1 | 0,5952 | [`model/baseline_sonuclar.txt`](model/baseline_sonuclar.txt) |
| **XLM-R, test macro F1** | **0,8055** (baseline'dan +0,21) | [`model/degerlendirme_raporu.txt`](model/degerlendirme_raporu.txt) |
| XLM-R, test micro F1 | 0,8138 | [`model/degerlendirme_raporu.txt`](model/degerlendirme_raporu.txt) |
| XLM-R, dil bazında macro F1 | TR 0,776 (n=252) · EN 0,780 (n=1.715) | [`model/degerlendirme_raporu.txt`](model/degerlendirme_raporu.txt) |
| XLM-R, en iyi epoch doğrulama macro F1 | 0,887 | [`staj-defteri/2026-07-29.md`](staj-defteri/2026-07-29.md) |
| **Phishing dedektörü v2, test ROC-AUC** | **0,9687** (5 katlı CV: 0,9716 ± 0,0020) | [`model/phishing_degerlendirme_v2.txt`](model/phishing_degerlendirme_v2.txt) |
| Phishing dedektörü v2, Phishing sınıfı F1 (eşik 0,8172) | **0,877** (precision 0,953 · recall 0,812) | [`model/phishing_degerlendirme_v2.txt`](model/phishing_degerlendirme_v2.txt) |

> Test seti yalnızca **yüksek güvenli etiketlerden** kuruldu: heuristik anahtar kelimeyle etiketlenen örnekler teste girmedi. Testte hiç örneği olmayan 3 kategori (Forum / Soru-Cevap, Yemek Tarifleri, Hava Durumu) macro ortalamaya katılmadı. Bu düzeltmenin hikâyesi aşağıda, [Tasarım kararları](#tasarım-kararları-ve-zorluklar) bölümünde.

**Yolculuk** (her adımın kaynağı [`staj-defteri/`](staj-defteri/) altındaki günlüklerde):

| Tarih | Durum | Test macro F1 |
|---|---|---|
| 14.07 | TF-IDF baseline, 67 kategori | 0,554 |
| 15.07 | İlk XLM-R ince ayarı | 0,658 |
| 20.07 | 57 kategoriye sadeleştirme | 0,698 |
| 20.07 | 104 hatalı etiket düzeltildi (yeniden eğitim yok) | 0,78 |
| 21.07 | Tüm kategorilerde etiket temizliği + warm-start | 0,83 (57 kategori) |
| 29.07 | **64 kategori**, temizlenmiş ve genişletilmiş veri | **0,8055** |

## Öne çıkan özellikler

| | Özellik | Ne işe yarar? |
|---|---|---|
| 🌍 | **Çok dilli sınıflandırma** | XLM-RoBERTa-base ile Türkçe ve İngilizce sayfalar tek modelle sınıflandırılıyor. |
| 🗂️ | **64 kategorilik taksonomi** | 11 tematik grup. Hassas kategoriler (Grup I) çakışmada her zaman kazanıyor, genel kategoriler (E-ticaret, Kurumsal, Blog...) kaybediyor. |
| 🎣 | **Hibrit phishing dedektörü** | Sözlüksel özellikler, karakter n-gram, WHOIS domain yaşı ve TLS sertifika yaşı XGBoost'ta birleşiyor. Sayfa metnine bağımlı değil. |
| 🧹 | **Model destekli etiket temizliği** | Model *dedektör* olarak kullanılıyor: yüksek güvenle farklı tahmin ettiği örnekler hatalı etiket adayı sayılıyor (confident learning). |
| 🔁 | **Aktif öğrenme** | Phishing modelinin kararsız kaldığı (olasılık 0,35–0,65) örnekler elle incelenmek üzere öne çıkarılıyor. |
| 🕷️ | **Dayanıklı crawl** | Crawl4AI ile kaldığı yerden devam, `www.` fallback, takılmayı ve çökmeyi algılayıp yeniden başlatan watchdog. |
| 🇹🇷 | **Türkçe veri takviyesi** | `.tr` domain listeleri (`av.tr`, `edu.tr`, `gov.tr`...) ve yüksek güvenli anahtar kelime kurallarıyla TR oranı artırıldı. |
| 💻 | **4 GB VRAM'de eğitim** | RTX 3050 Ti için fp16, gradient accumulation (efektif batch 32) ve gradient checkpointing. |
| 🖥️ | **Canlı test paneli** | FastAPI ile tek sayfalık arayüz: URL ya da metin girilince kategori olasılıkları ve phishing skoru gösteriliyor. Giriş duvarı olan sitelerde uyarı veriyor. |

## Veri ve model hattı

```mermaid
flowchart LR
    subgraph T[1. Toplama]
        A1[UT1 Blacklist] --> M
        A2[Tranco top-1M<br/>anahtar kelime] --> M
        A3[tr-domains<br/>.tr listeleri] --> M
        A4[OpenPhish · PhishStats<br/>Phishing.Database] --> M
        M[02 merge + dedupe<br/>öncelik kuralı]
    end
    subgraph Z[2. Zenginleştirme]
        M --> C[03 Crawl4AI<br/>+ watchdog]
        C --> Q["04 kalite filtresi<br/>≥50 kelime, dil tespiti"]
        C --> MD[20 meta veri<br/>og:type, keywords]
    end
    subgraph E[3. Eğitim]
        Q --> P[01 hazırlık<br/>02 stratified split]
        P --> B[03 TF-IDF baseline]
        P --> X[04 XLM-R fine-tune<br/>ağırlıklı CE]
        X --> EV[05 değerlendirme]
    end
    subgraph L[4. Etiket temizliği]
        EV --> D["12-16 model-dedektör<br/>güven > 0,90 ve etiket ≠ tahmin"]
        D -->|düzeltilmiş etiket<br/>warm-start| X
    end
    subgraph F[Phishing hattı]
        A4 --> PF[06 sözlüksel · 08 WHOIS/TLS<br/>09 char n-gram]
        PF --> PX[10 XGBoost v2]
        PX --> AL[11 aktif öğrenme]
        AL --> PX
    end
    X --> UI[panel/app.py<br/>FastAPI]
    PX --> UI
```

## Kategoriler

64 kategori, 11 grup. Tek kaynak: [`scripts/taxonomy.py`](scripts/taxonomy.py). Taksonominin 67 → 65 → 57 → 60 → 66 → 64 değişimi ve her adımın gerekçesi aynı dosyanın başında yazılı.

<details>
<summary><b>64 kategorinin tam listesi</b></summary>

| Grup | Kategoriler |
|---|---|
| **A — Haber & Medya** | Genel / Yerel Haber · Ekonomi Haberleri · Spor Haberleri · Teknoloji Haberleri · Magazin / Dedikodu · Blog / Kişisel Yayıncılık · Siyaset |
| **B — Alışveriş & Ticaret** | E-ticaret / Elektronik · Giyim / Moda · Emlak · Otomotiv / İkinci El · Kupon / İndirim Siteleri |
| **C — Finans & İş** | Bankacılık / Sigorta · Yatırım / Borsa · Kripto Para · Muhasebe / Vergi · Kurumsal / Şirket Siteleri |
| **D — Eğlence & Medya** | Video Streaming · Müzik · Oyun (Gaming) · Sinema / TV · Kitap / E-kitap · Podcast |
| **E — Sosyal & İletişim** | Sosyal Ağ / Topluluk · Mesajlaşma · Arkadaşlık / Flört · Forum / Soru-Cevap |
| **F — Eğitim & Referans** | Online Eğitim · Üniversite / Akademik · Kütüphane / Referans · Dil Öğrenme · Kariyer / İş Bulma |
| **G — Sağlık & Yaşam** | Sağlık / Tıp · Fitness / Spor Salonu · Beslenme / Diyet · Güzellik / Kozmetik · Ebeveynlik / Aile · Seyahat / Turizm · Yemek Tarifleri / Mutfak · Restoran / Mekan Rehberi · Evcil Hayvan / Hayvanlar |
| **H — Hukuk, Devlet & Kurumsal** | Devlet Kurumları · Hukuk / Avukatlık · Sivil Toplum / STK · Din / Maneviyat · Askeri / Savunma |
| **I — Hassas / Güvenlik** | Yetişkin İçerik · Kumar / Bahis · Alkol · Tütün · Silah · Uyuşturucu · Nefret Söylemi · Phishing · Korsan İçerik / Warez · Proxy / VPN / Anonimleştirici |
| **J — Teknik & Altyapı** | Yazılım / Bulut Hizmetleri · Geliştirici Araçları / API · Hosting / Domain · Reklam / Analitik Ağları · Arama Motorları · Webmail / E-posta |
| **K — Diğer** | Hava Durumu · Mizah / Eğlenceli İçerik |

</details>

## Teknoloji yığını

| Katman | Teknoloji |
|---|---|
| Veri kaynakları | UT1 Blacklist, Tranco top-1M, agmmnn/tr-domains, URLhaus, OpenPhish, PhishStats, mitchellkrogza/Phishing.Database |
| Crawl | Crawl4AI (Playwright), requests + BeautifulSoup, langdetect |
| Ana model | PyTorch, Hugging Face Transformers (`xlm-roberta-base`) |
| Baseline ve phishing | scikit-learn (TF-IDF, LogisticRegression, HistGradientBoosting), XGBoost |
| Ağ sinyalleri | python-whois, ssl + cryptography (sertifika yaşı) |
| Veri işleme | pandas, NumPy, SciPy, joblib |
| Panel | FastAPI, Uvicorn, Pydantic, HTML/CSS/JS |
| Donanım | Laptop GPU: RTX 3050 Ti, 4,3 GB VRAM |

## Kurulum ve çalıştırma

> **Önemli:** Model ağırlıkları (`model/xlmr_model/`), `phishing_detector_v2.joblib`, büyük CSV'ler ve ham crawl çıktıları (`output/`, `sonuclar/`) boyut nedeniyle repoda yok (bkz. [`.gitignore`](.gitignore)). Paneli çalıştırmak için önce hattı baştan çalıştırıp modelleri üretmek gerekiyor.

Repoda `requirements.txt` yok. Aşağıdaki liste betiklerin import ettiği paketlerden çıkarıldı:

```bash
python -m venv .venv && source .venv/Scripts/activate     # Windows Git Bash
pip install torch transformers scikit-learn xgboost pandas numpy scipy joblib \
            crawl4ai playwright langdetect requests beautifulsoup4 \
            python-whois cryptography fastapi uvicorn pydantic
playwright install chromium
```

**1) Veri toplama ve zenginleştirme** (ayrıntılar: [`md/00-README.md`](md/00-README.md))

```bash
python scripts/01_bootstrap_sources.py   # UT1 + Tranco + URLhaus → sonuclar/bootstrap_*.csv
python scripts/02_merge_dedupe.py        # birleştir, öncelik kuralıyla dedupe
python scripts/03_crawl.py               # Crawl4AI, resume destekli (uzun sürer)
python scripts/12_crawl_watchdog.py      # isteğe bağlı: çöken/takılan crawl'u yeniden başlatır
python scripts/04_quality.py             # kalite filtresi → output/zenginlestirilmis_veri_seti.csv
python scripts/05_inceleme_raporu.py     # domain domain gözle inceleme için HTML rapor
```

`scripts/06–11` ve `18–25` TR/EN veri takviyesi ve yeni kategorilerin domain keşfi içindir. `13–15` phishing beslemelerini çeker.

**2) Ana model**

```bash
python model/01_prepare_data.py   # metin temizliği, dil uyuşmazlığı çözümü
python model/02_split_data.py     # stratified split; test yalnızca yüksek güvenli etiketlerden
python model/03_baseline.py       # TF-IDF + LogReg teşhis modeli
python model/04_train_xlmr.py     # XLM-R ince ayarı → model/xlmr_model/
python model/05_evaluate.py       # test raporu, TR/EN ayrımı, confusion çiftleri
```

**3) Phishing dedektörü**

```bash
python model/06_phishing_features.py && python model/08_phishing_network_features.py
python model/09_phishing_charngram.py
python model/10_phishing_train_v2.py          # → model/phishing_detector_v2.joblib
python model/11_phishing_active_learning.py   # kararsız örnekleri inceleme listesine çıkarır
```

**4) Etiket temizliği** (isteğe bağlı, eğitilmiş model gerekir): `model/12_label_cleaning.py` → `13_deep_label_cleaning.py` → `14_group1_audit.py` → `15_group1_fix.py` → `16_global_relabel.py`

**5) Canlı panel**

```bash
python panel/app.py      # http://127.0.0.1:8000
```

API uçları: `GET /api/info`, `POST /api/predict_url`, `POST /api/predict_text`.

## Proje yapısı

```
data/urlhaus/        URLhaus host listesi (kötü amaçlı domain kaynağı)
md/                  planlama: taksonomi, toplama promptları, Crawl4AI entegrasyonu,
                     veri şeması ve kalite kuralları, 10 kategori grubunun dökümanı
scripts/             veri hattı (01–25) + taxonomy.py (tek kategori kaynağı)
model/               eğitim, değerlendirme, phishing ve etiket temizliği betikleri (01–16)
  *.txt / *.json     değerlendirme raporları, epoch bazlı F1 tabloları, eğitim logları
  *_log.csv          etiket düzeltme kayıtları (grup1: 104 satır, global: ~1.090 satır)
  baseline_model.joblib, phishing_detector.joblib (v1), phishing_charngram.joblib
panel/               FastAPI backend (app.py) + tek sayfa arayüz (index.html)
staj-defteri/        günlük staj kayıtları ve ekran görüntüleri (13–29 Temmuz 2026)
```

## Tasarım kararları ve zorluklar

**Phishing ayrı bir model oldu.** XLM-R'ın Phishing F1 değeri 0,05'e düştü. Phishing sayfası taklit ettiği sitenin metnini taşıdığı için model onu anlamsal olarak "doğru" yere, yani markanın kategorisine (Kumar/Bahis, Kariyer) koyuyordu. Çözüm sayfa metnine hiç bakmayan bir dedektör oldu. Önce yalnızca domain dizgesiyle (v1: HistGradientBoosting, AUC 0,926), sonra WHOIS ve TLS yaşı eklenerek (v2: XGBoost, AUC 0,969) eğitildi. En güçlü sinyaller ücretsiz hosting kullanımı ve domain yaşı çıktı ([`phishing_degerlendirme_v2.txt`](model/phishing_degerlendirme_v2.txt)).

**Asıl darboğaz model değil veriydi.** Model kendi eğitim verisini denetlemek için kullanıldı: güven > 0,90 olan ve etiketle çelişen tahminler işaretlendi. Bu tarama, E-ticaret ve Sosyal Ağ kategorilerinin kaynak listede **çöp kutusu** gibi kullanıldığını ortaya çıkardı. Tütün dükkânı ve silah mağazası "online mağaza" olarak, ebeveynlik forumu "topluluk" olarak etiketlenmişti. Yalnızca 104 etiketi düzeltmek, yeniden eğitim yapmadan test F1'ini 0,70'ten 0,78'e çıkardı ([`grup1_duzeltme_log.csv`](model/grup1_duzeltme_log.csv), [`global_relabel_log.csv`](model/global_relabel_log.csv)).

**Dedektörün kalibrasyonu önemli.** Sadece 1 epoch eğitilmiş yeni model, doğru tahminlerinde bile %90 güvene ulaşamadı ve tek bir hata bile yakalamadı. Tam eğitilmiş eski model dedektör olarak kullanılınca yaklaşık 1.000 hatalı etiket bulundu. Eski modelin tanımadığı 7 yeni kategori bu taramanın dışında tutuldu ([`16_global_relabel.py`](model/16_global_relabel.py)).

**Hayalet kategori ölçüm hatası.** 64 kategorili modelin ilk test skoru 0,768 çıktı. Testte hiç örneği olmayan kategoriler ortalamaya "0 puan" olarak giriyordu. Ortalama yalnızca testte gerçekten örneği olan kategoriler üzerinden alınınca gerçek skor 0,8055 oldu ([`05_evaluate.py`](model/05_evaluate.py)).

**Taksonomi veriyle birlikte şekillendi.** Confusion matrix'te sürekli birbirine karışan 8 kategori çifti birleştirildi (65 → 57). categorify.org'un 71 kategorilik listesiyle karşılaştırma sonucunda Siyaset, Mizah, Evcil Hayvan ve Restoran eklendi. Fotoğrafçılık ve URL Kısaltıcı ise çıkarıldı: dünyada yeterli sayıda gerçek örnekleri yok ve kategori başına en az 150 domain kuralına zorla uydurmak ilgisiz siteler eklemek anlamına gelirdi.

**Kısa regex kalıpları sessizce veri kirletir.** "Yemek Tarifleri" için kullanılan kısa bir kalıp `data science`, `ascii` gibi alakasız domainleri yakaladı. 15 örneklik kontrolde yaklaşık üçte ikisi hatalı çıktı, kalıp düzeltilip kategori yeniden tarandı.

**Test seti kendi tahminimizi doğrulamamalı.** Anahtar kelime heuristiğiyle (`heuristic_tr`) etiketlenen örnekler test setine alınmadı. Eğitimde ise etiket kaynağına göre örnek ağırlığı verildi: ağırlıklı CrossEntropy ile güven ağırlığı çarpıldı.

**Bilinen zayıf noktalar.** Testte en çok karışan çift Giyim / Moda → E-ticaret (19 örnek). Sosyal Ağ / Topluluk (F1 0,45), Muhasebe / Vergi (0,46) ve Mizah (yalnızca 10 test örneği) hâlâ zayıf ([`confusion_top_pairs.txt`](model/confusion_top_pairs.txt)). Phishing dedektörü Kariyer sitelerinde %10,8 yanlış pozitif veriyor.

---

Planlama dökümanları: [`md/`](md/) · Gün gün geliştirme süreci: [`staj-defteri/`](staj-defteri/)
