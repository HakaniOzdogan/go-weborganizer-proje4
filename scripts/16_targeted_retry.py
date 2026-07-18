# -*- coding: utf-8 -*-
"""
Crawl retry — hedefli tur (kullanici talebi 2026-07-18): genel
--retry-failed havuzu 6.852 domain ama gozlenen kurtarma orani kategoriye
gore COK farkli (Sigorta %86 vs Phishing %1) — dusuk verimli kategorilerde
(Proxy/VPN, Phishing, Kariyer/Is Bulma, Kumar/Bahis, Yetiskin Icerik,
Korsan Icerik, Reklam, Sosyal Ag...) beklemek zaman kaybi (bunlar yuksek-
cevrimli/hizli-olen domain turleri, phishing analizinde de ayni orunutu
gorulmustu).

Bu script SADECE gozlemsel kurtarma orani >=%15 olan (veya kucuk
orneklemde umut verici) kategorileri, --category filtresiyle tek tek
retry-failed modunda calistirir. Her kategori kendi icinde
scripts/03_crawl.py'nin resume/hata-yakalama mekanizmasini kullanir;
bu script sadece SIRAYLA hangi kategorinin calisacagini yonetir ve bir
kategori cakilirsa (5dk ilerleme yoksa) bir sonrakine gecer.

Kullanim: python scripts/16_targeted_retry.py
Log: output/targeted_retry_log.txt
"""
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
JSONL = BASE / "output" / "crawl_sonuclar.jsonl"
LOG = BASE / "output" / "targeted_retry_log.txt"
CRAWL = [sys.executable, str(BASE / "scripts" / "03_crawl.py")]

STALL_AFTER = 5 * 60  # 5dk ilerleme yoksa bu kategoriyi birak, sonrakine gec

# Gozlemsel kurtarma orani >=%15 olan kategoriler (buyukten kucuge, en
# yuksek mutlak kazanci once alalim) — 2026-07-18 retry analizinden
TARGET_CATEGORIES = [
    "E-ticaret (Genel)",           # %27, 341 bekleyen -> ~93 kazanc
    "Sigorta",                     # %86, 171 -> ~146
    "Kitap / E-kitap",             # %26, 165 -> ~37 (gercek oran, projeksiyon degil)
    "Otomotiv Alışveriş",          # %84, 130 -> ~109
    "Müzik",                       # %38, 116 -> ~34
    "Devlet Kurumları",            # %17, 104 -> ~17
    "Topluluk Platformları",       # %15, 98 -> ~15
    "Sinema / TV",                 # %60 (kucuk orneklem), 91 -> umut verici
    "Silah",                       # %46, 91 -> ~42
    "Yatırım / Borsa",             # %87, 90 -> ~78
    "Anonimleştirici Araçlar",     # %17, 79 -> ~13
    "İkinci El Pazaryeri",         # %28, 77 -> ~22
    "Tütün",                       # %38, 72 -> ~27
    "Sağlık / Tıp",                # %89, 68 -> ~60
    "Seyahat / Turizm",            # %31, 57 -> ~18
    "Askeri / Savunma",            # %17, 52 -> ~9
    "Podcast",                     # %50 (kucuk orneklem), 48 -> umut verici
    "Kupon / İndirim Siteleri",    # %53, 61 -> ~33
    "Kurumsal / Şirket Siteleri",  # %60 (kucuk orneklem), 42 -> umut verici
    "Üniversite / Akademik",       # dusuk orneklem ama Sigorta/Saglik gibi kurumsal -> denemeye deger
    "Yazılım / SaaS",              # %45, 36 -> ~11
    "Yerel Haber",                 # %23, 37 -> ~11
    "Sivil Toplum / STK",          # %94, 35 -> ~33
    "Online Eğitim",               # %57 (kucuk orneklem), 30 -> umut verici
    "API / Dokümantasyon",         # %16, 21 -> ~3
    "Kütüphane / Referans",        # %72, 43 -> ~31
]


def log(msg: str):
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def run_category(cat: str):
    cmd = CRAWL + ["--retry-failed", "--category", cat]
    log(f"basliyor: {cat}")
    proc = subprocess.Popen(cmd, cwd=str(BASE),
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    while proc.poll() is None:
        time.sleep(30)
        if JSONL.exists() and time.time() - JSONL.stat().st_mtime > STALL_AFTER:
            log(f"  STALL: {cat} 5dk'dir ilerlemiyor -> kesiliyor, sonraki kategoriye geciliyor")
            proc.kill()
            proc.wait()
            return
    log(f"  bitti: {cat} (kod {proc.returncode})")


def main():
    log(f"hedefli retry basladi — {len(TARGET_CATEGORIES)} kategori")
    for cat in TARGET_CATEGORIES:
        run_category(cat)
    log("hedefli retry TUM kategoriler tamamlandi")


if __name__ == "__main__":
    main()
