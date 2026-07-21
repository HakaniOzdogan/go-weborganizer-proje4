# -*- coding: utf-8 -*-
"""
Domain Kategorilendirme Paneli — egitilen XLM-R modelini gosterip
kullanmak icin yerel web arayuzu.

Kullanim:
    python panel/app.py
    -> tarayicida http://127.0.0.1:8000 ac

Iki girdi modu:
  1. URL: sayfa requests+BeautifulSoup ile canli cekilir, title/meta/metin
     cikarilir (Crawl4AI'nin agir Playwright bagimliligi olmadan, hafif
     bir versiyon — demo panel icin yeterli)
  2. Metin: dogrudan yapistirilan metin siniflandirilir (crawl gerekmez)

Phishing tespiti hibrit calisir (2026-07-18 — bkz. model/phishing_degerlendirme_v2.txt):
XLM-R icerik modeli phishing sayfalarini taklit ettikleri markanin
kategorisine (Kumar/Bahis, Kariyer/Is Bulma) yonlendiriyordu (F1 0.05).
Ayri bir v2 dedektor (model/phishing_detector_v2.joblib, F1 0.886, XGBoost)
domain-string'i + karakter n-gram + WHOIS domain yasi + TLS sertifika
yasini birlestirir. Panel CANLI URL kontrolunde WHOIS/sertifikayi anlik
sorgular (offline toplu etiketlemede 37k domain icin imkansizdi — 1-2
saniyelik gecikme tek domain icin kabul edilebilir). Esigi gecerse
"Phishing" tahminini listenin basina cikarir; gecmezse XLM-R'in normal
siralamasi degismeden gosterilir.
"""
import json
import math
import socket
import ssl
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import joblib
import requests
import torch
import uvicorn
import whois
from bs4 import BeautifulSoup
from cryptography import x509
from cryptography.hazmat.backends import default_backend
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
from playwright.sync_api import sync_playwright
from pydantic import BaseModel
from transformers import AutoModelForSequenceClassification, AutoTokenizer

BASE = Path(__file__).resolve().parent.parent
MODEL_DIR = BASE / "model" / "xlmr_model"
PHISHING_MODEL_PATH = BASE / "model" / "phishing_detector_v2.joblib"
MAX_LEN = 256
FETCH_TIMEOUT = 10
WHOIS_TIMEOUT = 6

app = FastAPI(title="Domain Kategorilendirme Paneli")

print("Model yukleniyor...")
tokenizer = AutoTokenizer.from_pretrained(str(MODEL_DIR))
model = AutoModelForSequenceClassification.from_pretrained(str(MODEL_DIR))
model.eval()
device = "cuda" if torch.cuda.is_available() else "cpu"
model.to(device)

label_map = json.loads((MODEL_DIR / "label_map.json").read_text(encoding="utf-8"))
id2cat = {int(k): v for k, v in label_map["id2cat"].items()}
print(f"Model hazir ({device}), {len(id2cat)} kategori.")

phishing_bundle = None
charngram_bundle = None
if PHISHING_MODEL_PATH.exists():
    phishing_bundle = joblib.load(PHISHING_MODEL_PATH)
    print(f"Phishing dedektoru v2 hazir (esik={phishing_bundle['threshold']:.3f}, "
          f"F1=0.886 — bkz. model/phishing_degerlendirme_v2.txt).")
    cg_path = Path(phishing_bundle.get("charngram_model", ""))
    if cg_path.exists():
        charngram_bundle = joblib.load(cg_path)
else:
    print("UYARI: phishing_detector_v2.joblib yok — phishing hibrit katmani devre disi.")

# --- Phishing ozellik cikarimi (model/06_phishing_features.py ile birebir ayni
# mantik — dosya adi rakamla basladigi icin modul olarak import edilemiyor,
# bu yuzden kucuk, bagimsiz bir kopya burada tutuluyor) ---
SUSPICIOUS_TLDS = {
    "tk", "ml", "ga", "cf", "gq", "xyz", "top", "click", "link", "loan",
    "work", "party", "review", "download", "racing", "win", "bid", "men",
    "date", "stream", "accountant", "science", "faith", "cricket", "trade",
}
PHISHING_KEYWORDS = [
    "login", "signin", "secure", "verify", "verification", "account",
    "update", "confirm", "wallet", "support", "billing", "webscr", "cmd",
    "giris", "dogrula", "hesap", "guvenlik", "sifre", "onay", "destek",
    "odeme", "kimlik", "banka", "kart",
]
FREE_HOSTING_PLATFORMS = (
    "000webhostapp.com", "000webhost.com", "weebly.com", "weeblysite.com",
    "pages.dev", "workers.dev", "github.io", "netlify.app", "vercel.app",
    "glitch.me", "firebaseapp.com", "web.app", "herokuapp.com", "repl.co",
    "blogspot.com", "wixsite.com", "sites.google.com", "godaddysites.com",
    "yolasite.com", "webflow.io",
)
WORD_RE = re.compile(r"[a-z0-9]+")
_SECOND_LEVELS = {"co", "com", "org", "net", "gov", "edu", "ac", "mil", "gen",
                  "web", "info", "biz", "or", "ne"}


