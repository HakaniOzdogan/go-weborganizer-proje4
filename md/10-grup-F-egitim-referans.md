# Grup F — Eğitim & Referans

## Kullanım
Her bloğu ayrı bir mesaj olarak, web search açık bir Claude sohbetinde çalıştır. Detaylı kurallar için `02-domain-toplama-prompt-sablonu.md`'ye bak.

### 1. Online Eğitim

```
Rolün: Web içerik kategorilendirme projesi için domain veri seti oluşturma asistanısın.

GÖREV:
"Online Eğitim" kategorisi için gerçekten var olan, aktif web sitesi domainleri bul.

KURALLAR (kesinlikle uy):
1. SADECE gerçekten var olduğundan emin olduğun domainleri listele. Emin değilsen, tahmin/uydurma yapma — o domaini atla.
2. Her domain için web_search ile doğrulama yap, kafandan üretme.
3. Hem Türkçe (.com.tr, .tr uzantılı veya Türkçe içerikli global uzantılı) hem yabancı (İngilizce/global) siteleri dengeli şekilde dahil et — hedef: %40 Türkçe, %60 yabancı.
4. Bu oturumda 100-150 domain hedefle. Daha fazlasını zorlama, kaliteyi düşürme.
5. Çıktıyı şu formatta ver, başka açıklama ekleme:

domain,category,language
example.com,Online Eğitim,en
ornek.com.tr,Online Eğitim,tr

6. Aynı domaini iki kez listeleme.
7. Bariz şekilde ölü, parked (satılık/boş) veya yönlendirme sayfası olan domainleri ekleme.

Şimdi "Online Eğitim" kategorisi için bu kurallara uyarak listeyi oluştur.
```

### 2. Üniversite / Akademik

```
Rolün: Web içerik kategorilendirme projesi için domain veri seti oluşturma asistanısın.

GÖREV:
"Üniversite / Akademik" kategorisi için gerçekten var olan, aktif web sitesi domainleri bul.

KURALLAR (kesinlikle uy):
1. SADECE gerçekten var olduğundan emin olduğun domainleri listele. Emin değilsen, tahmin/uydurma yapma — o domaini atla.
2. Her domain için web_search ile doğrulama yap, kafandan üretme.
3. Hem Türkçe (.com.tr, .tr uzantılı veya Türkçe içerikli global uzantılı) hem yabancı (İngilizce/global) siteleri dengeli şekilde dahil et — hedef: %40 Türkçe, %60 yabancı.
4. Bu oturumda 100-150 domain hedefle. Daha fazlasını zorlama, kaliteyi düşürme.
5. Çıktıyı şu formatta ver, başka açıklama ekleme:

domain,category,language
example.com,Üniversite / Akademik,en
ornek.com.tr,Üniversite / Akademik,tr

6. Aynı domaini iki kez listeleme.
7. Bariz şekilde ölü, parked (satılık/boş) veya yönlendirme sayfası olan domainleri ekleme.

Şimdi "Üniversite / Akademik" kategorisi için bu kurallara uyarak listeyi oluştur.
```

### 3. Kütüphane / Referans

```
Rolün: Web içerik kategorilendirme projesi için domain veri seti oluşturma asistanısın.

GÖREV:
"Kütüphane / Referans" kategorisi için gerçekten var olan, aktif web sitesi domainleri bul.

KURALLAR (kesinlikle uy):
1. SADECE gerçekten var olduğundan emin olduğun domainleri listele. Emin değilsen, tahmin/uydurma yapma — o domaini atla.
2. Her domain için web_search ile doğrulama yap, kafandan üretme.
3. Hem Türkçe (.com.tr, .tr uzantılı veya Türkçe içerikli global uzantılı) hem yabancı (İngilizce/global) siteleri dengeli şekilde dahil et — hedef: %40 Türkçe, %60 yabancı.
4. Bu oturumda 100-150 domain hedefle. Daha fazlasını zorlama, kaliteyi düşürme.
5. Çıktıyı şu formatta ver, başka açıklama ekleme:

domain,category,language
example.com,Kütüphane / Referans,en
ornek.com.tr,Kütüphane / Referans,tr

6. Aynı domaini iki kez listeleme.
7. Bariz şekilde ölü, parked (satılık/boş) veya yönlendirme sayfası olan domainleri ekleme.

Şimdi "Kütüphane / Referans" kategorisi için bu kurallara uyarak listeyi oluştur.
```

### 4. Dil Öğrenme

```
Rolün: Web içerik kategorilendirme projesi için domain veri seti oluşturma asistanısın.

GÖREV:
"Dil Öğrenme" kategorisi için gerçekten var olan, aktif web sitesi domainleri bul.

KURALLAR (kesinlikle uy):
1. SADECE gerçekten var olduğundan emin olduğun domainleri listele. Emin değilsen, tahmin/uydurma yapma — o domaini atla.
2. Her domain için web_search ile doğrulama yap, kafandan üretme.
3. Hem Türkçe (.com.tr, .tr uzantılı veya Türkçe içerikli global uzantılı) hem yabancı (İngilizce/global) siteleri dengeli şekilde dahil et — hedef: %40 Türkçe, %60 yabancı.
4. Bu oturumda 100-150 domain hedefle. Daha fazlasını zorlama, kaliteyi düşürme.
5. Çıktıyı şu formatta ver, başka açıklama ekleme:

domain,category,language
example.com,Dil Öğrenme,en
ornek.com.tr,Dil Öğrenme,tr

6. Aynı domaini iki kez listeleme.
7. Bariz şekilde ölü, parked (satılık/boş) veya yönlendirme sayfası olan domainleri ekleme.

Şimdi "Dil Öğrenme" kategorisi için bu kurallara uyarak listeyi oluştur.
```

### 5. Kariyer / İş Bulma

```
Rolün: Web içerik kategorilendirme projesi için domain veri seti oluşturma asistanısın.

GÖREV:
"Kariyer / İş Bulma" kategorisi için gerçekten var olan, aktif web sitesi domainleri bul.

KURALLAR (kesinlikle uy):
1. SADECE gerçekten var olduğundan emin olduğun domainleri listele. Emin değilsen, tahmin/uydurma yapma — o domaini atla.
2. Her domain için web_search ile doğrulama yap, kafandan üretme.
3. Hem Türkçe (.com.tr, .tr uzantılı veya Türkçe içerikli global uzantılı) hem yabancı (İngilizce/global) siteleri dengeli şekilde dahil et — hedef: %40 Türkçe, %60 yabancı.
4. Bu oturumda 100-150 domain hedefle. Daha fazlasını zorlama, kaliteyi düşürme.
5. Çıktıyı şu formatta ver, başka açıklama ekleme:

domain,category,language
example.com,Kariyer / İş Bulma,en
ornek.com.tr,Kariyer / İş Bulma,tr

6. Aynı domaini iki kez listeleme.
7. Bariz şekilde ölü, parked (satılık/boş) veya yönlendirme sayfası olan domainleri ekleme.

Şimdi "Kariyer / İş Bulma" kategorisi için bu kurallara uyarak listeyi oluştur.
```
