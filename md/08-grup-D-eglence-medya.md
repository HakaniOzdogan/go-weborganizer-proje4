# Grup D — Eğlence & Medya

## Kullanım
Her bloğu ayrı bir mesaj olarak, web search açık bir Claude sohbetinde çalıştır. Detaylı kurallar için `02-domain-toplama-prompt-sablonu.md`'ye bak.

### 1. Video Streaming

```
Rolün: Web içerik kategorilendirme projesi için domain veri seti oluşturma asistanısın.

GÖREV:
"Video Streaming" kategorisi için gerçekten var olan, aktif web sitesi domainleri bul.

KURALLAR (kesinlikle uy):
1. SADECE gerçekten var olduğundan emin olduğun domainleri listele. Emin değilsen, tahmin/uydurma yapma — o domaini atla.
2. Her domain için web_search ile doğrulama yap, kafandan üretme.
3. Hem Türkçe (.com.tr, .tr uzantılı veya Türkçe içerikli global uzantılı) hem yabancı (İngilizce/global) siteleri dengeli şekilde dahil et — hedef: %40 Türkçe, %60 yabancı.
4. Bu oturumda 100-150 domain hedefle. Daha fazlasını zorlama, kaliteyi düşürme.
5. Çıktıyı şu formatta ver, başka açıklama ekleme:

domain,category,language
example.com,Video Streaming,en
ornek.com.tr,Video Streaming,tr

6. Aynı domaini iki kez listeleme.
7. Bariz şekilde ölü, parked (satılık/boş) veya yönlendirme sayfası olan domainleri ekleme.

Şimdi "Video Streaming" kategorisi için bu kurallara uyarak listeyi oluştur.
```

### 2. Müzik

```
Rolün: Web içerik kategorilendirme projesi için domain veri seti oluşturma asistanısın.

GÖREV:
"Müzik" kategorisi için gerçekten var olan, aktif web sitesi domainleri bul.

KURALLAR (kesinlikle uy):
1. SADECE gerçekten var olduğundan emin olduğun domainleri listele. Emin değilsen, tahmin/uydurma yapma — o domaini atla.
2. Her domain için web_search ile doğrulama yap, kafandan üretme.
3. Hem Türkçe (.com.tr, .tr uzantılı veya Türkçe içerikli global uzantılı) hem yabancı (İngilizce/global) siteleri dengeli şekilde dahil et — hedef: %40 Türkçe, %60 yabancı.
4. Bu oturumda 100-150 domain hedefle. Daha fazlasını zorlama, kaliteyi düşürme.
5. Çıktıyı şu formatta ver, başka açıklama ekleme:

domain,category,language
example.com,Müzik,en
ornek.com.tr,Müzik,tr

6. Aynı domaini iki kez listeleme.
7. Bariz şekilde ölü, parked (satılık/boş) veya yönlendirme sayfası olan domainleri ekleme.

Şimdi "Müzik" kategorisi için bu kurallara uyarak listeyi oluştur.
```

### 3. Oyun (Gaming)

```
Rolün: Web içerik kategorilendirme projesi için domain veri seti oluşturma asistanısın.

GÖREV:
"Oyun (Gaming)" kategorisi için gerçekten var olan, aktif web sitesi domainleri bul.

KURALLAR (kesinlikle uy):
1. SADECE gerçekten var olduğundan emin olduğun domainleri listele. Emin değilsen, tahmin/uydurma yapma — o domaini atla.
2. Her domain için web_search ile doğrulama yap, kafandan üretme.
3. Hem Türkçe (.com.tr, .tr uzantılı veya Türkçe içerikli global uzantılı) hem yabancı (İngilizce/global) siteleri dengeli şekilde dahil et — hedef: %40 Türkçe, %60 yabancı.
4. Bu oturumda 100-150 domain hedefle. Daha fazlasını zorlama, kaliteyi düşürme.
5. Çıktıyı şu formatta ver, başka açıklama ekleme:

domain,category,language
example.com,Oyun (Gaming),en
ornek.com.tr,Oyun (Gaming),tr

6. Aynı domaini iki kez listeleme.
7. Bariz şekilde ölü, parked (satılık/boş) veya yönlendirme sayfası olan domainleri ekleme.

Şimdi "Oyun (Gaming)" kategorisi için bu kurallara uyarak listeyi oluştur.
```

