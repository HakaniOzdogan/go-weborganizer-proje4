# -*- coding: utf-8 -*-
"""
Grup 1 tanisi — sinir bulanikligi kategorileri.

Test raporunda en cok karisan ciftlerin ortak paydasi 5 kategori:
E-ticaret/Elektronik, Sosyal Ag/Topluluk, Video Streaming,
Blog/Kisisel Yayincilik, Muhasebe/Vergi.

Bu script YENI egitilmis final modeli (model/xlmr_model/, kendi egitim
verisiyle) dedektor olarak kullanip TRAIN setindeki bu 5 kategoriye ait
ornekleri tarar. Amac: dusuk F1'in nedeni
  (a) egitim verisindeki gercek etiket gurultusu mu (duzeltilebilir)
  (b) yoksa domain'in gercekten iki kategoriye de ait olabilecegi
      genuine sinir bulaniklixgi mi (veri temizligiyle cozulmez, ayirici
      sinyal/orneklem gerekir)
ayirt etmek. Cikti: her kategori icin en yuksek-guvenli anlasmazlik
ornekleri, elle spot-check icin.

Girdi : model/xlmr_model/, model/data/train.csv
Cikti : model/grup1_supheli.csv
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

MODEL_DIR = Path(__file__).resolve().parent
DATA = MODEL_DIR / "data"
XLMR = MODEL_DIR / "xlmr_model"
OUT = MODEL_DIR / "grup1_supheli.csv"

GROUP1 = [
    "E-ticaret / Elektronik",
    "Sosyal Ağ / Topluluk",
    "Video Streaming",
    "Blog / Kişisel Yayıncılık",
    "Muhasebe / Vergi",
]
MAX_LEN = 256
BATCH = 32
TOP_N_PER_CAT = 25  # her kategoriden en yuksek-guvenli anlasmazlik


def main():
    label_map = json.loads((XLMR / "label_map.json").read_text(encoding="utf-8"))
    cat2id = label_map["cat2id"]
    id2cat = {int(k): v for k, v in label_map["id2cat"].items()}

    device = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(str(XLMR))
    model = AutoModelForSequenceClassification.from_pretrained(str(XLMR)).to(device).eval()

    df = pd.read_csv(DATA / "train.csv")
    df = df[df["category"].isin(GROUP1)].reset_index(drop=True)
    df["text"] = (df["title"].fillna("") + " " + df["meta_description"].fillna("")
                  + " " + df["text_content"].fillna(""))
    print(f"Grup 1 train ornegi: {len(df)}")

    texts = df["text"].tolist()
    probs_all = np.zeros((len(df), len(cat2id)), dtype=np.float32)
    with torch.no_grad():
        for i in range(0, len(texts), BATCH):
            enc = tok(texts[i:i+BATCH], truncation=True, max_length=MAX_LEN,
                      padding=True, return_tensors="pt").to(device)
            p = torch.softmax(model(**enc).logits, dim=-1).cpu().numpy()
            probs_all[i:i+len(p)] = p
            if (i // BATCH) % 20 == 0:
                print(f"  {i}/{len(texts)}")

    y = df["category"].map(cat2id).values
    top_idx = probs_all.argmax(axis=1)
    top_conf = probs_all.max(axis=1)
    label_conf = probs_all[np.arange(len(df)), y]
    disagree = top_idx != y

    df["model_tahmini"] = [id2cat[i] for i in top_idx]
    df["model_guven"] = top_conf.round(3)
    df["etiket_guven"] = label_conf.round(3)
    df["anlasma"] = ~disagree

    rows = []
    for cat in GROUP1:
        sub = df[(df["category"] == cat) & disagree].copy()
        sub = sub.sort_values("model_guven", ascending=False).head(TOP_N_PER_CAT)
        rows.append(sub)
        n_disagree = int((df["category"] == cat).values.sum() and (df[df["category"] == cat]["anlasma"] == False).sum())
        n_total = int((df["category"] == cat).sum())
        print(f"{cat:30s} anlasmazlik: {n_disagree}/{n_total} (%{100*n_disagree/n_total:.1f})")

    out_df = pd.concat(rows, ignore_index=True)
    out_df[["domain", "category", "model_tahmini", "model_guven", "etiket_guven", "label_source"]].to_csv(
        OUT, index=False)
    print(f"\nYazildi: {OUT} ({len(out_df)} satir, elle spot-check icin)")


if __name__ == "__main__":
    main()
