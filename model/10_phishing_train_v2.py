# -*- coding: utf-8 -*-
"""
Phishing tespiti — v2 birlesik model (2. kademe): tum sinyalleri XGBoost'ta
birlestirir.

Girdi katmanlari:
  1. Sozluksel ozellikler (06) — 17 el-yapimi ozellik + is_free_hosting
  2. Karakter n-gram olasiligi (09) — TF-IDF+LogReg'in capraz-dogrulamali
     tahmini, tek bir sayiya sikistirilmis "ham metin" sinyali
  3. WHOIS domain yasi (08) — SADECE hedefli alt kume icin var (~5-6k
     domain); geri kalani XGBoost'un NATIF eksik-deger destegiyle
     isleniyor (agac, "bu ozellik bilinmiyorsa hangi yone git" kuralini
     kendi ogreniyor — ayrica imputation gerekmiyor)
  4. TLS sertifika yasi (08) — ayni sekilde kismi kapsama, native NaN
  5. PhishStats'in kendi bildirdigi domain yasi (14) — WHOIS'e ek
     capraz-dogrulama kaynagi, farkli bir olcum yolu oldugu icin ayri
     bir sutun olarak tutulur (ikisi hemfikirse guven artar)

Kategori-bilincli kalibrasyon: en cok yanlis-pozitif ureten kategoriler
(Kumar/Bahis, Yetiskin Icerik, E-ticaret, Oyun, Kariyer) icin ayri
precision/recall raporu — genel ortalamanin bu "zor" kategorilerde
gercekte ne kadar iyi calistigini gorunur kilar.

Cikti:
  model/phishing_detector_v2.joblib
  model/phishing_degerlendirme_v2.txt
"""
import csv
import glob
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import (classification_report, precision_recall_curve,
                             roc_auc_score)
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split
from xgboost import XGBClassifier

BASE = Path(__file__).resolve().parent
SONUCLAR = BASE.parent / "sonuclar"
DATA = BASE / "data"

sys.path.insert(0, str(BASE.parent / "scripts"))
from taxonomy import priority  # noqa: E402

LEXICAL = DATA / "phishing_features.csv"
CHARGRAM = DATA / "phishing_charngram_proba.csv"
NETWORK = DATA / "phishing_network_features.csv"
PHISHSTATS_AGE = DATA / "phishstats_domain_age.csv"

OUT_MODEL = BASE / "phishing_detector_v2.joblib"
OUT_REPORT = BASE / "phishing_degerlendirme_v2.txt"

CONFUSABLE = {"Kumar / Bahis", "Yetişkin İçerik", "E-ticaret (Genel)",
              "Oyun (Gaming)", "Kariyer / İş Bulma"}

BASE_FEATURES = [
    "len_domain", "len_label", "n_dots", "n_hyphens", "n_digits",
    "digit_ratio", "entropy", "n_words", "suspicious_tld", "is_punycode",
    "keyword_hits", "has_keyword", "brand_min_dist", "near_brand_typosquat",
    "starts_with_digit", "subdomain_depth", "is_free_hosting",
]
EXTRA_FEATURES = ["charngram_proba", "domain_age_days", "cert_age_days",
                  "domain_age_days_reported"]
ALL_FEATURES = BASE_FEATURES + EXTRA_FEATURES


