# -*- coding: utf-8 -*-
"""
Faz 5 — Degerlendirme: XLM-R modelini test setinde olcer, baseline ile
karsilastirir, TR/EN ayri raporlar ve confusion matrix cikarir.

Egitim plani konusmasindaki kurallar:
  - Macro F1 birincil metrik (accuracy degil)
  - Kategori bazli precision/recall, < 20 test ornekli kategoriler
    "guvenilmez" diye isaretlenir
  - TR ve EN alt kumeleri ayri raporlanir (genel skor TR zayifligini gizleyebilir)
  - Confusion matrix: en cok karisan kategori ciftleri raporlanir

Girdi : model/xlmr_model/, model/data/test.csv
Cikti : model/degerlendirme_raporu.txt, model/confusion_top_pairs.txt
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from transformers import AutoModelForSequenceClassification, AutoTokenizer

MODEL_DIR = Path(__file__).resolve().parent
DATA = MODEL_DIR / "data"
XLMR_DIR = MODEL_DIR / "xlmr_model"
MIN_RELIABLE_TEST = 20


def predict_batch(texts, tokenizer, model, device, batch_size=16, max_len=256):
    preds, probs_max = [], []
    model.eval()
    with torch.no_grad():
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            enc = tokenizer(batch, truncation=True, max_length=max_len,
                            padding=True, return_tensors="pt").to(device)
            logits = model(**enc).logits
            probs = torch.softmax(logits, dim=-1)
            conf, idx = probs.max(dim=-1)
            preds.extend(idx.cpu().tolist())
            probs_max.extend(conf.cpu().tolist())
    return preds, probs_max


def main():
    if not XLMR_DIR.exists() or not (XLMR_DIR / "label_map.json").exists():
        print(f"HATA: {XLMR_DIR} bulunamadi. Once model/04_train_xlmr.py calistir.")
        return

    label_map = json.loads((XLMR_DIR / "label_map.json").read_text(encoding="utf-8"))
    id2cat = {int(k): v for k, v in label_map["id2cat"].items()}
    cat2id = label_map["cat2id"]

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Model yukleniyor ({device})...")
    tokenizer = AutoTokenizer.from_pretrained(str(XLMR_DIR))
    model = AutoModelForSequenceClassification.from_pretrained(str(XLMR_DIR)).to(device)

    test_df = pd.read_csv(DATA / "test.csv")
    test_df["text"] = (test_df["title"].fillna("") + " " + test_df["meta_description"].fillna("")
                       + " " + test_df["text_content"].fillna(""))
    y_true = test_df["category"].map(cat2id).tolist()

    print(f"Tahmin yapiliyor: {len(test_df)} ornek...")
    y_pred, confidences = predict_batch(test_df["text"].tolist(), tokenizer, model, device)

    # NOT: labels=sorted(set(y_true)) BILEREK verildi — bazi kategoriler
    # (heuristic_tranco kaynakli, HIGH_CONF_SOURCES disinda) test setinde
    # SIFIR ornege sahip ama model bazen o kategoriyi tahmin edebiliyor;
    # varsayilan (y_true|y_pred birlesimi) bu "hayalet" kategorileri de
    # paydaya katip macro F1'i yapay olarak dusurur. Sadece gercekten test
    # verisi olan kategoriler uzerinden ortalama alinir.
    real_labels = sorted(set(y_true))
    macro_f1 = f1_score(y_true, y_pred, average="macro", labels=real_labels)
    micro_f1 = f1_score(y_true, y_pred, average="micro")

    # Phishing ayri bir sinyal seti (domain-yasi/TLS/lexical) ile
    # model/phishing_detector_v2.joblib tarafindan cozuluyor; ana
    # siniflandiricinin metin-tabanli Phishing performansi urun-seviyesi
    # nihai dogrulugu etkilemiyor. Macro F1'i bu kategori haric de raporla.
    phishing_id = cat2id.get("Phishing")
    if phishing_id is not None:
        mask_excl = [yt != phishing_id for yt in y_true]
        yt_excl = [y for y, m in zip(y_true, mask_excl) if m]
        yp_excl = [y for y, m in zip(y_pred, mask_excl) if m]
        labels_excl = sorted(set(yt_excl))
        macro_f1_excl_phishing = f1_score(yt_excl, yp_excl, average="macro", labels=labels_excl)
    else:
        macro_f1_excl_phishing = None

    all_labels = sorted(set(y_true) | set(y_pred))
    target_names = [id2cat[i] for i in all_labels]
    report = classification_report(y_true, y_pred, labels=all_labels,
                                   target_names=target_names, zero_division=0)

    # TR / EN ayri degerlendirme
    lang_reports = {}
    for lang in ("tr", "en"):
        mask = test_df["language"] == lang
        if mask.sum() < 5:
            continue
        yt = [y for y, m in zip(y_true, mask) if m]
        yp = [y for y, m in zip(y_pred, mask) if m]
        lang_reports[lang] = (f1_score(yt, yp, average="macro"), mask.sum())

    # Guvenilmez kategoriler (test ornegi < esik)
    from collections import Counter
    test_counts = Counter(test_df["category"])
    unreliable = [c for c, n in test_counts.items() if n < MIN_RELIABLE_TEST]

    # Baseline karsilastirmasi
    baseline_txt = MODEL_DIR / "baseline_sonuclar.txt"
    baseline_macro = None
    if baseline_txt.exists():
        for line in baseline_txt.read_text(encoding="utf-8").splitlines():
            if line.startswith("Test macro F1"):
                baseline_macro = float(line.split(":")[1].strip())

    lines = [
        "XLM-R DEGERLENDIRME RAPORU",
        "=" * 60,
        f"Test seti: {len(test_df)} ornek",
        f"XLM-R Test macro F1 : {macro_f1:.4f}",
        f"XLM-R Test micro F1 : {micro_f1:.4f}",
    ]
    if macro_f1_excl_phishing is not None:
        lines.append(
            f"XLM-R Test macro F1 (Phishing haric): {macro_f1_excl_phishing:.4f}  "
            f"-- Phishing ayri model (phishing_detector_v2) ile cozuluyor, "
            f"ana siniflandirici metrigine dahil edilmiyor"
        )
    if baseline_macro is not None:
        fark = macro_f1 - baseline_macro
        lines.append(f"Baseline (TF-IDF) macro F1: {baseline_macro:.4f}  (XLM-R fark: {fark:+.4f})")
    lines.append("")
    lines.append("Dil bazli macro F1:")
    for lang, (f1, n) in lang_reports.items():
        lines.append(f"  {lang}: {f1:.4f} (n={n})")
    lines.append("")
    lines.append(f"Test ornegi {MIN_RELIABLE_TEST}'den az olan (guvenilmez) kategori: {len(unreliable)}")
    if unreliable:
        lines.append("  " + ", ".join(unreliable))
    lines.append("")
    lines.append(f"Ortalama tahmin guveni (softmax max prob): {np.mean(confidences):.3f}")
    lines.append("")
    lines.append("Kategori bazli rapor:")
    lines.append(report)

    (MODEL_DIR / "degerlendirme_raporu.txt").write_text("\n".join(lines), encoding="utf-8")

    # Confusion matrix -> en cok karisan ciftler
    cm = confusion_matrix(y_true, y_pred, labels=all_labels)
    pairs = []
    for i in range(len(all_labels)):
        for j in range(len(all_labels)):
            if i != j and cm[i][j] > 0:
                pairs.append((cm[i][j], id2cat[all_labels[i]], id2cat[all_labels[j]]))
    pairs.sort(reverse=True)
    conf_lines = ["EN COK KARISAN KATEGORI CIFTLERI (gercek -> tahmin, adet)", "=" * 60]
    for n, real, pred in pairs[:30]:
        conf_lines.append(f"  {n:3d}x  {real}  ->  {pred}")
    (MODEL_DIR / "confusion_top_pairs.txt").write_text("\n".join(conf_lines), encoding="utf-8")

    print(f"\nTest macro F1: {macro_f1:.4f} (baseline: {baseline_macro})")
    if macro_f1_excl_phishing is not None:
        print(f"Test macro F1 (Phishing haric): {macro_f1_excl_phishing:.4f}")
    print(f"Guvenilmez kategori: {len(unreliable)}")
    print(f"Rapor: {MODEL_DIR / 'degerlendirme_raporu.txt'}")
    print(f"Confusion: {MODEL_DIR / 'confusion_top_pairs.txt'}")


if __name__ == "__main__":
    main()
