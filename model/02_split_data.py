# -*- coding: utf-8 -*-
"""
Faz 1 — Train/val/test split.

Kurallar (egitim plani konusmasindan):
  - Kategori basina stratified split
  - Test seti SADECE yuksek-guvenli etiketlerden (label_source != heuristic_tr)
    kurulur -> kendi tahminimizi kendimiz dogrulamayalim
  - Test setinde kategori basina en az MIN_TEST (20) ornek hedeflenir; kategori
    bu kadar yuksek-guvenli ornege sahip degilse elindekinin tamamini test'e
    ayirip "guvenilmez" olarak isaretler (rapor asamasinda kullanilacak)
  - Kalan (train+val) heuristic_tr dahil tum verilerden, kategori oranini
    koruyarak %85/%15 ayrilir

Girdi : model/data/egitim_hazir.csv
Cikti : model/data/train.csv, model/data/val.csv, model/data/test.csv
        model/data/split_raporu.txt
"""
import csv
import random
from collections import defaultdict
from pathlib import Path

MODEL_DIR = Path(__file__).resolve().parent
DATA = MODEL_DIR / "data"
# Etiket temizligi sirasi (en iyisinden geriye): derin (guclu-model dedektor)
# > sig (TF-IDF) > ham. Faz 1b derin temizlik egitim_temiz2 uretir.
for _cand in ("egitim_temiz4.csv", "egitim_temiz3.csv", "egitim_temiz2.csv", "egitim_temiz.csv", "egitim_hazir.csv"):
    INPUT = DATA / _cand
    if INPUT.exists():
        break

# Faz 0: 20->40 yukseltildi. 20 test ornegiyle F1 olcumu +-0.10 gurultuluydu
# ("%90'a ulastik" diyebilmek icin cetvel guvenilir olmali). 40 ile
# +-0.06'ya iner. Yuksek-guvenli ornegi 40'a ulasmayan kategoriler
# elindekinin tamamini test'e verir + "YETERSIZ" isaretlenir.
MIN_TEST_PER_CAT = 40
VAL_FRACTION = 0.15  # train+val havuzunun icinden
RANDOM_SEED = 42

HIGH_CONF_SOURCES = {
    "llm_search", "ut1", "urlhaus",
    # 2026-07-18: sample_weight=1.0 alan kaynaklarla birebir ayni set
    # (bkz. 01_prepare_data.py LABEL_WEIGHTS) — dogrulanmis/taze feed'ler
    "openphish", "phishstats", "manuel_dogrulama",
}


def main():
    random.seed(RANDOM_SEED)
    rows = list(csv.DictReader(open(INPUT, encoding="utf-8")))
    fieldnames = list(rows[0].keys())

    by_cat = defaultdict(list)
    for r in rows:
        by_cat[r["category"]].append(r)

    train, val, test = [], [], []
    report_lines = []

    for cat in sorted(by_cat):
        items = by_cat[cat]
        random.shuffle(items)
        high_conf = [r for r in items if r["label_source"] in HIGH_CONF_SOURCES]
        low_conf = [r for r in items if r["label_source"] not in HIGH_CONF_SOURCES]

        n_test = min(MIN_TEST_PER_CAT, len(high_conf))
        cat_test = high_conf[:n_test]
        remaining = high_conf[n_test:] + low_conf
        random.shuffle(remaining)

        n_val = max(1, int(len(remaining) * VAL_FRACTION)) if remaining else 0
        cat_val = remaining[:n_val]
        cat_train = remaining[n_val:]

        test.extend(cat_test)
        val.extend(cat_val)
        train.extend(cat_train)

        guven = "GUVENILIR" if n_test >= MIN_TEST_PER_CAT else "YETERSIZ"
        report_lines.append(
            f"{cat:35s} train={len(cat_train):4d} val={len(cat_val):4d} "
            f"test={n_test:3d} [{guven}]"
        )

    for name, split in (("train", train), ("val", val), ("test", test)):
        with open(DATA / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames)
            w.writeheader()
            w.writerows(split)

    report = (
        f"Toplam: {len(rows)} | train={len(train)} val={len(val)} test={len(test)}\n\n"
        + "\n".join(report_lines)
    )
    (DATA / "split_raporu.txt").write_text(report, encoding="utf-8")
    print(f"train={len(train)} val={len(val)} test={len(test)}")
    n_yetersiz = sum(1 for l in report_lines if "YETERSIZ" in l)
    print(f"Test seti icin yetersiz (< {MIN_TEST_PER_CAT} yuksek-guvenli ornek) kategori: {n_yetersiz}")
    print(f"Detay: {DATA / 'split_raporu.txt'}")


if __name__ == "__main__":
    main()
