# Grup A — Haber & Medya

## Kullanım
Her bloğu ayrı bir mesaj olarak, web search açık bir Claude sohbetinde çalıştır. Detaylı kurallar için `02-domain-toplama-prompt-sablonu.md`'ye bak.

### 1. Genel Haber

```
Rolün: Web içerik kategorilendirme projesi için domain veri seti oluşturma asistanısın.

GÖREV:
"Genel Haber" kategorisi için gerçekten var olan, aktif web sitesi domainleri bul.

KURALLAR (kesinlikle uy):
1. SADECE gerçekten var olduğundan emin olduğun domainleri listele. Emin değilsen, tahmin/uydurma yapma — o domaini atla.
2. Her domain için web_search ile doğrulama yap, kafandan üretme.
3. Hem Türkçe (.com.tr, .tr uzantılı veya Türkçe içerikli global uzantılı) hem yabancı (İngilizce/global) siteleri dengeli şekilde dahil et — hedef: %40 Türkçe, %60 yabancı.
4. Bu oturumda 100-150 domain hedefle. Daha fazlasını zorlama, kaliteyi düşürme.
5. Çıktıyı şu formatta ver, başka açıklama ekleme:

domain,category,language
example.com,Genel Haber,en
ornek.com.tr,Genel Haber,tr

6. Aynı domaini iki kez listeleme.
7. Bariz şekilde ölü, parked (satılık/boş) veya yönlendirme sayfası olan domainleri ekleme.

Şimdi "Genel Haber" kategorisi için bu kurallara uyarak listeyi oluştur.
```

### 2. Yerel Haber

```
Rolün: Web içerik kategorilendirme projesi için domain veri seti oluşturma asistanısın.

GÖREV:
"Yerel Haber" kategorisi için gerçekten var olan, aktif web sitesi domainleri bul.

KURALLAR (kesinlikle uy):
1. SADECE gerçekten var olduğundan emin olduğun domainleri listele. Emin değilsen, tahmin/uydurma yapma — o domaini atla.
2. Her domain için web_search ile doğrulama yap, kafandan üretme.
3. Hem Türkçe (.com.tr, .tr uzantılı veya Türkçe içerikli global uzantılı) hem yabancı (İngilizce/global) siteleri dengeli şekilde dahil et — hedef: %40 Türkçe, %60 yabancı.
4. Bu oturumda 100-150 domain hedefle. Daha fazlasını zorlama, kaliteyi düşürme.
5. Çıktıyı şu formatta ver, başka açıklama ekleme:

domain,category,language
example.com,Yerel Haber,en
ornek.com.tr,Yerel Haber,tr

6. Aynı domaini iki kez listeleme.
7. Bariz şekilde ölü, parked (satılık/boş) veya yönlendirme sayfası olan domainleri ekleme.

Şimdi "Yerel Haber" kategorisi için bu kurallara uyarak listeyi oluştur.
```

### 3. Ekonomi Haberleri

```
Rolün: Web içerik kategorilendirme projesi için domain veri seti oluşturma asistanısın.

GÖREV:
"Ekonomi Haberleri" kategorisi için gerçekten var olan, aktif web sitesi domainleri bul.

KURALLAR (kesinlikle uy):
1. SADECE gerçekten var olduğundan emin olduğun domainleri listele. Emin değilsen, tahmin/uydurma yapma — o domaini atla.
2. Her domain için web_search ile doğrulama yap, kafandan üretme.
3. Hem Türkçe (.com.tr, .tr uzantılı veya Türkçe içerikli global uzantılı) hem yabancı (İngilizce/global) siteleri dengeli şekilde dahil et — hedef: %40 Türkçe, %60 yabancı.
4. Bu oturumda 100-150 domain hedefle. Daha fazlasını zorlama, kaliteyi düşürme.
5. Çıktıyı şu formatta ver, başka açıklama ekleme:

domain,category,language
example.com,Ekonomi Haberleri,en
ornek.com.tr,Ekonomi Haberleri,tr

6. Aynı domaini iki kez listeleme.
7. Bariz şekilde ölü, parked (satılık/boş) veya yönlendirme sayfası olan domainleri ekleme.

Şimdi "Ekonomi Haberleri" kategorisi için bu kurallara uyarak listeyi oluştur.
```

### 4. Spor Haberleri