def _domain_age_days(domain: str) -> float | None:
    try:
        w = whois.whois(domain)
        cd = w.creation_date
        if isinstance(cd, list):
            cd = cd[0] if cd else None
        if cd is None:
            return None
        if cd.tzinfo is None:
            cd = cd.replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - cd).days
    except Exception:
        return None


def _cert_age_days(domain: str) -> float | None:
    try:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        with socket.create_connection((domain, 443), timeout=WHOIS_TIMEOUT) as sock:
            with ctx.wrap_socket(sock, server_hostname=domain) as ssock:
                der = ssock.getpeercert(binary_form=True)
        cert = x509.load_der_x509_certificate(der, default_backend())
        return (datetime.now(timezone.utc) - cert.not_valid_before_utc).days
    except Exception:
        return None


def _entropy(s: str) -> float:
    if not s:
        return 0.0
    n = len(s)
    return -sum((c / n) * math.log2(c / n) for c in Counter(s).values())


def _levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (0 if ca == cb else 1))
        prev = cur
    return prev[-1]


def _registrable_label(domain: str) -> str:
    labels = domain.split(".")
    if len(labels) >= 3 and labels[-2] in _SECOND_LEVELS:
        return labels[-3]
    return labels[-2] if len(labels) >= 2 else labels[0]


_top_brands: list[str] = []
if phishing_bundle:
    try:
        import zipfile
        with zipfile.ZipFile(BASE / "data" / "tranco" / "top-1m.csv.zip") as z:
            with z.open(z.namelist()[0]) as f:
                for i, line in enumerate(f):
                    if i >= 500:
                        break
                    _, _, dom = line.decode("utf-8").strip().partition(",")
                    label = dom.split(".")[0]
                    if len(label) >= 4:
                        _top_brands.append(label)
    except Exception as e:
        print(f"UYARI: marka listesi yuklenemedi ({e}) — brand_min_dist ozelligi devre disi kalacak.")


def phishing_score(domain: str) -> dict | None:
    """v2 dedektor: sozluksel + char n-gram + CANLI WHOIS/TLS sorgusu.
    Toplu 37k domain icin WHOIS imkansizdi (rate-limit + ~12 saat), ama
    tek bir canli URL kontrolu icin 1-2 saniyelik ek gecikme kabul
    edilebilir — ve domain yasi tam olarak modelin en guclu ozelligi
    (bkz. phishing_degerlendirme_v2.txt: domain_age_days_reported #1 onem)."""
    if not phishing_bundle:
        return None
    domain = domain.lower()
    if domain.startswith("www."):
        domain = domain[4:]
    label = _registrable_label(domain)
    tld = domain.split(".")[-1]
    n_digits = sum(c.isdigit() for c in domain)

    best_dist = 99
    if 4 <= len(label) <= 20:
        for b in _top_brands:
            if abs(len(b) - len(label)) > 3:
                continue
            d = _levenshtein(label, b)
            if d < best_dist and b != label:
                best_dist = d

    kw_hits = sum(1 for k in PHISHING_KEYWORDS if k in domain)
    is_free_hosting = 1 if any(
        domain.endswith(fh) or f".{fh}" in domain for fh in FREE_HOSTING_PLATFORMS
    ) else 0

    charngram_proba = float("nan")
    if charngram_bundle:
        vec = charngram_bundle["vectorizer"].transform([domain])
        charngram_proba = float(charngram_bundle["model"].predict_proba(vec)[0][1])

    domain_age = _domain_age_days(domain)
    cert_age = _cert_age_days(domain)

    feats = {
        "len_domain": len(domain), "len_label": len(label),
        "n_dots": domain.count("."), "n_hyphens": domain.count("-"),
        "n_digits": n_digits, "digit_ratio": n_digits / max(len(domain), 1),
        "entropy": round(_entropy(domain), 3), "n_words": len(WORD_RE.findall(domain)),
        "suspicious_tld": 1 if tld in SUSPICIOUS_TLDS else 0,
        "is_punycode": 1 if "xn--" in domain else 0,
        "keyword_hits": kw_hits, "has_keyword": 1 if kw_hits > 0 else 0,
        "brand_min_dist": best_dist, "near_brand_typosquat": 1 if best_dist <= 2 else 0,
        "starts_with_digit": 1 if domain[:1].isdigit() else 0,
        "subdomain_depth": max(domain.count(".") - 1, 0),
        "is_free_hosting": is_free_hosting,
        "charngram_proba": charngram_proba,
        "domain_age_days": domain_age if domain_age is not None else float("nan"),
        "cert_age_days": cert_age if cert_age is not None else float("nan"),
        "domain_age_days_reported": float("nan"),  # sadece PhishStats toplu verisinde var, canli sorguda yok
    }
    row = [[feats[f] for f in phishing_bundle["features"]]]
    proba = float(phishing_bundle["model"].predict_proba(row)[0][1])
    return {"proba": proba, "domain_age_days": domain_age, "cert_age_days": cert_age,
            "is_free_hosting": bool(is_free_hosting)}


