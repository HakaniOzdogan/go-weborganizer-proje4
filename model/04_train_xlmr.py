# -*- coding: utf-8 -*-
"""
Faz 3 — XLM-RoBERTa-base ince ayari (fine-tuning).

Donanim notu: 4.3GB VRAM'li laptop GPU (RTX 3050 Ti) icin ayarlandi —
kucuk per-device batch + gradient accumulation (efektif batch 32) + fp16
mixed precision + gradient checkpointing. Bu ayarlar olmadan XLM-R-base
bu VRAM'de OOM (out-of-memory) verir.

Kayip fonksiyonu: agirlikli CrossEntropy (class_weight, dengesizlik icin) x
sample_weight (label_source guven agirligi, egitim-plani Faz 0'dan).
focal loss yerine agirlikli CE tercih edildi — daha az hiperparametre,
67 sinifli genis dengesizlikte ayni yonde is goruyor, debug etmesi kolay.

Girdi : model/data/train.csv, val.csv
Cikti : model/xlmr_model/ (checkpoint + tokenizer + label_map.json)
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.metrics import f1_score
from sklearn.utils.class_weight import compute_class_weight
from torch.utils.data import Dataset
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    DataCollatorWithPadding,
    Trainer,
    TrainingArguments,
)
# NOT: EarlyStoppingCallback bilerek kullanilmiyor — checkpoint-1062 (ilk
# 3-epoch kosusu, callback'siz kaydedildi) uzerinden devam ederken
# stateful_callbacks uyumsuzlugu crash'e yol acti (KeyError: 'EarlyStoppingCallback').
# Ilerleme model/04_train_xlmr.py disindan elle (epoch bazli eval_macro_f1 takibiyle)
# izleniyor.

MODEL_DIR = Path(__file__).resolve().parent
DATA = MODEL_DIR / "data"
OUT_DIR = MODEL_DIR / "xlmr_model"
BASE_MODEL = "xlm-roberta-base"
MAX_LEN = 256          # 512 yerine 256 — VRAM tasarrufu, ilk 256 token cogu zaman yeterli sinyali tasiyor
PER_DEVICE_BATCH = 4
GRAD_ACCUM = 8          # efektif batch = 4*8 = 32
LR = 2e-5
# 2026-07-24: 60->64 kategori genislemesi (categorify.org karsilastirmasi:
# Evcil Hayvan/Hayvanlar, Siyaset, Mizah/Eglenceli Icerik, Restoran/Mekan
# Rehberi eklendi; Fotografcilik ve URL Kisaltici dunya capinda dogal uye
# sayisi cok az oldugu icin eklenip sonra cikarildi). WARM_START_FROM = v5
# (60-kat, checkpoint-739, 1 epoch, val F1 0.8829) — v4'ten daha iyi baslangic
# cunku zaten Forum/Yemek Tarifleri/Hava Durumu'nu da biliyor. num_labels
# 60->64 degisti, siniflandirma katmani yine ignore_mismatched_sizes=True ile
# yeniden baslatilacak. EPOCHS 6'da tutuldu, plato gorulunce elle durdurulacak.
EPOCHS = 8  # kullanici talebi: hedef 6'dan 8'e cikarildi, epoch 3'te durup devam
WARM_START_FROM = MODEL_DIR / "xlmr_model_v5_60cat_backup"  # v5 epoch1 (60-kat, val F1 0.8829)
RESUME_FROM = "checkpoints/checkpoint-2361"  # epoch 3 (val 0.867) tamamlandi, devam


def load_split(name, cat2id):
    df = pd.read_csv(DATA / f"{name}.csv")
    df["text"] = (df["title"].fillna("") + " " + df["meta_description"].fillna("")
                  + " " + df["text_content"].fillna(""))
    df["label"] = df["category"].map(cat2id)
    return df


class DomainDataset(Dataset):
    def __init__(self, texts, labels, weights, tokenizer):
        self.enc = tokenizer(list(texts), truncation=True, max_length=MAX_LEN, padding=False)
        self.labels = list(labels)
        self.weights = list(weights)

    def __len__(self):
        return len(self.labels)

    def __getitem__(self, idx):
        item = {k: v[idx] for k, v in self.enc.items()}  # ham liste, padding collator'da
        item["labels"] = int(self.labels[idx])
        item["sample_weight"] = float(self.weights[idx])
        return item


class WeightedPaddingCollator:
    """DataCollatorWithPadding'i sarar — input_ids/attention_mask'i dinamik
    padler, labels ve sample_weight'i ayrica tensor'a cevirir (bunlar
    tokenizer.pad() tarafindan taninan alanlar degil)."""

    def __init__(self, tokenizer):
        self.pad_collator = DataCollatorWithPadding(tokenizer, padding=True)

    def __call__(self, features):
        labels = [f.pop("labels") for f in features]
        weights = [f.pop("sample_weight") for f in features]
        batch = self.pad_collator(features)
        batch["labels"] = torch.tensor(labels, dtype=torch.long)
        batch["sample_weight"] = torch.tensor(weights, dtype=torch.float)
        return batch


class WeightedTrainer(Trainer):
    """CrossEntropy'yi hem sinif agirligi (dengesizlik) hem ornek agirligi
    (label_source guveni) ile carpar."""

    def __init__(self, *args, class_weights=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.class_weights = class_weights

    def compute_loss(self, model, inputs, return_outputs=False, **kwargs):
        sample_weight = inputs.pop("sample_weight")
        labels = inputs.pop("labels")
        outputs = model(**inputs)
        logits = outputs.logits
        loss_fct = nn.CrossEntropyLoss(weight=self.class_weights.to(logits.device), reduction="none")
        per_example_loss = loss_fct(logits, labels)
        loss = (per_example_loss * sample_weight).mean()
        return (loss, outputs) if return_outputs else loss


def compute_metrics(eval_pred):
    logits, labels = eval_pred
    preds = np.argmax(logits, axis=-1)
    return {
        "macro_f1": f1_score(labels, preds, average="macro"),
        "micro_f1": f1_score(labels, preds, average="micro"),
    }


def main():
    if not torch.cuda.is_available():
        print("UYARI: CUDA yok, CPU'da egitim cok yavas olacak.")

    sys.path.insert(0, str(MODEL_DIR.parent / "scripts"))
    from taxonomy import CATEGORIES
    cat2id = {c: i for i, c in enumerate(CATEGORIES)}
    id2cat = {i: c for c, i in cat2id.items()}

    print("Veri yukleniyor...")
    train_df = load_split("train", cat2id)
    val_df = load_split("val", cat2id)

    print("Sinif agirliklari hesaplaniyor (dengesizlik icin)...")
    present_labels = sorted(train_df["label"].unique())
    cw = compute_class_weight("balanced", classes=np.array(present_labels), y=train_df["label"].values)
    class_weights = torch.ones(len(CATEGORIES), dtype=torch.float)
    for lbl, w in zip(present_labels, cw):
        class_weights[lbl] = w

    if WARM_START_FROM.exists():
        print(f"Tokenizer + model yukleniyor (WARM START): {WARM_START_FROM}")
        tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)
        model = AutoModelForSequenceClassification.from_pretrained(
            str(WARM_START_FROM), num_labels=len(CATEGORIES), ignore_mismatched_sizes=True
        )
    else:
        print(f"Tokenizer + model yukleniyor: {BASE_MODEL}")
        tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)
        model = AutoModelForSequenceClassification.from_pretrained(
            BASE_MODEL, num_labels=len(CATEGORIES)
        )
    model.gradient_checkpointing_enable()  # VRAM tasarrufu (compute karsiligi)

    train_ds = DomainDataset(train_df["text"], train_df["label"], train_df["sample_weight"], tokenizer)
    val_ds = DomainDataset(val_df["text"], val_df["label"], val_df["sample_weight"], tokenizer)

    args = TrainingArguments(
        output_dir=str(OUT_DIR / "checkpoints"),
        per_device_train_batch_size=PER_DEVICE_BATCH,
        per_device_eval_batch_size=PER_DEVICE_BATCH * 2,
        gradient_accumulation_steps=GRAD_ACCUM,
        num_train_epochs=EPOCHS,
        learning_rate=LR,
        warmup_ratio=0.1,
        weight_decay=0.01,
        fp16=torch.cuda.is_available(),
        remove_unused_columns=False,  # sample_weight ozel alanini korumak icin
        eval_strategy="epoch",
        save_strategy="epoch",
        save_total_limit=2,
        load_best_model_at_end=True,
        metric_for_best_model="macro_f1",
        logging_steps=50,
        report_to=[],
    )

    trainer = WeightedTrainer(
        model=model, args=args,
        train_dataset=train_ds, eval_dataset=val_ds,
        compute_metrics=compute_metrics,
        class_weights=class_weights,
        data_collator=WeightedPaddingCollator(tokenizer),
    )

    # RESUME_FROM bos ise "OUT_DIR / ''" == OUT_DIR'in KENDISI olur (Path
    # davranisi) ve OUT_DIR zaten vardir (eski modelin final dosyalarini
    # icerir) -> yanlislikla "resume" tetiklenip trainer_state.json/
    # optimizer.pt aramaya calisir ve hata verir. Bos string'i acikca ele.
    resume = None
    if RESUME_FROM:
        resume_path = OUT_DIR / RESUME_FROM
        resume = str(resume_path) if resume_path.exists() else None
    if resume:
        print(f"Checkpoint'ten devam ediliyor: {resume}")
    else:
        print("Sifirdan egitim baslatiliyor (resume yok).")

    print(f"Egitim basliyor: {len(train_ds)} ornek, hedef {EPOCHS} epoch, efektif batch={PER_DEVICE_BATCH*GRAD_ACCUM}")
    t0 = time.time()
    trainer.train(resume_from_checkpoint=resume)
    print(f"Egitim tamamlandi: {(time.time()-t0)/60:.1f} dakika")

    OUT_DIR.mkdir(exist_ok=True)
    trainer.save_model(str(OUT_DIR))
    tokenizer.save_pretrained(str(OUT_DIR))
    with open(OUT_DIR / "label_map.json", "w", encoding="utf-8") as f:
        json.dump({"id2cat": id2cat, "cat2id": cat2id}, f, ensure_ascii=False, indent=2)

    metrics = trainer.evaluate()
    print("Final val metrikleri:", metrics)
    print(f"Model kaydedildi: {OUT_DIR}")


if __name__ == "__main__":
    main()
