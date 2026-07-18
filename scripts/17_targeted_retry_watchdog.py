# -*- coding: utf-8 -*-
"""
16_targeted_retry.py icin bekci — ag dalgalanmasi butun orkestrator
surecini oldururse (tek tek kategori/stall korumasi 16'da zaten var,
bu sadece DIS surecin komple cokmesine karsi) otomatik yeniden baslatir.
16_targeted_retry.py idempotent'tir (her kategori --retry-failed ile
sadece HENUZ basarili olmayanlari isler) — yeniden baslatmak guvenli,
zaten tamamlanmis kategoriler aninda atlanir.
"""
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
LOG = BASE / "output" / "targeted_retry_watchdog_log.txt"
SCRIPT = [sys.executable, str(BASE / "scripts" / "16_targeted_retry.py")]
MAX_RESTARTS = 10


def log(msg: str):
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def main():
    log("hedefli retry bekcisi basladi")
    for attempt in range(1, MAX_RESTARTS + 1):
        log(f"deneme {attempt}: 16_targeted_retry.py baslatiliyor")
        proc = subprocess.run(SCRIPT, cwd=str(BASE))
        if proc.returncode == 0:
            log("basariyla tamamlandi (kod 0)")
            return
        log(f"beklenmedik cikis (kod {proc.returncode}) — 10sn sonra yeniden denenecek")
        time.sleep(10)
    log(f"UYARI: {MAX_RESTARTS} deneme sonrasi hala basarisiz — vazgeciliyor")


if __name__ == "__main__":
    main()
