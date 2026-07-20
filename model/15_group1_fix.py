# -*- coding: utf-8 -*-
"""
Grup 1 duzeltme — catch-all etiketleme kusuru.

14_group1_audit.py bulgusunun kanitladigi sey: "E-ticaret / Elektronik" ve
"Sosyal Ag / Topluluk" kategorileri orijinal UT1-tabanli etiketlemede genel
bir "online magaza" / "topluluk sitesi" cop-kutusu gibi kullanilmis; site
gercekte hangi konuda oldugu (tutun, silah, ebeveynlik, flort, yatirim...)
kontrol edilmemis. Bu, GERCEK etiket hatasi (sinir bulanikligi degil) —
model %90+ guvenle dogru kategoriyi tahmin ediyor, etiket guveni ~%0.

Video Streaming'de ayni desenin bir alt-versiyonu var: radyo/ses-yayin
siteleri (video degil ses) "Video Streaming" diye etiketlenmis, gercek
kategorisi Muzik.

Bu script FULL veri havuzunu (egitim_temiz2.csv) tarar, guven-esikli
confident-error tespiti yapar ve etiketi model tahminine gore DUZELTIR
(siler degil — cunku bu ornekler baska bir kategoriye gercekten ait,
veri kaybetmek yerine dogru yere tasimak daha degerli).

Esik: model_guven > 0.90 VE etiket_guven < 0.05 (13_deep_label_cleaning.py
ile ayni mantik, ama SIL degil RELABEL).

Girdi : model/xlmr_model/ (yeni final model, dedektor), model/data/egitim_temiz2.csv
Cikti : model/data/egitim_temiz3.csv (duzeltilmis), model/grup1_duzeltme_log.csv
"""
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

MODEL_DIR = Path(__file__).resolve().parent
DATA = MODEL_DIR / "data"
XLMR = MODEL_DIR / "xlmr_model"
INPUT = DATA / "egitim_temiz2.csv"
OUT_CLEAN = DATA / "egitim_temiz3.csv"
OUT_LOG = MODEL_DIR / "grup1_duzeltme_log.csv"

TARGET_CATS = ["E-ticaret / Elektronik", "Sosyal Ağ / Topluluk", "Video Streaming"]
CONF_MODEL = 0.90
CONF_LABEL = 0.05
MAX_LEN = 256
BATCH = 32
META_RE = re.compile(r"^\[[^\]]*\]\s*")


def main():
    label_map = json.loads((XLMR / "label_map.json").read_text(encoding="utf-8"))
    cat2id = label_map["cat2id"]
    id2cat = {int(k): v for k, v in label_map["id2cat"].items()}

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Dedektor model yukleniyor ({device})...")
    tok = AutoTokenizer.from_pretrained(str(XLMR))
    model = AutoModelForSequenceClassification.from_pretrained(str(XLMR)).to(device).eval()

    df = pd.read_csv(INPUT)
    df["text_full"] = (df["title"].fillna("") + " " + df["meta_description"].fillna("")
                       + " " + df["text_content"].fillna(""))
    df["text_det"] = df["text_full"].apply(lambda t: META_RE.sub("", t))

    target_mask = df["category"].isin(TARGET_CATS)
    idx_target = df.index[target_mask].tolist()
    print(f"Hedef kategorilerde toplam: {len(idx_target)} ornek")

    texts = df.loc[idx_target, "text_det"].tolist()
    probs = np.zeros((len(texts), len(cat2id)), dtype=np.float32)
    with torch.no_grad():
        for i in range(0, len(texts), BATCH):
            enc = tok(texts[i:i+BATCH], truncation=True, max_length=MAX_LEN,
                      padding=True, return_tensors="pt").to(device)
            p = torch.softmax(model(**enc).logits, dim=-1).cpu().numpy()
            probs[i:i+len(p)] = p
            if (i // BATCH) % 20 == 0:
                print(f"  {i}/{len(texts)}")

    y = df.loc[idx_target, "category"].map(cat2id).values
    top_idx = probs.argmax(axis=1)
    top_conf = probs.max(axis=1)
    label_conf = probs[np.arange(len(y)), y]
    disagree = top_idx != y
    confident_error = disagree & (top_conf > CONF_MODEL) & (label_conf < CONF_LABEL)

    n_fix = int(confident_error.sum())
    print(f"\nDuzeltilecek (confident-error): {n_fix} / {len(idx_target)}")

    log_rows = []
    for local_i, global_i in enumerate(idx_target):
        if confident_error[local_i]:
            old_cat = df.at[global_i, "category"]
            new_cat = id2cat[top_idx[local_i]]
            log_rows.append({
                "domain": df.at[global_i, "domain"],
                "eski_kategori": old_cat,
                "yeni_kategori": new_cat,
                "model_guven": round(float(top_conf[local_i]), 3),
                "eski_etiket_guven": round(float(label_conf[local_i]), 4),
            })
            df.at[global_i, "category"] = new_cat

    by_old_new = pd.DataFrame(log_rows).groupby(["eski_kategori", "yeni_kategori"]).size() \
        .sort_values(ascending=False) if log_rows else None
    if by_old_new is not None:
        print("\nEn cok tasima yonu:")
        print(by_old_new.head(20).to_string())

    df.drop(columns=["text_full", "text_det"]).to_csv(OUT_CLEAN, index=False)
    pd.DataFrame(log_rows).to_csv(OUT_LOG, index=False)
    print(f"\nDuzeltilmis veri: {OUT_CLEAN} ({len(df)} satir, {n_fix} etiket degisti)")
    print(f"Log: {OUT_LOG}")


if __name__ == "__main__":
    main()
