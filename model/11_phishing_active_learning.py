# -*- coding: utf-8 -*-
"""
Phishing tespiti — 3. kademe: aktif ogrenme dongusu iskeleti.

Amac: modelin EN KARARSIZ oldugu ornekleri (olasilik 0.35-0.65 arasi —
"emin degilim" bolgesi) one cikarip elle gozden gecirmeye sunmak. Bu,
"kendi kendini egitme" (self-training) tuzagindan farkli: model kendi
kararini dogru kabul edip tekrar kendine ogretmiyor, sadece NEREYE
bakilmasi gerektigini isaret ediyor — nihai etiket karari insanda kalir.

Kullanim:
    python model/11_phishing_active_learning.py
    -> model/data/phishing_belirsiz_ornekler.csv uretir (domain, skor,
       mevcut_kategori, tahmini_neden — elle "evet phishing" / "hayir
       degil" diye isaretleyip sonuclar/ klasorune eklenebilir)

Not: Bu script v2 modelini varsayar (model/phishing_detector_v2.joblib).
Once 10_phishing_train_v2.py calistirilmis olmali.
"""
import csv
import glob
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
SONUCLAR = BASE.parent / "sonuclar"
DATA = BASE / "data"
MODEL_PATH = BASE / "phishing_detector_v2.joblib"
OUT = DATA / "phishing_belirsiz_ornekler.csv"

UNCERTAIN_LOW, UNCERTAIN_HIGH = 0.35, 0.65
N_TOP = 200  # elle gozden gecirme icin makul bir hacim


def main():
    if not MODEL_PATH.exists():
        print(f"HATA: {MODEL_PATH} yok — once 10_phishing_train_v2.py calistir.")
        return

    bundle = joblib.load(MODEL_PATH)
    clf, feats = bundle["model"], bundle["features"]

    lexical = pd.read_csv(DATA / "phishing_features.csv")
    cg = pd.read_csv(DATA / "phishing_charngram_proba.csv")
    df = lexical.merge(cg, on="domain", how="left")

    net_path = DATA / "phishing_network_features.csv"
    if net_path.exists():
        net = pd.read_csv(net_path)[["domain", "domain_age_days", "cert_age_days"]]
        df = df.merge(net, on="domain", how="left")
    else:
        df["domain_age_days"] = np.nan
        df["cert_age_days"] = np.nan

    ps_path = DATA / "phishstats_domain_age.csv"
    if ps_path.exists():
        ps = pd.read_csv(ps_path)
        df = df.merge(ps, on="domain", how="left")
    else:
        df["domain_age_days_reported"] = np.nan

    cat_of = {}
    for f in glob.glob(str(SONUCLAR / "*.csv")):
        with open(f, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                d = (row.get("domain") or "").strip().lower()
                c = (row.get("category") or "").strip()
                if d and c and d not in cat_of:
                    cat_of[d] = c
    df["category"] = df["domain"].map(cat_of)

    # SADECE su an "Phishing" DEGIL diye etiketli domainlere bak — amac
    # kacirilan phishing adaylarini bulmak (zaten Phishing etiketli olanlar
    # icin belirsizlik ilginc degil, onlar zaten pozitif siniftan)
    candidates = df[df["is_phishing"] == 0].copy()
    candidates["proba"] = clf.predict_proba(candidates[feats])[:, 1]

    uncertain = candidates[(candidates.proba >= UNCERTAIN_LOW) & (candidates.proba <= UNCERTAIN_HIGH)]
    uncertain = uncertain.sort_values("proba", ascending=False).head(N_TOP)

    print(f"Toplam aday (Phishing degil etiketli): {len(candidates)}")
    print(f"Belirsizlik bolgesinde ({UNCERTAIN_LOW}-{UNCERTAIN_HIGH}): {len(uncertain)}")
    print(f"En yuksek skorlu (Phishing OLABILIR, incelenmeli) ilk 10:")
    for _, r in uncertain.head(10).iterrows():
        print(f"  {r.domain:35s} skor={r.proba:.3f}  kategori={r.category}")

    out_cols = ["domain", "category", "proba", "suspicious_tld", "has_keyword",
                "near_brand_typosquat", "is_free_hosting", "domain_age_days"]
    uncertain[out_cols].to_csv(OUT, index=False)
    print(f"\nYazildi: {OUT}")
    print("\nSonraki adim: bu dosyayi elle gozden gecir. Gercekten phishing olanlari")
    print("sonuclar/manuel_phishing_dogrulama.csv'ye (domain,category,language,label_source)")
    print("formatinda ekleyip category='Phishing' yaz — bir sonraki egitim turunda")
    print("otomatik olarak pozitif ornek olarak sisteme girer.")


if __name__ == "__main__":
    main()
