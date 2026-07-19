# -*- coding: utf-8 -*-
"""
Faz 1b — DERIN etiket temizligi (guclu-model dedektor).

12_label_cleaning.py zayif bir TF-IDF modeli (F1 0.59) kullaniyordu ve
SADECE heuristik kaynaklara bakiyordu. Bu script, elimizde ZATEN egitilmis
olan onceki XLM-R modelini (model/xlmr_model/, 65-kat, F1 0.677) dedektor
olarak kullanir — cok daha ince yanlis-etiketleri, hem heuristik HEM DE
"dogrulanmis" (UT1/WebSearch) kaynaklarda yakalar. UT1 blocklist'leri
topluluk-bakimli ve bayat/yanlis-kategorili girdiler icerebilir; bunlari
ancak guclu model COK eminse eleriz.

Eski model 65 kategori uretir -> canonical() ile 57'ye eslenir (ayni yeni
kategoriye giden eski siniflarin olasiliklari TOPLANIR). Meta veri etiketi
([sayfa_turu:...]) dedektor girdisinden cikarilir (eski model onu hic
gormedi, egitim dagilimina uymasi icin).

Kaynak-bazli cift esik:
  - heuristik (dogrulanmamis): CONF_OTHER>0.60, CONF_LABEL<0.15 (agresif)
  - dogrulanmis (ut1/llm_search/...): CONF_OTHER>0.85, CONF_LABEL<0.05
    (ihtiyatli — guvenilir kaynagi bozmak icin guclu kanit iste)

Girdi : model/data/egitim_hazir.csv (TUM veri, temizlik oncesi)
        model/xlmr_model/ (dedektor)
Cikti : model/data/egitim_temiz2.csv (derin temizlenmis)
        model/data/supheli_derin.csv (elenenler, incelemeye)
"""
import csv
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

MODEL_DIR = Path(__file__).resolve().parent
DATA = MODEL_DIR / "data"
XLMR = MODEL_DIR / "xlmr_model"
INPUT = DATA / "egitim_hazir.csv"
OUT_CLEAN = DATA / "egitim_temiz2.csv"
OUT_SUSPECT = DATA / "supheli_derin.csv"

sys.path.insert(0, str(MODEL_DIR.parent / "scripts"))
from taxonomy import canonical, CATEGORIES

HEURISTIC = {"heuristic_tr", "heuristic_tranco", "phishing_database"}
# (heuristik, dogrulanmis) -> (CONF_OTHER, CONF_LABEL)
THR = {True: (0.60, 0.15), False: (0.85, 0.05)}
MAX_LEN = 256
BATCH = 32
META_RE = re.compile(r"^\[[^\]]*\]\s*")  # bastaki [sayfa_turu:...] etiketi


def main():
    import json
    label_map = json.loads((XLMR / "label_map.json").read_text(encoding="utf-8"))
    old_id2cat = {int(k): v for k, v in label_map["id2cat"].items()}
    n_old = len(old_id2cat)

    # Eski 65 sinif id -> yeni 57 sinif index eslemesi
    new_cats = CATEGORIES
    new_idx = {c: i for i, c in enumerate(new_cats)}
    old_to_new_col = np.array([new_idx[canonical(old_id2cat[i])] for i in range(n_old)])

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Dedektor model yukleniyor ({device}, {n_old}-kat)...")
    tok = AutoTokenizer.from_pretrained(str(XLMR))
    model = AutoModelForSequenceClassification.from_pretrained(str(XLMR)).to(device).eval()

    df = pd.read_csv(INPUT)
    df["text_full"] = (df["title"].fillna("") + " " + df["meta_description"].fillna("")
                       + " " + df["text_content"].fillna(""))
    # meta etiketini cikar (eski model onu gormedi)
    df["text_det"] = df["text_full"].apply(lambda t: META_RE.sub("", t))
    texts = df["text_det"].tolist()
    print(f"Toplam {len(df)} ornek, dedektor cikarimi basliyor...")

    # 57-kat olasiliklar
    new_proba = np.zeros((len(df), len(new_cats)), dtype=np.float32)
    with torch.no_grad():
        for i in range(0, len(texts), BATCH):
            enc = tok(texts[i:i+BATCH], truncation=True, max_length=MAX_LEN,
                      padding=True, return_tensors="pt").to(device)
            p = torch.softmax(model(**enc).logits, dim=-1).cpu().numpy()  # (b, 65)
            # 65 eski sinif olasiligini 57 yeni sinifa topla
            for c_old in range(n_old):
                new_proba[i:i+len(p), old_to_new_col[c_old]] += p[:, c_old]
            if (i // BATCH) % 50 == 0:
                print(f"  {i}/{len(texts)}")

    y = df["category"].map(new_idx).values
    valid = df["category"].isin(new_idx).values
    top_idx = new_proba.argmax(axis=1)
    top_conf = new_proba.max(axis=1)
    label_conf = new_proba[np.arange(len(df)), np.where(valid, y, 0)]

    is_heur = df["label_source"].isin(HEURISTIC).values
    co = np.where(is_heur, THR[True][0], THR[False][0])
    cl = np.where(is_heur, THR[True][1], THR[False][1])
    suspect = valid & (top_idx != y) & (top_conf > co) & (label_conf < cl)

    n = int(suspect.sum())
    print(f"\nDerin supheli: {n}/{len(df)} (%{100*n/len(df):.1f})")
    heur_n = int((suspect & is_heur).sum())
    ver_n = int((suspect & ~is_heur).sum())
    print(f"  heuristik kaynak: {heur_n} | dogrulanmis kaynak (UT1/websearch): {ver_n}")

    id2new = {i: c for c, i in new_idx.items()}
    susp_by_cat = Counter(df["category"][suspect])
    print("\nEn cok supheli iceren 12 kategori:")
    for cat, cnt in susp_by_cat.most_common(12):
        tot = int((df["category"] == cat).sum())
        print(f"  {cnt:4d}/{tot:4d} (%{100*cnt/tot:4.1f})  {cat}")

    keep = ~suspect
    clean = df[keep].drop(columns=["text_full", "text_det"])
    clean.to_csv(OUT_CLEAN, index=False)

    s = df[suspect].copy()
    s["model_tahmini"] = [id2new[i] for i in top_idx[suspect]]
    s["model_guven"] = top_conf[suspect].round(3)
    s[["domain", "category", "model_tahmini", "model_guven", "label_source"]].to_csv(OUT_SUSPECT, index=False)

    print(f"\nDerin temiz: {int(keep.sum())} satir -> {OUT_CLEAN.name}")
    print(f"Elenen: {n} -> {OUT_SUSPECT.name}")


if __name__ == "__main__":
    main()
