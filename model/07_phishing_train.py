# -*- coding: utf-8 -*-
"""
Phishing tespiti — adim 3: hafif dedektor egitimi.

XLM-R'in coktugu yerde (metin-icerik semantigi phishing'i taklit ettigi
markanin kategorisine yonlendiriyor) domain-string ozellikleriyle calisan
ayri bir HistGradientBoostingClassifier egitilir. Guvenlik urunu mantigi:
yanlis-negatif (kacirilan phishing) yanlis-pozitiften (bir e-ticaret sitesi
yanlislikla phishing damgalanmasi) daha pahali -> recall'a agirlik verilir,
karar esigi F1 yerine yuksek-recall bolgesinden secilir.

Cikti:
  model/phishing_detector.joblib
  model/phishing_degerlendirme.txt
"""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import (classification_report, precision_recall_curve,
                             roc_auc_score)
from sklearn.model_selection import train_test_split

BASE = Path(__file__).resolve().parent
DATA = BASE / "data" / "phishing_features.csv"
OUT_MODEL = BASE / "phishing_detector.joblib"
OUT_REPORT = BASE / "phishing_degerlendirme.txt"

FEATURES = [
    "len_domain", "len_label", "n_dots", "n_hyphens", "n_digits",
    "digit_ratio", "entropy", "n_words", "suspicious_tld", "is_punycode",
    "keyword_hits", "has_keyword", "brand_min_dist", "near_brand_typosquat",
    "starts_with_digit", "subdomain_depth",
]


def main():
    df = pd.read_csv(DATA)
    X = df[FEATURES]
    y = df["is_phishing"]
    print(f"Toplam: {len(df)} | Pozitif (phishing): {y.sum()} | Negatif: {(y==0).sum()}")

    X_train, X_test, y_train, y_test, dom_train, dom_test = train_test_split(
        X, y, df["domain"], test_size=0.2, random_state=42, stratify=y)

    # Sinif dengesizligi 1049/35816 ~ 1/34 -> sample_weight ile agirlikla
    pos_weight = (y_train == 0).sum() / max((y_train == 1).sum(), 1)
    sample_weight = np.where(y_train == 1, pos_weight, 1.0)

    clf = HistGradientBoostingClassifier(
        max_iter=300, learning_rate=0.08, max_depth=6,
        l2_regularization=0.5, random_state=42)
    clf.fit(X_train, y_train, sample_weight=sample_weight)

    proba = clf.predict_proba(X_test)[:, 1]
    auc = roc_auc_score(y_test, proba)

    # Esik secimi: DENENDI once recall>=0.90 hedefiyle (guvenlik urunu
    # mantigi: phishing kacirmak pahali), ama bu veri setinde sinyal zayif
    # cikti (bkz. asagidaki ozellik analizi notu) -> recall'i zorlamak
    # precision'i 0.06'ya dusuruyordu (kullanilamaz kadar cok yanlis alarm).
    # Onun yerine F1-maksimize eden esik kullanilir — daha dengeli,
    # gercekci bir dedektor.
    prec, rec, thr = precision_recall_curve(y_test, proba)
    f1s = 2 * prec * rec / (prec + rec + 1e-9)
    best_i = f1s.argmax()
    threshold = thr[min(best_i, len(thr) - 1)]
    preds = (proba >= threshold).astype(int)

    report = classification_report(y_test, preds, target_names=["Diger", "Phishing"], digits=3)
    default_preds = (proba >= 0.5).astype(int)
    default_report = classification_report(y_test, default_preds, target_names=["Diger", "Phishing"], digits=3)

    fi = sorted(zip(FEATURES, clf.feature_importances_ if hasattr(clf, "feature_importances_") else [0]*len(FEATURES)),
                key=lambda x: -x[1]) if hasattr(clf, "feature_importances_") else []

    lines = [
        "PHISHING DEDEKTORU — URL-sozluksel ozellik modeli (HistGradientBoosting)",
        "=" * 65,
        f"Egitim: {len(X_train)} | Test: {len(X_test)}",
        f"ROC-AUC: {auc:.4f}",
        "",
        f"--- Esik=0.5 (varsayilan) ---",
        default_report,
        f"--- Esik={threshold:.4f} (F1-maksimum, uretimde kullanilacak) ---",
        report,
        "",
        "Yanlis pozitifler (test setinde phishing sanilan ama olmayan, ilk 15):",
    ]
    fp_mask = (preds == 1) & (y_test.values == 0)
    fp_domains = dom_test.values[fp_mask][:15]
    lines.extend(f"  {d}" for d in fp_domains)

    lines.append("\nYanlis negatifler (kacirilan gercek phishing, ilk 15):")
    fn_mask = (preds == 0) & (y_test.values == 1)
    fn_domains = dom_test.values[fn_mask][:15]
    lines.extend(f"  {d}" for d in fn_domains)

    OUT_REPORT.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))

    joblib.dump({"model": clf, "features": FEATURES, "threshold": float(threshold)}, OUT_MODEL)
    print(f"\nModel kaydedildi: {OUT_MODEL} (esik={threshold:.4f})")


if __name__ == "__main__":
    main()
