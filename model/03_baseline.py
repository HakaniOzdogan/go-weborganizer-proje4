# -*- coding: utf-8 -*-
"""
Faz 2 — Baseline model: TF-IDF (kelime + karakter n-gram) + Lojistik Regresyon.

Amac performans degil teshis: pipeline'i (split, metrik, degerlendirme) hizlica
dogrulamak ve hangi kategorilerin yapisal olarak zor oldugunu (algoritma ne
olursa olsun karisacak) XLM-R'a gecmeden once gormek.

class_weight='balanced': dengesizlik icin (Yetiskin Icerik ~2187 vs Silah ~40)
Karakter n-gram: Turkce ek yapisini (emlakci/emlakcinin) kelime n-gram'dan
daha az veri kaybiyla yakalamak icin word+char birlesimi kullanilir.

Girdi : model/data/train.csv, val.csv, test.csv
Cikti : model/baseline_sonuclar.txt, model/baseline_model.joblib
"""
import csv
import time
from pathlib import Path

import numpy as np
from joblib import dump
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, f1_score

MODEL_DIR = Path(__file__).resolve().parent
DATA = MODEL_DIR / "data"


def load(split):
    rows = list(csv.DictReader(open(DATA / f"{split}.csv", encoding="utf-8")))
    texts = [f"{r['title']} {r['meta_description']} {r['text_content']}" for r in rows]
    labels = [r["category"] for r in rows]
    weights = [float(r["sample_weight"]) for r in rows]
    return texts, labels, weights


def main():
    print("Veri yukleniyor...")
    X_train_text, y_train, w_train = load("train")
    X_val_text, y_val, w_val = load("val")
    X_test_text, y_test, _ = load("test")
    print(f"train={len(y_train)} val={len(y_val)} test={len(y_test)}")

    print("TF-IDF vektorlestirme (kelime + karakter n-gram)...")
    word_vec = TfidfVectorizer(max_features=30000, ngram_range=(1, 2), min_df=2)
    char_vec = TfidfVectorizer(max_features=20000, analyzer="char_wb", ngram_range=(3, 5), min_df=2)

    t0 = time.time()
    Xw_train = word_vec.fit_transform(X_train_text)
    Xc_train = char_vec.fit_transform(X_train_text)
    X_train = hstack([Xw_train, Xc_train]).tocsr()

    Xw_val = word_vec.transform(X_val_text)
    Xc_val = char_vec.transform(X_val_text)
    X_val = hstack([Xw_val, Xc_val]).tocsr()

    Xw_test = word_vec.transform(X_test_text)
    Xc_test = char_vec.transform(X_test_text)
    X_test = hstack([Xw_test, Xc_test]).tocsr()
    print(f"  vektorlestirme: {time.time()-t0:.1f}s, boyut={X_train.shape[1]}")

    print("Model egitiliyor (LogisticRegression, class_weight=balanced)...")
    t0 = time.time()
    clf = LogisticRegression(max_iter=1000, class_weight="balanced", C=1.0, n_jobs=-1)
    clf.fit(X_train, y_train, sample_weight=w_train)
    print(f"  egitim: {time.time()-t0:.1f}s")

    val_pred = clf.predict(X_val)
    test_pred = clf.predict(X_test)

    val_macro_f1 = f1_score(y_val, val_pred, average="macro")
    test_macro_f1 = f1_score(y_test, test_pred, average="macro")
    test_micro_f1 = f1_score(y_test, test_pred, average="micro")

    report = classification_report(y_test, test_pred, zero_division=0)

    out = (
        f"BASELINE — TF-IDF (word+char) + LogisticRegression\n"
        f"{'='*60}\n"
        f"Val macro F1  : {val_macro_f1:.4f}\n"
        f"Test macro F1 : {test_macro_f1:.4f}\n"
        f"Test micro F1 : {test_micro_f1:.4f}\n\n"
        f"Kategori bazli rapor (test):\n{report}\n"
    )
    (MODEL_DIR / "baseline_sonuclar.txt").write_text(out, encoding="utf-8")
    dump({"word_vec": word_vec, "char_vec": char_vec, "clf": clf}, MODEL_DIR / "baseline_model.joblib")

    print(f"\nVal macro F1 : {val_macro_f1:.4f}")
    print(f"Test macro F1: {test_macro_f1:.4f}")
    print(f"Test micro F1: {test_micro_f1:.4f}")
    print(f"Detay: {MODEL_DIR / 'baseline_sonuclar.txt'}")


if __name__ == "__main__":
    main()
