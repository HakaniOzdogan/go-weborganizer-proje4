# -*- coding: utf-8 -*-
"""
Faz 1 — Etiket temizligi (confident-learning / cleanlab mantigi).

Neden: dusuk-F1 kategorilerin cogu "az veri"den degil YANLIS ETIKETLI
veriden kotu. heuristic_tr/heuristic_tranco kaynaklari insan
dogrulamasindan gecmedi — "webhost" kelimesi iceren ama aslinda Hosting
olmayan bir domain egitim setini kirletiyor ve modelin o kategorideki
sinirlarini bozuyor. Pahali XLM-R egitimini (11 saat) KIRLI veride yapmak
israf — once temizle.

Yontem (cleanlab "confident error" tespiti):
  1. Hizli capraz-dogrulamali model (TF-IDF + LogReg, dakikalar) ile her
     ornek icin "gormedigi" (out-of-fold) sinif olasiliklari uret
  2. Bir ornegi SUPHELI say EGER:
       - kaynak heuristik (dogrulanmamis)  VE
       - modelin en yuksek tahmini etiketten FARKLI  VE
       - o farkli sinifa guveni yuksek (>0.75)         VE
       - etiketli sinifa guveni cok dusuk (<0.10)
     -> bu cift kosul (baska yerde cok emin + etikette hic emin degil)
        gercek yanlis-etiketin klasik imzasidir
  3. Yuksek-guvenli kaynaklar (ut1/urlhaus/llm_search/manuel/openphish/
     phishstats) ASLA elenmez — insan/kurum dogrulamasi var
  4. Suphelileri egitimden CIKAR (otomatik yeniden-etiketleme YOK — model
     onyargisini pekistirmemek icin; sadece guruttuyu temizle)

Girdi : model/data/egitim_hazir.csv
Cikti : model/data/egitim_temiz.csv  (suphelisiz)
        model/data/supheli_etiketler.csv  (elenenler, gozden gecirme icin)
"""
import csv
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict

MODEL_DIR = Path(__file__).resolve().parent
DATA = MODEL_DIR / "data"
INPUT = DATA / "egitim_hazir.csv"
OUT_CLEAN = DATA / "egitim_temiz.csv"
OUT_SUSPECT = DATA / "supheli_etiketler.csv"

HEURISTIC_SOURCES = {"heuristic_tr", "heuristic_tranco"}
# 0.75/0.10 ile spot-check yapildi -> yakalananlar ~%100 gercek yanlis-etiket
# (bira->biradim, bulut->buluthukuk gibi kelime tuzaklari). Precision cok
# yuksek oldugu icin esik gevsetildi: heuristik kaynaklar zaten en dusuk
# kalite (sample_weight 0.65), agresif temizlik guvenli.
CONF_OTHER = 0.60   # baska sinifa guven bu esigin ustundeyse
CONF_LABEL = 0.15   # VE etiketli sinifa guven bu esigin altindaysa -> supheli


def main():
    df = pd.read_csv(INPUT)
    df["text"] = (df["title"].fillna("") + " " + df["meta_description"].fillna("")
                  + " " + df["text_content"].fillna(""))
    cats = sorted(df["category"].unique())
    cat2id = {c: i for i, c in enumerate(cats)}
    y = df["category"].map(cat2id).values
    print(f"Toplam: {len(df)} ornek, {len(cats)} kategori")

    print("TF-IDF + capraz-dogrulamali olasilik tahmini (out-of-fold)...")
    vec = TfidfVectorizer(sublinear_tf=True, max_features=40000,
                          ngram_range=(1, 2), min_df=2)
    X = vec.fit_transform(df["text"])
    clf = LogisticRegression(max_iter=1000, C=3.0, class_weight="balanced")
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    proba = cross_val_predict(clf, X, y, cv=skf, method="predict_proba", n_jobs=-1)

    top_idx = proba.argmax(axis=1)
    top_conf = proba.max(axis=1)
    label_conf = proba[np.arange(len(y)), y]

    is_heuristic = df["label_source"].isin(HEURISTIC_SOURCES).values
    disagree = top_idx != y
    suspect = is_heuristic & disagree & (top_conf > CONF_OTHER) & (label_conf < CONF_LABEL)

    n_suspect = int(suspect.sum())
    print(f"\nSupheli (yanlis-etiket adayi): {n_suspect} / {len(df)} "
          f"(%{100*n_suspect/len(df):.1f})")
    print(f"  (sadece heuristik kaynak; yuksek-guvenli kaynaklar korundu)")

    # Kategori bazinda kac supheli — hangi kategoriler en kirli?
    id2cat = {i: c for c, i in cat2id.items()}
    susp_by_cat = Counter(df["category"][suspect])
    print("\nEn cok supheli iceren 12 kategori (bu kategorilerin F1'i temizlikten en cok faydalanir):")
    for cat, n in susp_by_cat.most_common(12):
        total_cat = int((df["category"] == cat).sum())
        print(f"  {n:4d}/{total_cat:4d} (%{100*n/total_cat:4.1f})  {cat}")

    clean = df[~suspect].drop(columns=["text"])
    suspects_df = df[suspect].copy()
    suspects_df["model_tahmini"] = [id2cat[i] for i in top_idx[suspect]]
    suspects_df["model_guven"] = top_conf[suspect].round(3)
    suspects_df = suspects_df[["domain", "category", "model_tahmini", "model_guven",
                               "label_source", "language"]]

    clean.to_csv(OUT_CLEAN, index=False)
    suspects_df.to_csv(OUT_SUSPECT, index=False)
    print(f"\nTemiz veri: {len(clean)} satir -> {OUT_CLEAN.name}")
    print(f"Elenen supheli: {n_suspect} satir -> {OUT_SUSPECT.name}")


if __name__ == "__main__":
    main()
