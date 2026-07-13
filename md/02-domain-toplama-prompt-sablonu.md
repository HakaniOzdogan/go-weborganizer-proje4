# Domain Toplama Prompt Şablonu — Kullanım Talimatı

## Nasıl Kullanılır
1. Yeni bir Claude sohbeti aç, **web search özelliğinin açık olduğundan emin ol**
2. `gruplar/` klasöründeki dosyalardan birini aç
3. İçindeki her kategori bloğunu **tek tek, ayrı mesajlar olarak** gönder (hepsini tek seferde yapıştırma — kalite düşer)
4. Claude'un ürettiği CSV çıktısını kopyalayıp `sonuclar/[kategori-adi].csv` olarak kaydet
5. Bir grup dosyasındaki tüm kategoriler bitince, sıradaki grup dosyasına geç

## Master Şablon (Her Kategori Bloğunun Temeli)

```
Rolün: Web içerik kategorilendirme projesi için domain veri seti oluşturma asistanısın.

GÖREV:
"[KATEGORİ ADI]" kategorisi için gerçekten var olan, aktif web sitesi domainleri bul.

KURALLAR (kesinlikle uy):
1. SADECE gerçekten var olduğundan emin olduğun domainleri listele. Emin değilsen, tahmin/uydurma yapma — o domaini atla.
2. Her domain için web_search ile doğrulama yap, kafandan üretme.
3. Hem Türkçe (.com.tr, .tr uzantılı veya Türkçe içerikli global uzantılı) hem yabancı (İngilizce/global) siteleri dengeli şekilde dahil et — hedef: %40 Türkçe, %60 yabancı.
4. Bu oturumda 100-150 domain hedefle. Daha fazlasını zorlama, kaliteyi düşürme.
5. Çıktıyı şu formatta ver, başka açıklama ekleme:

domain,category,language
example.com,[KATEGORİ ADI],en
ornek.com.tr,[KATEGORİ ADI],tr

6. Aynı domaini iki kez listeleme.
7. Bariz şekilde ölü, parked (satılık/boş) veya yönlendirme sayfası olan domainleri ekleme.

Şimdi "[KATEGORİ ADI]" kategorisi için bu kurallara uyarak listeyi oluştur.
```

## Neden Bu Kurallar Var
- **"Emin değilsen ekleme" kuralı** → halüsinasyon riskini azaltmak için en kritik kural. LLM'ler liste uzadıkça uydurmaya başlar, bu kural bunu fren olarak koyuyor
- **"web_search ile doğrula"** → Claude'un kendi bildiği (muhtemelen eski/yanlış) bilgiye değil, güncel arama sonucuna güvenmesini sağlıyor
- **100-150 sınırı** → Tek oturumda kaliteyi korumanın pratik sınırı; daha fazlası istersen aynı kategoriyi ikinci bir oturumda tekrar çalıştır, sonuçları birleştir (dedupe ile)
- **Türkçe/yabancı oranı** → Daha önce belirlediğimiz, mevcut hazır veri setlerinin (Shallalist, DMOZ) Türkçe açığını kapatma hedefi

## Bir Kategoriyi İkinci Kez Çalıştırma (Hedefe Ulaşmadıysan)
Eğer bir kategori 100-150 hedefine ulaşamadıysa (bazı niş/hassas kategorilerde olası), aynı promptu yeni bir sohbette tekrar çalıştır ve sonuna şunu ekle:
```
Daha önce şu domainleri zaten topladım, bunları TEKRAR LİSTELEME:
[önceki CSV'den domain listesi]

Bunlar dışında yeni domainler bul.
```
