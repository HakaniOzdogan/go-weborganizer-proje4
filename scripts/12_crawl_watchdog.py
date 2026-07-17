# -*- coding: utf-8 -*-
"""
Crawl bekcisi — ag dalgalanmalarina karsi (kullanici talebi 2026-07-16):
  1. 03_crawl.py sureci olurse (crash/elektrik/ag kopmasi) kalan is varsa
     OTOMATIK yeniden baslatir (resume zaten kaldigi yerden devam eder).
  2. Surec canli gorunse de crawl_sonuclar.jsonl 10 dakikadir buyumuyorsa
     "asili kaldi" sayar, sureci oldurup yeniden baslatir.
  3. Ana liste bitince, gecici ag hatasi yuzunden 'basarisiz' yazilmis
     domainler icin BIR kez --retry-failed turu atar (kalici olulere
     ikinci sans, gecici hatalara kurtarma).

Kullanim: python scripts/12_crawl_watchdog.py
Log: output/watchdog_log.txt
"""
import csv
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
JSONL = BASE / "output" / "crawl_sonuclar.jsonl"
MERGED = BASE / "output" / "birlesmis_domainler.csv"
LOG = BASE / "output" / "watchdog_log.txt"
CRAWL = [sys.executable, str(BASE / "scripts" / "03_crawl.py")]

CHECK_EVERY = 60          # saniye
STALL_AFTER = 10 * 60     # jsonl bu kadar sure buyumezse asili say


def log(msg: str):
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def crawl_pids() -> list[str]:
    """Calisan 03_crawl.py sureclerinin PID'leri (bu bekci haric)."""
    out = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*03_crawl*' } | Select-Object -ExpandProperty ProcessId"],
        capture_output=True, text=True, timeout=60).stdout
    return [p.strip() for p in out.splitlines() if p.strip().isdigit()]


def remaining() -> int:
    with open(MERGED, newline="", encoding="utf-8") as f:
        all_domains = {row["domain"] for row in csv.DictReader(f)}
    done = set()
    if JSONL.exists():
        with open(JSONL, encoding="utf-8") as f:
            for line in f:
                try:
                    done.add(json.loads(line)["domain"])
                except (json.JSONDecodeError, KeyError):
                    continue
    return len(all_domains - done)


def kill(pids: list[str]):
    for pid in pids:
        subprocess.run(["taskkill", "/PID", pid, "/F"], capture_output=True)
    log(f"asili surec olduruldu: {pids}")


def run_crawl(extra: list[str] | None = None) -> None:
    """Crawl'i baslat ve bitene kadar canliligini izle."""
    cmd = CRAWL + (extra or [])
    log(f"crawl baslatiliyor: {' '.join(cmd[1:])}")
    proc = subprocess.Popen(cmd, cwd=str(BASE),
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    while proc.poll() is None:
        time.sleep(CHECK_EVERY)
        if JSONL.exists() and time.time() - JSONL.stat().st_mtime > STALL_AFTER:
            log("STALL: jsonl 10dk'dir buyumuyor -> surec yeniden baslatilacak")
            proc.kill()
            proc.wait()
            return  # dis dongude tekrar denenecek
    log(f"crawl cikti (kod {proc.returncode})")


def main():
    log("bekci basladi")
    # Zaten calisan bir crawl varsa once onu izle (ikinci kopya BASLATMA —
    # ayni dosyaya iki yazici tehlikeli)
    while True:
        pids = crawl_pids()
        if not pids:
            break
        if JSONL.exists() and time.time() - JSONL.stat().st_mtime > STALL_AFTER:
            kill(pids)
            break
        time.sleep(CHECK_EVERY)

    # Ana faz: kalan is bitene kadar yeniden baslat
    while True:
        r = remaining()
        log(f"kalan domain: {r}")
        if r == 0:
            break
        run_crawl()
        time.sleep(10)

    # Kurtarma fazi: gecici ag hatasi kurbanlarina tek retry turu
    log("ana faz bitti — basarisizlara tek --retry-failed turu")
    run_crawl(["--retry-failed"])
    log("bekci tamamlandi")


if __name__ == "__main__":
    main()
