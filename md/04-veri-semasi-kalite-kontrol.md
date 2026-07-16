# Veri Şeması ve Kalite Kontrol

## Final Veri Şeması
| Alan | Tip | Açıklama |
|---|---|---|
| `url` | string | `https://domain` formatında |
| `domain` | string | Ana domain |
| `title` | string | Crawl4AI'dan gelen sayfa başlığı |
| `meta_description` | string | Meta açıklama |
| `text_content` | string | Temiz gövde metni (ilk ~5000 karakter) |
| `category` | string | `01-taksonomi.md`'deki 65 kategoriden biri |
| `label_source` | string | `llm_search` (bu sistemden), `shallalist`, `categorify` |
| `language` | string | `tr` / `en` / diğer |
| `collected_at` | timestamp | Toplanma tarihi |

## Birleştirme (Merge) Adımları
> **GÜNCELLEME (2026-07-13):** Bu adımlar `scripts/02_merge_dedupe.py` olarak kodlandı.
1. Tüm `sonuclar/*.csv` dosyaları `output/birlesmis_domainler.csv`'de toplanır
2. **Dedupe (öncelik kurallı — "elle karar" 10k domainde ölçeklenmediği için):**
   Grup I (hassas) > spesifik kategori > genel kategori (Genel Haber, E-ticaret (Genel),
   Kurumsal, Yazılım/SaaS, Blog). Eşit öncelikli çakışmalar `output/cakismalar.csv`'ye
   düşer ve birleşik listeye alınmaz — sadece onlar elle incelenir
3. UT1/URLhaus'tan gelen veri `label_source=ut1/urlhaus` ile ayırt edilir

## Kalite Kontrol Kuralları
| Kural | Eşik/Kriter |
|---|---|
| Minimum içerik uzunluğu | `text_content` 50 kelimeden kısaysa satırı ele |
| Duplicate domain | Aynı domain iki kez varsa ilkini tut, diğerini sil |
| Boş/hatalı crawl | `title` ve `text_content` ikisi de boşsa satırı ele |
| Kategori tutarlılığı | `category` sütunu, `01-taksonomi.md`'deki 65 isimden biri değilse düzelt |
| Dil tutarlılığı | `language` alanı ile `text_content`'in gerçek dili uyuşmuyorsa (örn. .com.tr ama içerik İngilizce) elle kontrol et |

## Denge Kontrolü (Class Balance)
Birleştirme sonrası her kategori için satır sayısını say:
```python
import pandas as pd
df = pd.read_csv("final_veri_seti.csv")
print(df["category"].value_counts())
```
- 100'ün altında kalan kategoriler → ilgili grup dosyasını tekrar çalıştırıp o kategoriyi genişlet
- 500'ün üzerinde olan kategoriler → downsample edilebilir (rastgele örneklem alınabilir), ama şimdilik dokunmaya gerek yok, model eğitim aşamasında ele alınacak

## Örneklem Doğrulama (Categorify ile Çapraz Kontrol)
Birleşmiş veri setinden rastgele ~150-200 domain seç (günlük 200 sorgu sınırına uygun), Categorify API'den geçir, `category` sütunuyla karşılaştır. Anlaşmazlık oranı yüksekse (örn. %20'den fazla), o kategorinin toplama promptunu gözden geçir.

## Sonraki Adım
Bu dosyadaki kurallarla temizlenmiş veri seti, model eğitim sistemine (önceki dosya setindeki `03-model-egitim-sistemi.md`) girdi olarak hazır hale gelir.
