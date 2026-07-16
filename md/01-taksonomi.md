# Taksonomi — 65 Kategori

Shallalist ve Categorify.org kategori şemaları referans alınarak oluşturuldu, firewall/içerik filtreleme amacına göre uyarlandı. Kategori sayısı hedeflenen 60'ın biraz üzerinde tutuldu çünkü bazı kategoriler (özellikle hassas/güvenlik grubu) ayrıştırılınca modelin ayırt etme gücü artıyor — istersen eğitim öncesi birleştirerek 60'a indirebiliriz.

## Grup A — Haber & Medya (7)
1. Genel Haber
2. Yerel Haber
3. Ekonomi Haberleri
4. Spor Haberleri
5. Teknoloji Haberleri
6. Magazin / Dedikodu
7. Blog / Kişisel Yayıncılık

## Grup B — Alışveriş & Ticaret (7)
8. E-ticaret (Genel)
9. Elektronik Alışveriş
10. Giyim / Moda
11. Emlak
12. Otomotiv Alışveriş
13. İkinci El Pazaryeri
14. Kupon / İndirim Siteleri

## Grup C — Finans & İş (6)
15. Bankacılık
16. Yatırım / Borsa
17. Kripto Para
18. Sigorta
19. Muhasebe / Vergi
20. Kurumsal / Şirket Siteleri

## Grup D — Eğlence & Medya (6)
21. Video Streaming
22. Müzik
23. Oyun (Gaming)
24. Sinema / TV
25. Kitap / E-kitap
26. Podcast

## Grup E — Sosyal & İletişim (4)
27. Sosyal Ağ
28. Mesajlaşma
29. Arkadaşlık / Flört
30. Topluluk Platformları

## Grup F — Eğitim & Referans (5)
31. Online Eğitim
32. Üniversite / Akademik
33. Kütüphane / Referans
34. Dil Öğrenme
35. Kariyer / İş Bulma

## Grup G — Sağlık & Yaşam Tarzı (6)
36. Sağlık / Tıp
37. Fitness / Spor Salonu
38. Beslenme / Diyet
39. Güzellik / Kozmetik
40. Ebeveynlik / Aile
41. Seyahat / Turizm

## Grup H — Hukuk, Devlet & Kurumsal (5)
42. Devlet Kurumları
43. Hukuk / Avukatlık
44. Sivil Toplum / STK
45. Din / Maneviyat
46. Askeri / Savunma

## Grup I — Hassas / Güvenlik Kategorileri (11)
47. Yetişkin İçerik
48. Kumar / Bahis
49. Alkol
50. Tütün
51. Silah
52. Uyuşturucu
53. Nefret Söylemi
54. Phishing
55. Korsan İçerik / Warez
56. Proxy / VPN
57. Anonimleştirici Araçlar

## Grup J — Teknik & Altyapı (8)
58. Yazılım / SaaS
59. Bulut Hizmetleri
60. Geliştirici Araçları
61. Hosting / Domain
62. API / Dokümantasyon
63. Reklam / Analitik Ağları
64. Arama Motorları
65. Webmail / E-posta

## Notlar
- **Şiddet İçeriği kategorisi çıkarıldı (2026-07-14):** gerçek dünyada doğrulanabilir domain arzı ~8 idi (çoğu ayrıca Yetişkin İçerik ile çakışıyordu), "kategori başına min 100" hedefine yapısal olarak ulaşamıyordu
- **Forum ve Malware / Zararlı Yazılım kategorileri çıkarıldı (2026-07-16):** iki modelin (TF-IDF+LogisticRegression baseline ve XLM-R fine-tune) değerlendirme sonuçları karşılaştırıldığında, bu iki kategori tek başına **her iki farklı model mimarisinde de** tutarlı şekilde en düşük F1'e sahipti (Forum: baseline 0,10 → XLM-R 0,08; Malware: baseline 0,19 → XLM-R 0,19). Diğer zayıf kategorilerin çoğu (ör. Phishing: baseline 0,47 → XLM-R 0,05) tek bir modele özgü bir çöküş gösteriyordu — yani en azından kısmen öğrenilebilir bir sinyal var, sadece XLM-R'ın semantik okuması onu yanlış yönde kullanıyor. Forum ve Malware'de ise iki farklı modelleme yaklaşımı da aynı şekilde başarısız oldu, bu da sayfa metninden (title/meta/gövde) öğrenilebilir bir imza taşımadıklarını gösteriyor: Forum bir *tür* (genre) kategorisi — içeriği hangi konu tartışılıyorsa o konuyu yansıtıyor, "forum-luk" diye ayrı bir metinsel iz yok; Malware domainlerinin çoğu (URLhaus kaynaklı) ölü/parked/takedown edilmiş ya da meşru bir yazılım/indirme sitesi gibi kamufle. Phishing kategorisi bilinçli olarak **korundu** — güvenlik ürünü için önemli ve baseline modelde kısmen öğrenilebilir olduğu gösterildi; XLM-R'daki çöküşü ayrı bir model/özellik sorunu olarak ele alınacak (bkz. `output/proje_raporu_final.png` "Kritik Bulgular").
- Her kategori için hedef: min 100 domain (kullanıcı kararı, 2026-07-14), toplamda ~20.000+ domain
- Türkçe/yabancı oranı hedefi: %40 Türkçe — **veri setinin tamamı için global hedef**, kategori başına zorlanmaz (phishing gibi kategorilerde TR arzı düşük; haber/e-ticaret gibi kategorilerde %50+ TR toplanarak dengelenir)
- Grup I (hassas kategoriler) dahil tüm kategoriler Crawl4AI ile crawl edilecek (karar: 2026-07-13); crawl script'inde Grup I için güvenlik sertleştirmesi var (indirme kapalı, kısa timeout) — tam koşuyu mümkünse VM/sandbox ortamında yap
- Toplama yöntemi hibrit: UT1 Blacklist + Tranco'dan bootstrap (`scripts/01_bootstrap_sources.py`), Türkçe açığı ve UT1'in kapsamadığı kategoriler LLM/WebSearch ile tamamlanır
- Arama Motorları, Webmail / E-posta sonradan eklendi: google.com, gmail.com gibi çok sorgulanan domainlerin yanlış sınıfa zorlanmaması için
