# -*- coding: utf-8 -*-
"""
Adim 5 — Saglamlastirilmis Crawl4AI pipeline'i.
md/03-crawl4ai-entegrasyon.md'deki iskeletin duzeltilmis hali:
  - guncel API (CrawlerRunConfig + CacheMode.BYPASS; bypass_cache deprecated)
  - sayfa timeout + https://domain basarisizsa https://www.domain fallback
  - incremental JSONL cikti -> yarida kesilirse kaldigi yerden devam (resume)
  - dil tespiti (langdetect)
  - Grup I sertlestirmesi: kisa timeout (indirme Crawl4AI'da varsayilan kapali)

Kullanim:
    python scripts/03_crawl.py                 # tum birlesmis liste (resume destekli)
    python scripts/03_crawl.py --limit 50      # pilot: ilk 50 domain
    python scripts/03_crawl.py --category "Genel Haber"

Cikti: output/crawl_sonuclar.jsonl (her satir bir domain; basarisizlar da kaydedilir)
"""
import argparse
import asyncio
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from crawl4ai import AsyncWebCrawler, BrowserConfig, CacheMode, CrawlerRunConfig

sys.path.insert(0, str(Path(__file__).resolve().parent))
from taxonomy import GROUP_I

try:
    from langdetect import detect, DetectorFactory
    DetectorFactory.seed = 0  # deterministik tespit
    HAS_LANGDETECT = True
except ImportError:
    HAS_LANGDETECT = False

BASE = Path(__file__).resolve().parent.parent
INPUT_CSV = BASE / "output" / "birlesmis_domainler.csv"
OUTPUT_JSONL = BASE / "output" / "crawl_sonuclar.jsonl"
RAW_DIR = BASE / "output" / "ham_metin"  # domain basina kirpilmamis tam metin

CONCURRENCY = 5
PAGE_TIMEOUT_MS = 30_000
GROUP_I_TIMEOUT_MS = 15_000  # hassas kategorilerde daha kisa bekle
TEXT_LIMIT = 5_000


def detect_language(text: str) -> str:
    if not HAS_LANGDETECT or not text or len(text) < 40:
        return ""
    try:
        return detect(text[:2000])
    except Exception:
        return ""


async def crawl_domain(crawler, row, run_cfg):
    domain = row["domain"]
    last_err = ""
    for url in (f"https://{domain}", f"https://www.{domain}"):
        try:
            result = await crawler.arun(url=url, config=run_cfg)
            if result.success:
                md = result.markdown
                text_full = str(md.raw_markdown if hasattr(md, "raw_markdown") else md or "").strip()
                meta = result.metadata or {}
                # Ham metnin tamamini ayri dosyaya yaz — kullanici kirpilmadan gormek istiyor
                raw_file = RAW_DIR / f"{domain}.md"
                raw_file.write_text(text_full, encoding="utf-8")
                text = text_full[:TEXT_LIMIT].strip()
                return {
                    "domain": domain,
                    "url": url,
                    "success": True,
                    "title": (meta.get("title") or "").strip(),
                    "meta_description": (meta.get("description") or "").strip(),
                    "text_content": text,
                    "text_full_chars": len(text_full),
                    "raw_file": f"ham_metin/{domain}.md",
                    "detected_language": detect_language(text),
                    "category": row["category"],
                    "language": row["language"],
                    "label_source": row["label_source"],
                    "collected_at": datetime.now(timezone.utc).isoformat(),
                }
            last_err = (result.error_message or "unknown")[:300]
        except Exception as e:
            last_err = f"{type(e).__name__}: {e}"[:300]
    return {
        "domain": domain, "url": f"https://{domain}", "success": False,
        "error": last_err, "category": row["category"],
        "language": row["language"], "label_source": row["label_source"],
        "collected_at": datetime.now(timezone.utc).isoformat(),
    }


def load_rows(category_filter):
    with open(INPUT_CSV, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if category_filter:
        rows = [r for r in rows if r["category"] == category_filter]
    return rows


def load_done() -> set:
    if not OUTPUT_JSONL.exists():
        return set()
    done = set()
    with open(OUTPUT_JSONL, encoding="utf-8") as f:
        for line in f:
            try:
                done.add(json.loads(line)["domain"])
            except (json.JSONDecodeError, KeyError):
                continue
    return done


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="en fazla N domain isle (pilot)")
    ap.add_argument("--category", default="", help="sadece bu kategoriyi isle")
    ap.add_argument("--retry-failed", action="store_true",
                    help="onceki kosuda basarisiz olanlari da tekrar dene")
    ap.add_argument("--shuffle", action="store_true",
                    help="listeyi karistir (pilot icin temsili orneklem)")
    args = ap.parse_args()

    rows = load_rows(args.category)
    done = load_done()
    if args.retry_failed:
        ok_domains = set()
        with open(OUTPUT_JSONL, encoding="utf-8") as f:
            for line in f:
                try:
                    r = json.loads(line)
                    if r.get("success"):
                        ok_domains.add(r["domain"])
                except json.JSONDecodeError:
                    continue
        done = ok_domains
    todo = [r for r in rows if r["domain"] not in done]
    if args.shuffle:
        import random
        random.seed(1)
        random.shuffle(todo)
    if args.limit:
        todo = todo[: args.limit]
    print(f"Toplam {len(rows)} | daha once islenen {len(done & {r['domain'] for r in rows})} | bu kosuda {len(todo)}")
    if not todo:
        return

    if not HAS_LANGDETECT:
        print("UYARI: langdetect kurulu degil (pip install langdetect) — dil tespiti bos kalacak")

    RAW_DIR.mkdir(parents=True, exist_ok=True)

    browser_cfg = BrowserConfig(headless=True, verbose=False)
    # magic=True: Crawl4AI'in anti-bot hafifletmeleri (pilotta hatalarin ~1/3'u anti-bot idi)
    cfg_normal = CrawlerRunConfig(cache_mode=CacheMode.BYPASS, magic=True,
                                  page_timeout=PAGE_TIMEOUT_MS, verbose=False)
    cfg_sensitive = CrawlerRunConfig(cache_mode=CacheMode.BYPASS, magic=True,
                                     page_timeout=GROUP_I_TIMEOUT_MS, verbose=False)

    sem = asyncio.Semaphore(CONCURRENCY)
    write_lock = asyncio.Lock()
    stats = {"ok": 0, "fail": 0}

    async with AsyncWebCrawler(config=browser_cfg) as crawler:
        async def worker(row):
            cfg = cfg_sensitive if row["category"] in GROUP_I else cfg_normal
            async with sem:
                rec = await crawl_domain(crawler, row, cfg)
            async with write_lock:
                with open(OUTPUT_JSONL, "a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                stats["ok" if rec["success"] else "fail"] += 1
                n = stats["ok"] + stats["fail"]
                if n % 10 == 0 or n == len(todo):
                    print(f"  [{n}/{len(todo)}] ok={stats['ok']} fail={stats['fail']}")

        await asyncio.gather(*(worker(r) for r in todo))

    total = stats["ok"] + stats["fail"]
    rate = 100 * stats["ok"] / total if total else 0
    print(f"\nBitti: {stats['ok']}/{total} basarili (%{rate:.1f}) -> {OUTPUT_JSONL.name}")


if __name__ == "__main__":
    asyncio.run(main())
