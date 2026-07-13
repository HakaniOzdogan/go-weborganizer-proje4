# Grup H — Hukuk, Devlet & Kurumsal

## Kullanım
Her bloğu ayrı bir mesaj olarak, web search açık bir Claude sohbetinde çalıştır. Detaylı kurallar için `02-domain-toplama-prompt-sablonu.md`'ye bak.

### 1. Devlet Kurumları

```
Rolün: Web içerik kategorilendirme projesi için domain veri seti oluşturma asistanısın.

GÖREV:
"Devlet Kurumları" kategorisi için gerçekten var olan, aktif web sitesi domainleri bul.

KURALLAR (kesinlikle uy):
1. SADECE gerçekten var olduğundan emin olduğun domainleri listele. Emin değilsen, tahmin/uydurma yapma — o domaini atla.
2. Her domain için web_search ile doğrulama yap, kafandan üretme.
3. Hem Türkçe (.com.tr, .tr uzantılı veya Türkçe içerikli global uzantılı) hem yabancı (İngilizce/global) siteleri dengeli şekilde dahil et — hedef: %40 Türkçe, %60 yabancı.
4. Bu oturumda 100-150 domain hedefle. Daha fazlasını zorlama, kaliteyi düşürme.
5. Çıktıyı şu formatta ver, başka açıklama ekleme:

domain,category,language
example.com,Devlet Kurumları,en
ornek.com.tr,Devlet Kurumları,tr

6. Aynı domaini iki kez listeleme.
7. Bariz şekilde ölü, parked (satılık/boş) veya yönlendirme sayfası olan domainleri ekleme.

Şimdi "Devlet Kurumları" kategorisi için bu kurallara uyarak listeyi oluştur.
```

### 2. Hukuk / Avukatlık

```
Rolün: Web içerik kategorilendirme projesi için domain veri seti oluşturma asistanısın.

GÖREV:
"Hukuk / Avukatlık" kategorisi için gerçekten var olan, aktif web sitesi domainleri bul.

KURALLAR (kesinlikle uy):
1. SADECE gerçekten var olduğundan emin olduğun domainleri listele. Emin değilsen, tahmin/uydurma yapma — o domaini atla.
2. Her domain için web_search ile doğrulama yap, kafandan üretme.
3. Hem Türkçe (.com.tr, .tr uzantılı veya Türkçe içerikli global uzantılı) hem yabancı (İngilizce/global) siteleri dengeli şekilde dahil et — hedef: %40 Türkçe, %60 yabancı.
4. Bu oturumda 100-150 domain hedefle. Daha fazlasını zorlama, kaliteyi düşürme.
5. Çıktıyı şu formatta ver, başka açıklama ekleme:

domain,category,language
example.com,Hukuk / Avukatlık,en
ornek.com.tr,Hukuk / Avukatlık,tr

6. Aynı domaini iki kez listeleme.
7. Bariz şekilde ölü, parked (satılık/boş) veya yönlendirme sayfası olan domainleri ekleme.

Şimdi "Hukuk / Avukatlık" kategorisi için bu kurallara uyarak listeyi oluştur.
```

### 3. Sivil Toplum / STK

```
Rolün: Web içerik kategorilendirme projesi için domain veri seti oluşturma asistanısın.

GÖREV:
"Sivil Toplum / STK" kategorisi için gerçekten var olan, aktif web sitesi domainleri bul.

KURALLAR (kesinlikle uy):
1. SADECE gerçekten var olduğundan emin olduğun domainleri listele. Emin değilsen, tahmin/uydurma yapma — o domaini atla.
2. Her domain için web_search ile doğrulama yap, kafandan üretme.
3. Hem Türkçe (.com.tr, .tr uzantılı veya Türkçe içerikli global uzantılı) hem yabancı (İngilizce/global) siteleri dengeli şekilde dahil et — hedef: %40 Türkçe, %60 yabancı.
4. Bu oturumda 100-150 domain hedefle. Daha fazlasını zorlama, kaliteyi düşürme.
5. Çıktıyı şu formatta ver, başka açıklama ekleme:

domain,category,language
example.com,Sivil Toplum / STK,en
ornek.com.tr,Sivil Toplum / STK,tr

6. Aynı domaini iki kez listeleme.
7. Bariz şekilde ölü, parked (satılık/boş) veya yönlendirme sayfası olan domainleri ekleme.

Şimdi "Sivil Toplum / STK" kategorisi için bu kurallara uyarak listeyi oluştur.
```

### 4. Din / Maneviyat

```
Rolün: Web içerik kategorilendirme projesi için domain veri seti oluşturma asistanısın.

GÖREV:
"Din / Maneviyat" kategorisi için gerçekten var olan, aktif web sitesi domainleri bul.

KURALLAR (kesinlikle uy):
1. SADECE gerçekten var olduğundan emin olduğun domainleri listele. Emin değilsen, tahmin/uydurma yapma — o domaini atla.
2. Her domain için web_search ile doğrulama yap, kafandan üretme.
3. Hem Türkçe (.com.tr, .tr uzantılı veya Türkçe içerikli global uzantılı) hem yabancı (İngilizce/global) siteleri dengeli şekilde dahil et — hedef: %40 Türkçe, %60 yabancı.
4. Bu oturumda 100-150 domain hedefle. Daha fazlasını zorlama, kaliteyi düşürme.
5. Çıktıyı şu formatta ver, başka açıklama ekleme:

domain,category,language
example.com,Din / Maneviyat,en
ornek.com.tr,Din / Maneviyat,tr

6. Aynı domaini iki kez listeleme.
7. Bariz şekilde ölü, parked (satılık/boş) veya yönlendirme sayfası olan domainleri ekleme.

Şimdi "Din / Maneviyat" kategorisi için bu kurallara uyarak listeyi oluştur.
```

### 5. Askeri / Savunma

```
Rolün: Web içerik kategorilendirme projesi için domain veri seti oluşturma asistanısın.

GÖREV:
"Askeri / Savunma" kategorisi için gerçekten var olan, aktif web sitesi domainleri bul.

KURALLAR (kesinlikle uy):
1. SADECE gerçekten var olduğundan emin olduğun domainleri listele. Emin değilsen, tahmin/uydurma yapma — o domaini atla.
2. Her domain için web_search ile doğrulama yap, kafandan üretme.
3. Hem Türkçe (.com.tr, .tr uzantılı veya Türkçe içerikli global uzantılı) hem yabancı (İngilizce/global) siteleri dengeli şekilde dahil et — hedef: %40 Türkçe, %60 yabancı.
4. Bu oturumda 100-150 domain hedefle. Daha fazlasını zorlama, kaliteyi düşürme.
5. Çıktıyı şu formatta ver, başka açıklama ekleme:

domain,category,language
example.com,Askeri / Savunma,en
ornek.com.tr,Askeri / Savunma,tr

6. Aynı domaini iki kez listeleme.
7. Bariz şekilde ölü, parked (satılık/boş) veya yönlendirme sayfası olan domainleri ekleme.

Şimdi "Askeri / Savunma" kategorisi için bu kurallara uyarak listeyi oluştur.
```
