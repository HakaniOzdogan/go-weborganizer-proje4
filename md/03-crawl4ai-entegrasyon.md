# Crawl4AI Entegrasyonu

> **GÜNCELLEME (2026-07-13):** Bu dosyadaki kod iskeleti `scripts/03_crawl.py` olarak
> gerçek koda dönüştürüldü ve şu düzeltmeler yapıldı:
> - `bypass_cache=True` eski API idi → `CrawlerRunConfig(cache_mode=CacheMode.BYPASS)`
> - `datetime.utcnow()` deprecated → `datetime.now(timezone.utc)`
> - Eklendi: sayfa timeout (30 sn; Grup I için 15 sn), `www.` fallback, incremental JSONL
>   çıktı ile **resume** (yarıda kesilirse kaldığı yerden devam), `langdetect` ile dil tespiti
> - Grup I (hassas) dahil tüm kategoriler crawl ediliyor (karar: 2026-07-13);
>   tam koşuyu mümkünse VM/sandbox ortamında yap
> Aşağıdaki iskelet tarihsel referans olarak duruyor; güncel kaynak `scripts/03_crawl.py`.

## Amaç
Grup dosyalarından (05-14) toplanan domain listelerini (sadece `domain,category,language`) alıp, Crawl4AI ile her domain için gerçek sayfa içeriğini çekmek ve veri setini zenginleştirmek.

## Kurulum
```bash
pip install crawl4ai --break-system-packages
crawl4ai-setup
```
`crawl4ai-setup`, Playwright tarayıcı bağımlılıklarını kuruyor — bu adım atlanırsa crawling çalışmaz.

## Girdi Formatı
Tüm grup dosyalarından toplanan CSV'lerin birleştirilmiş hali:
```csv
domain,category,language
example.com,Genel Haber,en
ornek.com.tr,Genel Haber,tr
```

## Pipeline Kod İskeleti
```python
import asyncio
import csv
from crawl4ai import AsyncWebCrawler

async def crawl_domain(crawler, domain):
    url = f"https://{domain}"
    try:
        result = await crawler.arun(url=url, bypass_cache=True)
        if not result.success:
            return None
        return {
            "domain": domain,
            "title": result.metadata.get("title", ""),
            "meta_description": result.metadata.get("description", ""),
            "text_content": result.markdown[:5000],  # ilk 5000 karakter yeterli
        }
    except Exception as e:
        print(f"Hata ({domain}): {e}")
        return None

async def process_batch(domains, concurrency=5):
    results = []
    async with AsyncWebCrawler() as crawler:
        semaphore = asyncio.Semaphore(concurrency)

        async def bounded_crawl(domain):
            async with semaphore:
                return await crawl_domain(crawler, domain)

        tasks = [bounded_crawl(d) for d in domains]
        for coro in asyncio.as_completed(tasks):
            r = await coro
            if r:
                results.append(r)
    return results

def load_domain_list(csv_path):
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return list(reader)

def merge_and_save(domain_rows, crawl_results, output_path):
    crawl_map = {r["domain"]: r for r in crawl_results}
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "url", "domain", "title", "meta_description",
            "text_content", "category", "label_source",
            "language", "collected_at"
        ])
        import datetime
        now = datetime.datetime.utcnow().isoformat()
        for row in domain_rows:
            d = row["domain"]
            c = crawl_map.get(d)
            if not c:
                continue  # crawl başarısız olan domainler atlanıyor
            writer.writerow([
                f"https://{d}", d, c["title"], c["meta_description"],
                c["text_content"], row["category"], "llm_search",
                row["language"], now
            ])

async def main():
    domain_rows = load_domain_list("birlesmis_domainler.csv")
    domains = [r["domain"] for r in domain_rows]
    results = await process_batch(domains, concurrency=5)
    merge_and_save(domain_rows, results, "zenginlestirilmis_veri_seti.csv")
    print(f"Toplam {len(domains)} domain, {len(results)} başarılı crawl")

if __name__ == "__main__":
    asyncio.run(main())
```

## Önemli Parametreler
| Parametre | Açıklama |
|---|---|
| `concurrency=5` | Aynı anda işlenen domain sayısı; çok yüksek tutma, hedef sitelere aşırı yük bindirmemek ve kendi bant genişliğini korumak için |
| `result.markdown[:5000]` | Çok uzun sayfalarda ilk 5000 karakter genelde ana içeriği kapsıyor, tamamını almak veri setini gereksiz şişirir |
| `bypass_cache=True` | Her domain için güncel veri çekmek istiyoruz (ilk toplama turu için mantıklı) |

## robots.txt ve Etik Kullanım
Crawl4AI varsayılan olarak agresif değildir ama sen `concurrency` değerini düşük tutarak ve gereksiz tekrar crawl yapmayarak hedef sitelere saygılı davran. Ticari/üretim ölçeğine geçtiğinde robots.txt kontrolünü ayrıca script'e eklemek gerekecek.

## Çıktı
Bu pipeline'ın ürettiği `zenginlestirilmis_veri_seti.csv`, artık `04-veri-semasi-kalite-kontrol.md`'deki şemaya uygun, model eğitimine (03-model-egitim-sistemi.md, önceki dosya setinde) doğrudan girdi olabilecek formatta.

## Görevler
- [ ] Crawl4AI'ı kur, tek bir domain ile test et
- [ ] `birlesmis_domainler.csv`'yi grup dosyalarından gelen CSV'leri birleştirerek oluştur
- [ ] Küçük bir pilot çalıştırma yap (örn. 50 domain), başarı oranını kontrol et
- [ ] Başarısız/timeout olan domainlerin oranına bak — yüksekse concurrency'yi düşür
- [ ] Tam listeyi çalıştır