class TextRequest(BaseModel):
    text: str


class UrlRequest(BaseModel):
    url: str


# Basit requests+BeautifulSoup cekimi JS-render'li (login-duvari OLMAYAN)
# sitelerde bos/kisa govde metni doner — bu esigin altinda Playwright
# fallback'i denenir. Auth-duvarli siteler (Facebook vb.) icin fallback
# yine ayni login ekranini gorur (JS calissa da icerik giris yapmadan
# gosterilmiyor) — bu durumu ayirmak icin asagida LOGIN_WALL_KEYWORDS
# ile ayri bir tespit yapilir.
MIN_WORDS_SIMPLE = 60
LOGIN_WALL_KEYWORDS = [
    "giriş yap", "şifre", "kaydol", "hesap oluştur", "şifremi unuttum",
    "log in", "sign in", "sign up", "password", "forgot password",
    "create account", "log into", "you must be logged in",
]


def _extract_from_html(html: str) -> tuple[str, str, str]:
    soup = BeautifulSoup(html, "html.parser")
    title = (soup.title.string or "").strip() if soup.title else ""
    meta_tag = soup.find("meta", attrs={"name": "description"})
    meta_desc = meta_tag.get("content", "").strip() if meta_tag else ""
    for tag in soup(["script", "style", "nav", "footer", "noscript"]):
        tag.decompose()
    body_text = soup.get_text(separator=" ", strip=True)
    body_text = re.sub(r"\s{2,}", " ", body_text)[:5000]
    return title, meta_desc, body_text


def _fetch_playwright(url: str) -> tuple[str, str, str]:
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            page = browser.new_page(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) DomainPanel/1.0")
            page.goto(url, timeout=FETCH_TIMEOUT * 1000, wait_until="domcontentloaded")
            page.wait_for_timeout(1500)  # client-side render icin kisa bekleme
            html = page.content()
        finally:
            browser.close()
    return _extract_from_html(html)


def fetch_page(url: str) -> dict:
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) DomainPanel/1.0"}
    resp = requests.get(url, headers=headers, timeout=FETCH_TIMEOUT)
    resp.raise_for_status()
    title, meta_desc, body_text = _extract_from_html(resp.text)

    used_playwright = False
    if len(body_text.split()) < MIN_WORDS_SIMPLE:
        try:
            pw_title, pw_meta, pw_body = _fetch_playwright(url)
            if len(pw_body.split()) > len(body_text.split()):
                title, meta_desc, body_text = pw_title or title, pw_meta or meta_desc, pw_body
                used_playwright = True
        except Exception:
            pass  # playwright basarisiz olursa basit fetch sonucuyla devam

    combined_lower = f"{title} {meta_desc} {body_text}".lower()
    login_hits = sum(1 for kw in LOGIN_WALL_KEYWORDS if kw in combined_lower)
    # "Kisa metin" tek olcut degil — facebook.com gibi sayfalar nav/footer
    # linkleriyle kelime sayisini sisirse de asil govde tamamen login
    # duvari (giris yap/sifre/kaydol) oluyor. Bu yuzden login_hits YETERLI
    # kosul (kelime sayisi esigiyle VE'lenmiyor), ayrica cok kisa govdeler
    # (login kelimesi olmasa da) tek basina yeterli.
    low_confidence_fetch = login_hits >= 2 or len(body_text.split()) < 30

    return {
        "url": url, "title": title, "meta_description": meta_desc, "text_content": body_text,
        "used_playwright": used_playwright, "low_confidence_fetch": low_confidence_fetch,
    }