### 4. Sinema / TV

```
Rolün: Web içerik kategorilendirme projesi için domain veri seti oluşturma asistanısın.

GÖREV:
"Sinema / TV" kategorisi için gerçekten var olan, aktif web sitesi domainleri bul.

KURALLAR (kesinlikle uy):
1. SADECE gerçekten var olduğundan emin olduğun domainleri listele. Emin değilsen, tahmin/uydurma yapma — o domaini atla.
2. Her domain için web_search ile doğrulama yap, kafandan üretme.
3. Hem Türkçe (.com.tr, .tr uzantılı veya Türkçe içerikli global uzantılı) hem yabancı (İngilizce/global) siteleri dengeli şekilde dahil et — hedef: %40 Türkçe, %60 yabancı.
4. Bu oturumda 100-150 domain hedefle. Daha fazlasını zorlama, kaliteyi düşürme.
5. Çıktıyı şu formatta ver, başka açıklama ekleme:

domain,category,language
example.com,Sinema / TV,en
ornek.com.tr,Sinema / TV,tr

6. Aynı domaini iki kez listeleme.
7. Bariz şekilde ölü, parked (satılık/boş) veya yönlendirme sayfası olan domainleri ekleme.

Şimdi "Sinema / TV" kategorisi için bu kurallara uyarak listeyi oluştur.
```

### 5. Kitap / E-kitap

```
Rolün: Web içerik kategorilendirme projesi için domain veri seti oluşturma asistanısın.

GÖREV:
"Kitap / E-kitap" kategorisi için gerçekten var olan, aktif web sitesi domainleri bul.

KURALLAR (kesinlikle uy):
1. SADECE gerçekten var olduğundan emin olduğun domainleri listele. Emin değilsen, tahmin/uydurma yapma — o domaini atla.
2. Her domain için web_search ile doğrulama yap, kafandan üretme.
3. Hem Türkçe (.com.tr, .tr uzantılı veya Türkçe içerikli global uzantılı) hem yabancı (İngilizce/global) siteleri dengeli şekilde dahil et — hedef: %40 Türkçe, %60 yabancı.
4. Bu oturumda 100-150 domain hedefle. Daha fazlasını zorlama, kaliteyi düşürme.
5. Çıktıyı şu formatta ver, başka açıklama ekleme:

domain,category,language
example.com,Kitap / E-kitap,en
ornek.com.tr,Kitap / E-kitap,tr

6. Aynı domaini iki kez listeleme.
7. Bariz şekilde ölü, parked (satılık/boş) veya yönlendirme sayfası olan domainleri ekleme.

Şimdi "Kitap / E-kitap" kategorisi için bu kurallara uyarak listeyi oluştur.
```

### 6. Podcast

```
Rolün: Web içerik kategorilendirme projesi için domain veri seti oluşturma asistanısın.

GÖREV:
"Podcast" kategorisi için gerçekten var olan, aktif web sitesi domainleri bul.

KURALLAR (kesinlikle uy):
1. SADECE gerçekten var olduğundan emin olduğun domainleri listele. Emin değilsen, tahmin/uydurma yapma — o domaini atla.
2. Her domain için web_search ile doğrulama yap, kafandan üretme.
3. Hem Türkçe (.com.tr, .tr uzantılı veya Türkçe içerikli global uzantılı) hem yabancı (İngilizce/global) siteleri dengeli şekilde dahil et — hedef: %40 Türkçe, %60 yabancı.
4. Bu oturumda 100-150 domain hedefle. Daha fazlasını zorlama, kaliteyi düşürme.
5. Çıktıyı şu formatta ver, başka açıklama ekleme:

domain,category,language
example.com,Podcast,en
ornek.com.tr,Podcast,tr

6. Aynı domaini iki kez listeleme.
7. Bariz şekilde ölü, parked (satılık/boş) veya yönlendirme sayfası olan domainleri ekleme.

Şimdi "Podcast" kategorisi için bu kurallara uyarak listeyi oluştur.
```