def load_category_map() -> dict[str, str]:
    """02_merge_dedupe.py ile AYNI oncelik kurali (Grup I/Phishing kazanir) —
    naif ilk-gorulen-kazanir glob sirasina bagli yanlis sonuc vermesin diye."""
    by_domain: dict[str, list[str]] = {}
    for f in glob.glob(str(SONUCLAR / "*.csv")):
        with open(f, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                d = (row.get("domain") or "").strip().lower()
                c = (row.get("category") or "").strip()
                if d and c:
                    by_domain.setdefault(d, []).append(c)
    cat_of = {}
    for d, cats in by_domain.items():
        best_p = max(priority(c) for c in cats)
        cat_of[d] = next(c for c in cats if priority(c) == best_p)
    return cat_of


def main():
    print("Katmanlar birlestiriliyor...")
    df = pd.read_csv(LEXICAL)
    print(f"  lexical: {len(df)} satir")

    cg = pd.read_csv(CHARGRAM)
    df = df.merge(cg, on="domain", how="left")
    print(f"  +charngram: {df['charngram_proba'].notna().sum()} eslesme")

    if NETWORK.exists():
        net = pd.read_csv(NETWORK)[["domain", "domain_age_days", "cert_age_days"]]
        df = df.merge(net, on="domain", how="left")
        print(f"  +whois/cert: {df['domain_age_days'].notna().sum()} domain yasi, "
              f"{df['cert_age_days'].notna().sum()} sertifika yasi biliniyor")
    else:
        df["domain_age_days"] = np.nan
        df["cert_age_days"] = np.nan
        print("  UYARI: phishing_network_features.csv yok — WHOIS/sertifika sutunlari bos gececek")

    if PHISHSTATS_AGE.exists():
        ps = pd.read_csv(PHISHSTATS_AGE)
        df = df.merge(ps, on="domain", how="left")
        print(f"  +phishstats_age: {df['domain_age_days_reported'].notna().sum()} eslesme")
    else:
        df["domain_age_days_reported"] = np.nan

    cat_of = load_category_map()
    df["category"] = df["domain"].map(cat_of)

    X = df[ALL_FEATURES]
    y = df["is_phishing"]
    print(f"\nToplam: {len(df)} | Pozitif: {y.sum()} | Negatif: {(y==0).sum()}")

    X_train, X_test, y_train, y_test, dom_train, dom_test, cat_train, cat_test = train_test_split(
        X, y, df["domain"], df["category"], test_size=0.2, random_state=42, stratify=y)

    scale_pos_weight = (y_train == 0).sum() / max((y_train == 1).sum(), 1)
    clf = XGBClassifier(
        n_estimators=400, max_depth=6, learning_rate=0.06,
        scale_pos_weight=scale_pos_weight, subsample=0.85, colsample_bytree=0.85,
        reg_lambda=1.0, eval_metric="aucpr", random_state=42,
        missing=np.nan,  # NaN'lari native destekle — impute gerekmiyor
    )
    print("\n5-katli capraz dogrulama (test setinde)...")
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    cv_auc = []
    for fold, (tr_idx, va_idx) in enumerate(skf.split(X_train, y_train), 1):
        clf_cv = XGBClassifier(**clf.get_params())
        clf_cv.fit(X_train.iloc[tr_idx], y_train.iloc[tr_idx])
        p = clf_cv.predict_proba(X_train.iloc[va_idx])[:, 1]
        auc = roc_auc_score(y_train.iloc[va_idx], p)
        cv_auc.append(auc)
        print(f"  fold {fold}: AUC={auc:.4f}")
    print(f"  CV AUC ortalama: {np.mean(cv_auc):.4f} (+-{np.std(cv_auc):.4f})")

    clf.fit(X_train, y_train)
    proba = clf.predict_proba(X_test)[:, 1]
    auc = roc_auc_score(y_test, proba)

    prec, rec, thr = precision_recall_curve(y_test, proba)
    f1s = 2 * prec * rec / (prec + rec + 1e-9)
    best_i = f1s.argmax()
    threshold = thr[min(best_i, len(thr) - 1)]
    preds = (proba >= threshold).astype(int)

    report = classification_report(y_test, preds, target_names=["Diger", "Phishing"], digits=3)
    default_preds = (proba >= 0.5).astype(int)
    default_report = classification_report(y_test, default_preds, target_names=["Diger", "Phishing"], digits=3)

    fi = sorted(zip(ALL_FEATURES, clf.feature_importances_), key=lambda x: -x[1])

    lines = [
        "PHISHING DEDEKTORU v2 — birlesik model (XGBoost: lexical + char n-gram + WHOIS + SSL)",
        "=" * 75,
        f"Egitim: {len(X_train)} | Test: {len(X_test)}",
        f"5-katli CV AUC: {np.mean(cv_auc):.4f} (+-{np.std(cv_auc):.4f})",
        f"Test AUC: {auc:.4f}",
        "",
        "--- Esik=0.5 (varsayilan) ---", default_report,
        f"--- Esik={threshold:.4f} (F1-maks, uretimde kullanilacak) ---", report,
        "",
        "Ozellik onem sirasi:",
    ]
    lines += [f"  {f:28s} {imp:.4f}" for f, imp in fi]

    # Kategori-bilincli kirilim: en cok yanlis-pozitif ureten "karistirici"
    # kategorilerde model gercekte ne kadar iyi/kotu?
    lines.append("\n--- Karistirici kategorilerde yanlis-pozitif orani (test negatifleri icinde) ---")
    test_neg = pd.DataFrame({"category": cat_test.values, "pred": preds, "is_phishing": y_test.values})
    test_neg = test_neg[test_neg.is_phishing == 0]
    for cat in sorted(CONFUSABLE):
        sub = test_neg[test_neg.category == cat]
        if len(sub):
            fp_rate = sub.pred.mean()
            lines.append(f"  {cat:28s} n={len(sub):4d}  yanlis-pozitif orani=%{100*fp_rate:.2f}")
    other_sub = test_neg[~test_neg.category.isin(CONFUSABLE)]
    lines.append(f"  {'(digerleri)':28s} n={len(other_sub):4d}  yanlis-pozitif orani=%{100*other_sub.pred.mean():.2f}")

    # Kaynak-bazinda recall (hangi phishing kaynaklarinda ne kadar basariliyiz)
    src_of = {}
    for f in glob.glob(str(SONUCLAR / "*.csv")):
        with open(f, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                if (row.get("category") or "").strip() != "Phishing":
                    continue
                dd = (row.get("domain") or "").strip().lower()
                s = (row.get("label_source") or "").strip()
                if dd and dd not in src_of:
                    src_of[dd] = s
    test_pos = pd.DataFrame({"domain": dom_test.values, "pred": preds, "is_phishing": y_test.values})
    test_pos = test_pos[test_pos.is_phishing == 1]
    test_pos["source"] = test_pos["domain"].map(src_of).fillna("?")
    lines.append("\n--- Kaynak bazinda recall (test setindeki phishing pozitifler) ---")
    for src, grp in test_pos.groupby("source"):
        lines.append(f"  {src:20s} n={len(grp):4d}  recall=%{100*grp.pred.mean():.1f}")

    lines.append("\nYanlis pozitifler (ilk 15):")
    fp_mask = (preds == 1) & (y_test.values == 0)
    lines.extend(f"  {d}" for d in dom_test.values[fp_mask][:15])
    lines.append("\nYanlis negatifler (ilk 15):")
    fn_mask = (preds == 0) & (y_test.values == 1)
    lines.extend(f"  {d}" for d in dom_test.values[fn_mask][:15])

    OUT_REPORT.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))

    joblib.dump({"model": clf, "features": ALL_FEATURES, "threshold": float(threshold),
                "charngram_model": str(BASE / "phishing_charngram.joblib")}, OUT_MODEL)
    print(f"\nModel kaydedildi: {OUT_MODEL} (esik={threshold:.4f})")


if __name__ == "__main__":
    main()