def classify(text: str) -> list[dict]:
    enc = tokenizer(text, truncation=True, max_length=MAX_LEN, return_tensors="pt").to(device)
    with torch.no_grad():
        logits = model(**enc).logits
    probs = torch.softmax(logits, dim=-1)[0].cpu().tolist()
    ranked = sorted(
        [{"category": id2cat[i], "confidence": p} for i, p in enumerate(probs)],
        key=lambda r: -r["confidence"],
    )
    return ranked


@app.get("/api/info")
def info():
    """Panel ust bilgisi — kategori sayisi modelden dinamik okunur ki
    model degistiginde (or. 67->65 kategori) arayuz elle guncelleme istemesin."""
    return {"n_categories": len(id2cat), "device": device}


@app.post("/api/predict_url")
def predict_url(req: UrlRequest):
    hostname = re.sub(r"^https?://", "", req.url.strip()).split("/")[0]
    # Domain-seviyeli phishing kontrolu, sayfa cekilemese bile calisir —
    # phishing siteleri saldiridan gunler/saatler sonra zaten olur
    # (bkz. model/phishing_degerlendirme_v2.txt kaynak-bazinda recall), bu
    # yuzden "sayfa acilmiyor" durumu kontrolu ATLAMA sebebi degil, aksine
    # domain adinin kendisine bakmak icin tek sans olabilir.
    p = phishing_score(hostname) if hostname else None
    phishing_flag = None
    if p is not None:
        threshold = phishing_bundle["threshold"]
        phishing_flag = {
            "score": round(p["proba"], 3), "threshold": round(threshold, 3),
            "flagged": p["proba"] >= threshold,
            "domain_age_days": p["domain_age_days"],
            "cert_age_days": p["cert_age_days"],
            "is_free_hosting": p["is_free_hosting"],
        }

    try:
        page = fetch_page(req.url)
    except Exception as e:
        if phishing_flag is not None:
            # Sayfa olu/erisilemez ama phishing sonucu var — bunu goster,
            # sadece kategori tahminini atla (icerik olmadan yapilamaz)
            return {"page": None, "predictions": [], "phishing_check": phishing_flag,
                    "fetch_error": f"Sayfa cekilemedi: {e}"}
        return JSONResponse({"error": f"Sayfa cekilemedi: {e}"}, status_code=400)

    combined = f"{page['title']} {page['meta_description']} {page['text_content']}"
    if len(combined.split()) < 10:
        if phishing_flag is not None:
            return {"page": page, "predictions": [], "phishing_check": phishing_flag,
                    "fetch_error": "Sayfa metni cok kisa/bos — bot korumasi olabilir."}
        return JSONResponse({"error": "Sayfa metni cok kisa/bos — bot korumasi olabilir. Metni elle yapistirmayi dene."}, status_code=400)

    ranked = classify(combined)

    if p is not None and p["proba"] >= phishing_bundle["threshold"]:
        # XLM-R sonuclarindan "Phishing"i cikar, dedektorun guvenini
        # kategori olasiligi olarak basa koy — kullanici hem hibrit
        # kararı hem XLM-R'in "hangi siteyi taklit ediyor" tahminini gorur
        ranked = [r for r in ranked if r["category"] != "Phishing"]
        ranked.insert(0, {"category": "Phishing", "confidence": p["proba"]})

    return {"page": page, "predictions": ranked[:10], "phishing_check": phishing_flag,
            "low_confidence_fetch": page.get("low_confidence_fetch", False)}


@app.post("/api/predict_text")
def predict_text(req: TextRequest):
    if len(req.text.split()) < 5:
        return JSONResponse({"error": "Metin cok kisa."}, status_code=400)
    ranked = classify(req.text)
    return {"predictions": ranked[:10]}


@app.get("/", response_class=HTMLResponse)
def index():
    return (Path(__file__).parent / "index.html").read_text(encoding="utf-8")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
