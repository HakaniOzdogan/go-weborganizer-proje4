# -*- coding: utf-8 -*-
"""
Global confident-error relabel — Grup 1'de bulunan catch-all etiketleme
kusurunun (E-ticaret/Sosyal Ag/Video Streaming) TUM 57 kategoride benzer
bir sekilde var olup olmadigini kontrol eder ve varsa duzeltir.

15_group1_fix.py'nin genellestirilmis hali: 3 kategoriyle sinirlamak yerine
TUM veri havuzunu tarar. Ayni esik: model_guven>0.90 VE etiket_guven<0.05.

ISTISNA: category == "Phishing" olan satirlar ASLA kaynak (eski_kategori)
olarak degistirilmez. Neden: phishing siteleri kasitli olarak taklit
ettikleri meshur siteye benziyor -> model yuksek guvenle "Bankacilik" vb.
tahmin eder ama gercek etiket Phishing'dir. Bu, 13_deep_label_cleaning.py'de
de tespit edilen bilinen bir model kor noktasi (flagged phishing'in %27.4'u),
gercek hata degil.

Girdi : model/xlmr_model/, model/data/egitim_temiz3.csv (Grup 1 fix'ten sonra)
Cikti : model/data/egitim_temiz4.csv, model/global_relabel_log.csv
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

MODEL_DIR = Path(__file__).resolve().parent
DATA = MODEL_DIR / "data"
XLMR = MODEL_DIR / "xlmr_model"
INPUT = DATA / "egitim_temiz.csv"
OUT_CLEAN = DATA / "egitim_temiz2.csv"
OUT_LOG = MODEL_DIR / "global_relabel_log.csv"

# 2026-07-22: 57->60 genisleme sonrasi dedektor (model/xlmr_model) HALA
# 57-kategori — Forum/Soru-Cevap, Yemek Tarifleri/Mutfak, Hava Durumu'nu
# HIC BILMIYOR. Bu 3 kategoriye ait dogru etiketli satirlar icin
# label_conf HER ZAMAN ~0 cikar (detektor bu siniflara olasilik uretemez)
# -> confident_error esigini yanlislikla her zaman gecer ve dogru veri
# yanlislikla baska bir kategoriye tasinir. Bu 3'u KAYNAK olarak da
# ISTISNA'ya eklendi (Phishing'deki mantikla ayni: detektorun kor noktasi,
# gercek hata degil).
EXCLUDE_SOURCE_CAT = {
    "Phishing",
    # 2026-07-24: checkpoint-739 (60-kat, 1 epoch) guven kalibrasyonu cok
    # dusuktu (dogru tahminde bile ~0.76, 0.90 esigini hic gecmiyordu) ->
    # detektor v4'e (checkpoint-1404, 57-kat, tam egitilmis, iyi kalibre)
    # geri dondu. v4'un HIC bilmedigi 7 kategori (57->64 arasinda eklenen
    # her sey) istisna tutuldu — bu kategorilerin KENDI ic etiket hatalari
    # bu turda yakalanmayacak (kucuk/yeni kategoriler, kabul edilebilir).
    "Forum / Soru-Cevap", "Yemek Tarifleri / Mutfak", "Hava Durumu",
    "Evcil Hayvan / Hayvanlar", "Siyaset", "Mizah / Eğlenceli İçerik",
    "Restoran / Mekan Rehberi",
}
CONF_MODEL = 0.90
CONF_LABEL = 0.05
MAX_LEN = 256
BATCH = 32
META_RE = re.compile(r"^\[[^\]]*\]\s*")


def main():
    label_map = json.loads((XLMR / "label_map.json").read_text(encoding="utf-8"))
    old_id2cat = {int(k): v for k, v in label_map["id2cat"].items()}
    n_old = len(old_id2cat)

    # Dedektor (model/xlmr_model) HALA eski taksonomide (57-kat) — ama
    # taksonomi.py artik 60 kategori. Eski siniflarin olasiliklarini
    # canonical() ile YENI 60-kat uzayina esleyip topluyoruz (13_deep_
    # label_cleaning.py ile ayni yontem). Yeni 3 kategori (Forum/Yemek/
    # Hava Durumu) eski dedektorde hic yok -> bu sutunlar hep 0 kalir,
    # bu satirlar zaten EXCLUDE_SOURCE_CAT'te oldugu icin sorun degil.
    sys.path.insert(0, str(MODEL_DIR.parent / "scripts"))
    from taxonomy import canonical, CATEGORIES
    new_idx = {c: i for i, c in enumerate(CATEGORIES)}
    id2cat = {i: c for c, i in new_idx.items()}
    old_to_new_col = np.array([new_idx[canonical(old_id2cat[i])] for i in range(n_old)])

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Dedektor model yukleniyor ({device})...")
    tok = AutoTokenizer.from_pretrained(str(XLMR))
    model = AutoModelForSequenceClassification.from_pretrained(str(XLMR)).to(device).eval()

    df = pd.read_csv(INPUT)
    df["text_full"] = (df["title"].fillna("") + " " + df["meta_description"].fillna("")
                       + " " + df["text_content"].fillna(""))
    df["text_det"] = df["text_full"].apply(lambda t: META_RE.sub("", t))
    print(f"Toplam: {len(df)} ornek")

    texts = df["text_det"].tolist()
    probs = np.zeros((len(df), len(CATEGORIES)), dtype=np.float32)
    with torch.no_grad():
        for i in range(0, len(texts), BATCH):
            enc = tok(texts[i:i+BATCH], truncation=True, max_length=MAX_LEN,
                      padding=True, return_tensors="pt").to(device)
            p_old = torch.softmax(model(**enc).logits, dim=-1).cpu().numpy()  # (b, 57)
            for c_old in range(n_old):
                probs[i:i+len(p_old), old_to_new_col[c_old]] += p_old[:, c_old]
            if (i // BATCH) % 100 == 0:
                print(f"  {i}/{len(texts)}")

    valid = df["category"].isin(new_idx).values
    y = df["category"].map(new_idx).fillna(0).astype(int).values
    top_idx = probs.argmax(axis=1)
    top_conf = probs.max(axis=1)
    label_conf = probs[np.arange(len(df)), y]
    disagree = top_idx != y
    not_excluded = ~df["category"].isin(EXCLUDE_SOURCE_CAT).values
    confident_error = valid & disagree & not_excluded & (top_conf > CONF_MODEL) & (label_conf < CONF_LABEL)

    n_fix = int(confident_error.sum())
    print(f"\nDuzeltilecek (confident-error, Phishing haric): {n_fix} / {len(df)}")

    log_rows = []
    idx_fix = np.where(confident_error)[0]
    for i in idx_fix:
        old_cat = df.at[i, "category"]
        new_cat = id2cat[top_idx[i]]
        log_rows.append({
            "domain": df.at[i, "domain"],
            "eski_kategori": old_cat,
            "yeni_kategori": new_cat,
            "model_guven": round(float(top_conf[i]), 3),
            "eski_etiket_guven": round(float(label_conf[i]), 4),
            "label_source": df.at[i, "label_source"],
        })
        df.at[i, "category"] = new_cat

    log_df = pd.DataFrame(log_rows)
    if len(log_df):
        by_old_new = log_df.groupby(["eski_kategori", "yeni_kategori"]).size().sort_values(ascending=False)
        print("\nEn cok tasima yonu (top 25):")
        print(by_old_new.head(25).to_string())
        print("\nEn cok kaynak kategori (nereden cikti en cok):")
        print(log_df["eski_kategori"].value_counts().head(15).to_string())

    df.drop(columns=["text_full", "text_det"]).to_csv(OUT_CLEAN, index=False)
    log_df.to_csv(OUT_LOG, index=False)
    print(f"\nDuzeltilmis veri: {OUT_CLEAN} ({len(df)} satir, {n_fix} etiket degisti)")
    print(f"Log: {OUT_LOG}")


if __name__ == "__main__":
    main()
