# -*- coding: utf-8 -*-
"""
Phishing tespiti — 1. kademe (2/3): karakter n-gram modeli.

Fikir: el yapimi ozellikler (06_phishing_features.py — uzunluk, entropi,
TLD, anahtar kelime) domain string'ini SAYISAL OZETLERE indirgiyor; bu
surecte ince harf-sirasi orunutuleri kaybolabiliyor. Cozum, projenin
zaten kanitlanmis bir deseni: model/03_baseline.py'de TF-IDF (word+char)
+ LogisticRegression, icerik tarafinda XLM-R'i (F1 0.05) gecip 0.47
almisti — ayni "ham metne dogrudan bak" mantigini domain adinin kendisine
uyguluyoruz.

Iki asamali (stacking) tasarim:
  Asama A: TfidfVectorizer(char_wb, 3-5 gram) + LogisticRegression
           -> domain string'inden tek bir "phishing olasiligi" uretir
  Asama B: bu olasilik, 06'daki 16 el-yapimi ozellikle birlikte
           XGBoost/LightGBM'e (bkz. 10_phishing_train_v2.py) girdi olur

Bu script SADECE Asama A'yi egitip domain->proba haritasini kaydeder.
Cikti: model/data/phishing_charngram_proba.csv (domain, charngram_proba)
       model/phishing_charngram.joblib (pipeline, Asama B'de referans icin)
"""
import glob
import csv
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.metrics import classification_report, roc_auc_score

BASE = Path(__file__).resolve().parent.parent
SONUCLAR = BASE / "sonuclar"
DATA = BASE / "model" / "data"
OUT_PROBA = DATA / "phishing_charngram_proba.csv"
OUT_MODEL = BASE / "model" / "phishing_charngram.joblib"


def load_all():
    """06_phishing_features.py'nin ZATEN oncelik-kurallı cozdugu etiketleri
    okur (dogrudan sonuclar/*.csv'den yeniden turetmek yerine) — tek dogru
    kaynak burasi, iki yerde ayrı dedupe mantigi tutmayalim."""
    df = pd.read_csv(DATA / "phishing_features.csv")
    return dict(zip(df["domain"], df["is_phishing"]))


def main():
    print("Domainler yukleniyor...")
    cat_of = load_all()
    domains = list(cat_of.keys())
    y = np.array([int(cat_of[d]) for d in domains])
    print(f"  {len(domains)} domain, {y.sum()} phishing pozitif")

    # char_wb: kelime sinirlarini (nokta, tire) da isaretler, "example.com"
    # icin "exa","xam","amp",...,".co","com","om " gibi n-gramlar uretir —
    # bu sayede subdomain/TLD gecisleri de sinyal tasir.
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5),
                          max_features=3000, min_df=2)
    X = vec.fit_transform(domains)
    print(f"  TF-IDF matrisi: {X.shape}")

    clf = LogisticRegression(class_weight="balanced", max_iter=1000, C=1.0)

    # Capraz-dogrulamali tahmin: tum veri seti icin "gormedigi" olasilik
    # uretir (Asama B'de veri sizintisi/overfitting olmasin diye) — ayni
    # zamanda dogruluk raporu icin de kullanilir.
    print("5-katli capraz dogrulama...")
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    proba_cv = cross_val_predict(clf, X, y, cv=skf, method="predict_proba", n_jobs=-1)[:, 1]

    auc = roc_auc_score(y, proba_cv)
    preds_default = (proba_cv >= 0.5).astype(int)
    print(f"\nROC-AUC (CV): {auc:.4f}")
    print(classification_report(y, preds_default, target_names=["Diger", "Phishing"], digits=3))

    # F1-maksimum esik
    from sklearn.metrics import precision_recall_curve
    prec, rec, thr = precision_recall_curve(y, proba_cv)
    f1s = 2 * prec * rec / (prec + rec + 1e-9)
    best = f1s.argmax()
    best_thr = thr[min(best, len(thr) - 1)]
    preds_best = (proba_cv >= best_thr).astype(int)
    print(f"\n--- Esik={best_thr:.4f} (F1-maks) ---")
    print(classification_report(y, preds_best, target_names=["Diger", "Phishing"], digits=3))

    # Nihai modeli TUM veriyle egit (Asama B icin proba uretecek olan budur)
    clf.fit(X, y)
    joblib.dump({"vectorizer": vec, "model": clf}, OUT_MODEL)

    with open(OUT_PROBA, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["domain", "charngram_proba"])
        for d, p in zip(domains, proba_cv):
            w.writerow([d, round(float(p), 5)])
    print(f"\nYazildi: {OUT_PROBA}, {OUT_MODEL}")


if __name__ == "__main__":
    main()