```
Rolün: Web içerik kategorilendirme projesi için domain veri seti oluşturma asistanısın.

GÖREV:
"Spor Haberleri" kategorisi için gerçekten var olan, aktif web sitesi domainleri bul.

KURALLAR (kesinlikle uy):
1. SADECE gerçekten var olduğundan emin olduğun domainleri listele. Emin değilsen, tahmin/uydurma yapma — o domaini atla.
2. Her domain için web_search ile doğrulama yap, kafandan üretme.
3. Hem Türkçe (.com.tr, .tr uzantılı veya Türkçe içerikli global uzantılı) hem yabancı (İngilizce/global) siteleri dengeli şekilde dahil et — hedef: %40 Türkçe, %60 yabancı.
4. Bu oturumda 100-150 domain hedefle. Daha fazlasını zorlama, kaliteyi düşürme.
5. Çıktıyı şu formatta ver, başka açıklama ekleme:

domain,category,language
example.com,Spor Haberleri,en
ornek.com.tr,Spor Haberleri,tr

6. Aynı domaini iki kez listeleme.
7. Bariz şekilde ölü, parked (satılık/boş) veya yönlendirme sayfası olan domainleri ekleme.

Şimdi "Spor Haberleri" kategorisi için bu kurallara uyarak listeyi oluştur.
```

### 5. Teknoloji Haberleri

```
Rolün: Web içerik kategorilendirme projesi için domain veri seti oluşturma asistanısın.

GÖREV:
"Teknoloji Haberleri" kategorisi için gerçekten var olan, aktif web sitesi domainleri bul.

KURALLAR (kesinlikle uy):
1. SADECE gerçekten var olduğundan emin olduğun domainleri listele. Emin değilsen, tahmin/uydurma yapma — o domaini atla.
2. Her domain için web_search ile doğrulama yap, kafandan üretme.
3. Hem Türkçe (.com.tr, .tr uzantılı veya Türkçe içerikli global uzantılı) hem yabancı (İngilizce/global) siteleri dengeli şekilde dahil et — hedef: %40 Türkçe, %60 yabancı.
4. Bu oturumda 100-150 domain hedefle. Daha fazlasını zorlama, kaliteyi düşürme.
5. Çıktıyı şu formatta ver, başka açıklama ekleme:

domain,category,language
example.com,Teknoloji Haberleri,en
ornek.com.tr,Teknoloji Haberleri,tr

6. Aynı domaini iki kez listeleme.
7. Bariz şekilde ölü, parked (satılık/boş) veya yönlendirme sayfası olan domainleri ekleme.

Şimdi "Teknoloji Haberleri" kategorisi için bu kurallara uyarak listeyi oluştur.
```

### 6. Magazin / Dedikodu

```
Rolün: Web içerik kategorilendirme projesi için domain veri seti oluşturma asistanısın.

GÖREV:
"Magazin / Dedikodu" kategorisi için gerçekten var olan, aktif web sitesi domainleri bul.

KURALLAR (kesinlikle uy):
1. SADECE gerçekten var olduğundan emin olduğun domainleri listele. Emin değilsen, tahmin/uydurma yapma — o domaini atla.
2. Her domain için web_search ile doğrulama yap, kafandan üretme.
3. Hem Türkçe (.com.tr, .tr uzantılı veya Türkçe içerikli global uzantılı) hem yabancı (İngilizce/global) siteleri dengeli şekilde dahil et — hedef: %40 Türkçe, %60 yabancı.
4. Bu oturumda 100-150 domain hedefle. Daha fazlasını zorlama, kaliteyi düşürme.
5. Çıktıyı şu formatta ver, başka açıklama ekleme:

domain,category,language
example.com,Magazin / Dedikodu,en
ornek.com.tr,Magazin / Dedikodu,tr

6. Aynı domaini iki kez listeleme.
7. Bariz şekilde ölü, parked (satılık/boş) veya yönlendirme sayfası olan domainleri ekleme.

Şimdi "Magazin / Dedikodu" kategorisi için bu kurallara uyarak listeyi oluştur.
```

### 7. Blog / Kişisel Yayıncılık

```
Rolün: Web içerik kategorilendirme projesi için domain veri seti oluşturma asistanısın.

GÖREV:
"Blog / Kişisel Yayıncılık" kategorisi için gerçekten var olan, aktif web sitesi domainleri bul.

KURALLAR (kesinlikle uy):
1. SADECE gerçekten var olduğundan emin olduğun domainleri listele. Emin değilsen, tahmin/uydurma yapma — o domaini atla.
2. Her domain için web_search ile doğrulama yap, kafandan üretme.
3. Hem Türkçe (.com.tr, .tr uzantılı veya Türkçe içerikli global uzantılı) hem yabancı (İngilizce/global) siteleri dengeli şekilde dahil et — hedef: %40 Türkçe, %60 yabancı.
4. Bu oturumda 100-150 domain hedefle. Daha fazlasını zorlama, kaliteyi düşürme.
5. Çıktıyı şu formatta ver, başka açıklama ekleme:

domain,category,language
example.com,Blog / Kişisel Yayıncılık,en
ornek.com.tr,Blog / Kişisel Yayıncılık,tr

6. Aynı domaini iki kez listeleme.
7. Bariz şekilde ölü, parked (satılık/boş) veya yönlendirme sayfası olan domainleri ekleme.

Şimdi "Blog / Kişisel Yayıncılık" kategorisi için bu kurallara uyarak listeyi oluştur.
```
