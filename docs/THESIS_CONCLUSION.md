# Tez için sonuç

10 Aralık 2026 · Motor 0.13.0 · Sınıflandırıcı `fault-signature-v2`

CanovaTwin X, veri merkezi soğutmasındaki arızalar için kanıt izli bir inceleme
akışıdır. Akış 12 uzman rolüne bölünmüştür, ama rollerin hepsi deterministik koddur:
veri kalitesi, sinyal ve anormallik kuralları, adayları sıralayan tek bir öğrenilmiş
sınıflandırıcı (`fault-signature-v2`), geçmiş eşleştirme, anahtar sözcükle belge arama,
what-if hesabı ve kanıt doğrulaması. Dil modeli çağrısı yoktur. Eleştirmen rolü
adayların sırasını değiştirmez; yalnız karşı kanıtı olan adayı nihai listeden çıkarır.
22 vakalık değerlendirmede eleştirmen hiçbir adayı çıkarmadı (20 vakadaki 22 adayın
hepsi "korundu"). Bütün eğitim ve testler **dijital ikizle üretilmiş sentetik veriyle**
yapıldı. Tek gerçek veri denemesi halka açık bina klima verisidir ve aşağıda ayrı
raporlanmıştır. Sentetik sonuçlar saha başarısı değildir.

## 1. Sentetik test sonuçları

Kaynak: [training/fault-signature-v2.md](training/fault-signature-v2.md). Test kümesi
4.000 penceredir. Tohumları eğitim kümesinden ayrıdır, ama aynı ikiz ailesinden
üretilmiştir. Eşikler ve model seçimi bu kümeyi görmedi.

| Ölçüm (test, 4.000 pencere) | Değer | %95 Wilson aralığı |
|---|---|---|
| İlk tahmin doğru (top-1) | %94,8 | %94,1–%95,5 |
| İlk iki tahminde doğru (top-2) | %99,7 | — |
| Arıza kümesi macro F1 | %95,2 | — |
| Alarm recall | %99,0 | — |
| Yanlış alarm (normal pencereler) | 8/454 = %1,8 | %0,9–%3,4 |

22 vakalık uçtan uca değerlendirmede ([EVALUATION.md](EVALUATION.md)) akış 20 arızanın
20'sinde alarm verdi (aralık 0,84–1,00) ve aday macro F1 1,00 oldu. Eşik yönteminde
aday macro F1 0,715'tir. Bu 1,00 bir **üst sınırdır**: test vakaları eğitim dağılımının
içindedir. İki normal vakada 0/2 yanlış alarm ise yanlış alarm oranı hakkında neredeyse
hiçbir şey söylemez.

## 2. Bilinen sınır: fan kaybı ve fan uyumsuzluğu (yaklaşık %81)

Test kümesinde bu iki sınıfın isabeti, fan kaybında %81,2 ve fan uyumsuzluğunda %80,5'tir.
Birlikte 701/867 = **%80,9** eder (aralık %78,1–%83,3). İki sınıftaki 166 hatanın
163'ü birbirleriyle karışmadan gelir: pasif sıcaklık ve fan ölçümü bu iki arızayı
ayırmaya yetmez. Rapor bu yüzden ayırt edici kontrolü ilk sıraya koyar: fan komutunu
kısa süre değiştirip geri bildirimin izleyip izlemediğine bakmak. Bu kontrol dijital
ikizde ölçüldü (bu bölümün sonunda, "Fan adım testi").

**Zor koşullarda yeniden ölçüm.** Dış inceleme bu karışmanın zor işletim koşullarında ve
geç başlayan arızada büyüdüğünü bildirdi. Koşullar motor 0.7.0 ile, `dynamic-1.1`
üretecinde 360 örneklik pencerelerle yeniden üretildi. Tablo, fan kaybı senaryosunda
ilk sıradaki adayı verir:

| Koşul | Tohum | İlk aday fan kaybı | İlk aday fan uyumsuzluğu | Fan kaybı listede yok |
|---|---|---|---|---|
| Varsayılan (döngüsel yük, 4,2 kW, 30 °C, fan tepkisi 6 s) | 0–29 | 30/30 | 0/30 | 0/30 |
| Toplu iş yükü, 7,5 kW, 39 °C, fan tepkisi 18 s | 0–29 | 5/30 | 25/30 | 14/30 |
| Aynı zor koşul | 42–71 | 9/30 | 21/30 | 10/30 |
| Arıza pencerenin %80'inde başlar (varsayılan koşul) | 0–29 | 0/30 | 30/30 | 17/30 |
| Zor koşul ve %80'de başlangıç | 0–29 | 0/30 | 30/30 | 30/30 |

İnceleme zor koşulda 27/30 bildirdi; burada 21–25/30 çıktı, fark tohum seçiminden
gelir. Geç başlangıçtaki 30/30 aynen üretildi. Hata tek yönlüdür: fan uyumsuzluğu
senaryosu bu beş satırın hepsinde 30/30 doğru kaldı; fan kaybı uyumsuzluk sanılır.
Fan kaybı çoğu zaman aday listesinde hiç yer almadığı için rapordaki ayırt edici kontrol
(yalnız iki aday birlikteyken eklenir) bu çalışmaların çoğunda görünmüyordu. Panelin
özet kartı artık bu iki adaydan biri göründüğünde ikisinin karışabildiğini, sentetik
isabetin yaklaşık %81 olduğunu ve ayırt edici kontrolü yazar. Bu bir doğruluk
düzeltmesi değildir; sınıflandırıcı yeniden eğitilmedi.

**Panelde güven sınırı (uygulama 0.24.0).** Alıcı, iki fan sınıfı ilk iki adayken
panelin en fazla "Orta" güven göstermesini istedi. Bu kural tohum 0–19 ile ölçülen 60 fan
kaybı çalışmasının hiçbirinde gösterilen bandı değiştirmedi: iki sınıf birlikte öndeyken
olasılık zaten 0,80'in altındaydı. Yanıltıcı "Yüksek" başka yerdeydi: zor koşulda ve geç
başlayan fan kaybında 20 çalışmanın 14'ünde fan uyumsuzluğu tek başına, 0,80 üstü
olasılıkla öndeydi ve fan kaybı listede hiç yoktu. Hata tek yönlü olduğu için (fan kaybı
uyumsuzluk sanılır, tersi olmaz) kural genişletildi: fan uyumsuzluğu her zaman, fan
kaybı da uyumsuzlukla birlikte ilk ikideyse en fazla "Orta" gösterilir. Tablo ilk adayı
ve panelde gösterilen bandı verir:

| Senaryo ve koşul (tohum 0–19) | Önce | Sonra |
|---|---|---|
| Fan kaybı, zor koşul | uyumsuzluk Orta 16, fan kaybı Orta 4 | aynı |
| Fan kaybı, %80'de başlangıç | uyumsuzluk Orta 20 | aynı |
| Fan kaybı, zor koşul ve %80'de başlangıç | uyumsuzluk Yüksek 14, Orta 6 | uyumsuzluk Orta 20 |
| Fan uyumsuzluğu, aynı üç koşulun her biri | uyumsuzluk Yüksek 20 | uyumsuzluk Orta 20 |

Bedeli son satırdır: doğru fan uyumsuzluğu teşhisleri de (60/60) artık "Orta" görünür.
Model, motor ve kayıtlar değişmedi; yalnız panelin gösterdiği bant değişti. Açılır
ayrıntı nedenini yazar. Ölçüm: `scripts/experiments/review_conditions.py fanband`.

**Fan adım testi (dijital ikizde, motor 0.9.0).** Ayırt edici kontrolün işe yarayıp
yaramadığı ikizde ölçüldü. 360 örneklik pencerede, 270. saniyeden (pencerenin %75'i)
başlayarak fan komutu 60 s boyunca 30 puan düşürüldü. Adımdan önceki 10 s ile adımın son
10 s'si karşılaştırıldı. İki okuma kuralı ölçümden önce sabitlendi ve sonuca göre
ayarlanmadı:

- "İzliyor mu": geri bildirimin değişimi komut değişiminin en az beşte biriyse (kazanç
  ≥ 0,2) fan kaybı, değilse fan uyumsuzluğu.
- "Orantılı mı": kazanç, adımdan önceki geri bildirim/komut oranına bölünür. 0,9 ve
  üstü fan kaybıdır (yavaş dönen ama komuta uyan fan), altı fan uyumsuzluğu.

Tohum 0–19, iki koşul (varsayılan ve yukarıdaki zor koşul), iki arıza şiddeti. Her satır
20 fan kaybı ve 20 fan uyumsuzluğu penceresidir:

| Koşul | Şiddet | "İzliyor mu" doğru | "Orantılı mı" doğru |
|---|---|---|---|
| Varsayılan | 1,0 | 40/40 | 40/40 |
| Varsayılan | 0,5 | 20/40 (uyumsuzluk 0/20) | 40/40 |
| Zor | 1,0 | 40/40 | 40/40 |
| Zor | 0,5 | 20/40 (uyumsuzluk 0/20) | 40/40 |

40/40 için %95 Wilson aralığı 0,91–1,00'dır. Yarı şiddette takılı geri bildirim yine
komutun yaklaşık yarısı kadar hareket eder (kazanç 0,48–0,53); "izliyor mu" okuması bunu
fan kaybı sanar. Orantılı kazanç fan uyumsuzluğunda 0,79–0,81, fan kaybında 0,95–1,08
çıktı. Zor koşulda fan kaybının 0,95'i eşiğe (0,9) yakındır; pay dardır.

Sınır: ikizde fan geri bildirimi gürültüsüzdür ve iki arıza ikizde tam olarak geri
bildirimin komuta verdiği yanıtla ayrılır. Ayrım bu yüzden kısmen kurgu gereğidir; saha
sonucu değildir. Gerçek fanda gürültü, sürücü rampası ve bina otomasyonunun örnekleme
aralığı payı daraltır. Panel raporu bu ölçümü ve "orantılı mı" okumasını yazar. Motorun
kayıtlı rapor metni, eski kayıtlar birebir yeniden oynatılsın diye değiştirilmedi.
Ölçüm: `scripts/experiments/fan_step_test.py`.

## 3. Dış incelemenin diğer bulguları (motor 0.7.0–0.13.0)

Bütün sayılar `scripts/experiments/review_conditions.py` ile yeniden üretilir (sentetik
veri, varsayılan koşul, 360 örnek).

**Küçük sensör sapması yakalanmıyor.** Normal pencerede giriş sıcaklığına 120.
saniyeden sonra sabit sapma eklendi, tohum 0–19:

| Sapma | Sonuç |
|---|---|
| +0,3 °C | 0/20 alarm, 20/20 "belirti yok" |
| +0,5 °C | 0/20 alarm |
| +1,0 °C | 20/20 "inceleme gerekli", ilk aday sensör sapması 20/20 |
| +2,0 °C | 20/20 "inceleme gerekli", ilk aday sensör sapması 20/20 |

İncelemenin 0,5 °C için 0/20 ve 1 °C için 20/20 sonucu aynen doğrulandı. Yakalama
sınırı 0,5 ile 1 °C arasındadır. Üretecin sensör sapması senaryosu en az 1,25 °C sapma
üretir (5 °C × şiddet, şiddet ≥ 0,25); daha küçük sapmalar eğitim dağılımında yoktur.
Bu motor sürümünde değiştirilmedi; bir sınırdır.

**Donmuş sıcaklık sensörü (motor 0.7.0 ile kalite kuralı).** İncelemenin denemesi
(normal pencerede giriş sensörü 30. örnekten sonra sabit) motor 0.6.1'de 20/20 "belirti
yok" verdi; referans sensör için de aynısı. Yeni kural: bir sıcaklık sensörü en az 60 s
aynı değeri gösterirken aynı bölgedeki diğer sensör o sürede en az 0,25 °C değiştiyse
veri kalitesi hatasıdır ve rapor "veri yetersiz" olur. Eşik, 884 normal pencerede
(referans üreteç, `dynamic-1.0` ve `dynamic-1.1`; üç iş yükü, 2–8 kW, 18–40 °C, fan
tepkisi 1–20 s, gürültü 0 ve 0,04 °C; 600 örnek) yanlış alarm ölçülerek seçildi:

- Ham sentetik veride ardışık iki aynı değer hiç yoktur.
- 0,1 °C çözünürlüğe yuvarlanınca sabit kalma 599 s'ye kadar uzar. Yalnız süreye bakan
  bir kural sabit bir odada gerçek sensöre yanlış alarm verirdi.
- Diğer sensörün değişmesi şart koşulunca: 0,2 °C şartında yine 288 s'lik yanlış alarm
  kalır, 0,25 °C şartında 0/884.

Kuralla incelemenin denemesi giriş ve referans sensörü için 20/20 "veri yetersiz" verir.
Bölge sıcaklığı hiç değişmiyorsa donmuş sensör ayırt edilemez; gösterdiği değer o zaman
doğrudur.

**Kaba sensör çözünürlüğü (motor 0.8.0).** İkinci dış inceleme, sabit 0,25 °C şartının
kaba sensörlerde yanlış alarm verdiğini bildirdi. Deneme: normal senaryoda giriş ve
referans sıcaklığı yuvarlandı; üç iş yükü × 4,2 ve 7 kW × 20 tohum, 360 örnek (120
pencere, "inceleme ızgarası"). Motor 0.7.0'da 0,5 °C çözünürlükte koşula göre 6/20 ile
20/20 arası, 1 °C'de 0/20 ile 20/20 arası "veri yetersiz" çıktı. İnceleme 0,5 °C için
7–20/20 bildirmişti; burada en düşük değer 6/20 çıktı.

Motor 0.8.0'da diğer sensörden istenen değişim verinin ölçüm adımına bağlıdır. Ölçüm
adımı, penceredeki ardışık iki okuma arasındaki en küçük değişimdir; iki sensörden kaba
olanı sayılır. Şart: diğer sensör en az 0,25 °C **ve** en az 3 ölçüm adımı değişmiş
olmalı. Gerekçe: aynı değeri tekrarlayan sensör bir adıma kadar hareketi gizleyebilir,
diğer sensörün kendi okuması da bir adım gizler; üç adım, tekrarlayan sensörün
göstermediği en az bir tam adımlık gerçek hareket bırakır. Ham sentetik veride ölçüm
adımı sıfıra yakındır, kural motor 0.7.0 ile aynı çalışır.

Yanlış alarm ve gerçek donmayı yakalama (donma: sensör 30. örnekten sonra sabit, aynı
120 pencere; yanlış alarm ayrıca 884 normal pencerede):

| Çözünürlük | Kural | Yanlış alarm (120) | Yanlış alarm (884) | Donma yakalandı: giriş / referans (120) |
|---|---|---|---|---|
| Ham | 0.7.0 ve 0.8.0 | 0 | 0 | 104 / 103 |
| 0,1 °C | 0.7.0 ve 0.8.0 | 0 | 0 | 106 / 106 |
| 0,5 °C | 0.7.0 (sabit 0,25 °C) | 93 | 805 | 100 / 99 |
| 0,5 °C | 2 adım (seçilmedi) | 20 | 267 | 70 / 69 |
| 0,5 °C | **0.8.0 (3 adım)** | **0** | **0** | **54 / 45** |
| 1 °C | 0.7.0 (sabit 0,25 °C) | 80 | 769 | 80 / 80 |
| 1 °C | 2 adım (seçilmedi) | 19 | 119 | 45 / 27 |
| 1 °C | **0.8.0 (3 adım)** | **0** | **0** | **15 / 1** |

İki adım yanlış alarmı bitirmedi; üç adım iki kümede de 0 yanlış alarm verdi ve
seçildi. Bedeli açıktır: kaba sensörde gerçek donma daha az yakalanır. 1 °C
çözünürlükte oda 6 dakikada nadiren 3 °C değişir; donma 120 pencerenin giriş sensöründe
15'inde, referans sensöründe 1'inde yakalandı. İnceleme ızgarası rapor olarak yeniden
çalıştırıldığında motor 0.8.0'da 0,5 ve 1 °C'de hiçbir koşulda "veri yetersiz" çıkmaz.

Bu denemede ayrıca görülen ve bu sürümde değiştirilmeyen bir etki: kaba çözünürlükte
sıcaklık artışı kuralı da yuvarlamadan etkilenir. 7 kW'ta adaysız "inceleme gerekli"
ham veride sabit ve döngüsel yükte 0/20 iken, 0,5 °C'de 7/20 ve 1/20, 1 °C'de 15/20 ve
19/20 çıkar. Toplu iş yükünde ham veride de 19/20'dir; bunu kapasite notu açıklar.

**Karışık çözünürlük ve tesis ayarı (motor 0.9.0).** Motor 0.8.0 ölçüm adımını veriden
çıkarır. İki sensörün çözünürlüğü farklıysa bu tahmin yanılabilir: 1 °C'lik sensör 6
dakikalık pencerede hiç değişmeyebilir, adım o zaman yalnız ince sensörden çıkar ve kural
gereğinden sıkı olur. Deneme: aynı 120 pencere, giriş sıcaklığı 1 °C'ye, referans
sıcaklık 0,1 °C'ye yuvarlandı.

| Ölçüm adımı | Yanlış donma alarmı (120) | Donma yakalandı: giriş / referans (120) |
|---|---|---|
| Veriden (motor 0.8.0 davranışı) | 26 | 47 / 0 |
| Ekipman ayarında bildirilen 1 °C (motor 0.9.0) | 0 | 0 / 0 |

Veriden adımla "yakalanan" 47 pencerenin bir kısmı donma olmadan da alarm veren
pencerelerdir; temiz bir yakalama sayısı değildir. Motor 0.9.0'da ekipman
yapılandırmasına `analysis.temperature_resolution_c` yazılabilir; ölçüm adımı, veriden
çıkan adım ile bildirilen çözünürlüğün büyüğüdür. Bildirilen 1 °C yanlış alarmı bitirdi.
Bedeli: 1 °C çözünürlükte diğer sensörden 3 °C değişim istenir ve bu pencerelerde gerçek
donma hiç yakalanmadı. Ayar verilmezse davranış motor 0.8.0 ile aynıdır. Aynı ayar
bloğu soğutma kapasitesini (varsayılan 10 kW), anma hava debisini ve temel eşikleri
(yüksek giriş sıcaklığı, sıcaklık artışı, sensör uyuşmazlığı, kapasite oranı) tesis
başına okur; verilmeyen her değer motor varsayılanında kalır. Ölçüm:
`scripts/experiments/review_conditions.py mixed`.

**Kapasite sınırında yük.** İncelemenin 8 kW döngüsel yükte 15/20 "inceleme gerekli,
neden yok" sonucu aynen üretildi. Normal senaryoda üç iş yükü × 5–8 kW (yedi düzey) × 20
tohum = 420 pencerede nedensiz "inceleme gerekli" 108 kez çıktı. Hepsinde son üçte
birdeki BT yükü anma soğutma kapasitesinin (10 kW) en az %72'siydi. Motor 0.7.0 eşiği
%70 seçti ve bu 108 raporun hepsine "Soğutma kapasitesi sınırda" gözlemini ve bir kontrol
adımını ekler. Gözlem kendi başına alarm üretmez, yalnız bulunmuş bir anormalliği
açıklar; bu yüzden hiçbir pencerenin durumu değişmedi.

**Eksik kanallı saha dosyası (motor 0.10.0).** Alıcının tipik BMS dışa aktarımında
yalnız giriş, dönüş ve besleme sıcaklığı ile BT yükü vardı. Motor 0.9.0 böyle bir
dosyada, giriş sıcaklığı dakikalar içinde yükselse bile yalnız "veri yetersiz" diyordu.
Motor 0.10.0 ölçülen kanallara bakar: giriş sıcaklığı pencerenin ilk üçte birinden son
üçte birine en az 1 °C yükseldiyse ya da 27 °C'ye ulaştıysa rapor "inceleme gerekli"
olur. Artış sayıyla ve sürenin uzunluğuyla yazılır ("Giriş sıcaklığı 3 dakikalık
pencerede ortalama 2 °C yükseldi"), nedenin belirlenemediği söylenir ve neden adayı
üretilmez. Kontrol listesi de duruma göre yazılır: sıcaklığı yerinde doğrulamak,
ölçülmeyen tarafı (fan, soğutma ünitesi, filtre) yerinde kontrol etmek ve eksik kanalları
dışa aktarmak. Veri kalitesi sorunu olan pencerede eğilim okunmaz. Deneme: dört kanallı
dosya panelin CSV yolundan geçirildi, her hücre 20 tohumdur ve "inceleme gerekli"
sayısını verir (motor 0.11.0'da aynı):

| Senaryo | Varsayılan koşul, 360 / 600 örnek | Zor koşul, 360 / 600 örnek |
|---|---|---|
| Normal | 0/20 / 0/20 | 20/20 / 13/20 |
| Fan kaybı, sensör sapması, yük artışı, soğutma kaybı, hava akışı kısıtı, fan uyumsuzluğu, birleşik | her biri 20/20 | her biri 20/20 |
| Eksik sensör verisi | 0/20 / 0/20 | 0/20 / 0/20 |
| Haberleşme kaybı, kontrol salınımı | 0/20 / 0/20 | 20/20 / 20/20 |

Normal pencerede dört kanallı dosya, 11 kanallı motorun "inceleme gerekli" demediği
hiçbir pencerede uyarı vermedi: zor koşuldaki 20/20 ve 13/20 tam olarak 11 kanallı
motorun uyardığı pencerelerdir ve hepsinde "soğutma kapasitesi sınırda" notu vardır.
Zor koşuldaki haberleşme kaybı ve kontrol salınımı uyarısı arızadan değil, aynı zor
koşul ısınmasından gelir. Bu bir teşhis değildir: yedi arıza senaryosu aynı "neden
belirlenemedi" uyarısını alır ve birbirinden ayrılmaz. Ölçüm:
`scripts/experiments/review_conditions.py partial`.

**Kısmi kapsamda "belirti yok" ve inceleme kuyruğu (motor 0.11.0, uygulama 0.25.0).**
Alıcının üçüncü değerlendirmesinde temiz demoda 10 olayın 10'u "inceleme bekliyor"
görünüyordu; 5'i "belirti yok" sonucuydu. Dört kanallı temiz dosya da her seferinde sarı
"veri yetersiz" alıyordu (varsayılan koşulda 360 ve 600 örnekte 20/20). İki değişiklik
yapıldı:

- Motor 0.11.0, ölçülen kanallardaki kurallar hiçbir şey bulmazsa bunu kendi sonucu
  olarak yazar: "Ölçülen kanallarda belirti yok (kısmi kapsam)", giriş sıcaklığının
  değişimi ve en yüksek değeriyle. Tam teşhis yapılmadığı için API'deki durum
  "insufficient_data" kalır; rapor `PARTIAL_CLEAR` gözlemini taşır ve panel bunu gri,
  sakin bir sonuç olarak gösterir. Rapor, ölçülmeyen taraftaki bir arızanın
  dışlanamadığını yazar. Dört kanallı temiz dosya artık 20/20 bu sonucu alır.
- Uygulama 0.25.0'da yalnız bakılması gereken sonuç inceleme kuyruğuna girer. "Belirti
  yok" ve "ölçülen kanallarda belirti yok" sonuçlarının olayı kapalı olarak açılır;
  denetim izine "incelenecek bulgu olmadığı için otomatik kapatıldı" yazılır, olay
  istenirse yeniden açılır. Kuyruk "inceleme bekleyenler" süzgeciyle açılır. Teknisyen
  geri bildirimi otomatik kapananları ayrı sayar. Demo 5 kayıtla kuruluyor; kuyrukta 3'ü
  kalır.
- Uygulama 0.25.2'de sistem denetimi bir kayıt hatası buldu. Bazı ayarlar (sensör
  çözünürlüğü, kapasite kullanımı) olay kimliğine girmez. Aynı pencere bu ayar
  değiştikten sonra yeniden analiz edilince aynı olaya eklenir ve olay ilk sonuçta
  otomatik kapandıysa kapalı kalıyordu. Toplu iş yükünde (6 kW) donmuş giriş sensörüyle
  20 tohumun 20'sinde ilk analiz 1 °C çözünürlükle "belirti yok" verdi, ikincisi donmayı
  buldu ("veri yetersiz"), ama olay kapalı kaldı ve kuyruğa girmedi. Artık servisin
  kapattığı olay, yeniden oynatma olmayan ve bakılması gereken bir sonuçla kendiliğinden
  yeniden açılır; aynı deneyde 20/20 olay açıldı ve kuyruğa girdi
  (`tests/integration/test_review_queue.py`). Kişinin kapattığı olay kapalı kalır.

Bedeli ölçüldü. Dört kanallı dosyada bazı arızalar ölçülen kanallarda iz bırakmaz ve
artık sarı "veri yetersiz" yerine sakin "belirti yok (kısmi kapsam)" alıp kuyruğa
girmez: varsayılan koşulda haberleşme kaybı ve kontrol salınımı 20/20 (360 ve 600
örnek). Küçük soğutma kaybı için ayrıntı aşağıdadır. Önceki "veri yetersiz" de bu
pencerelerde arızayı göstermiyordu; değişen, olayın kuyrukta beklememesidir.

**Eksik kanalda küçük arıza (B6).** Soğutma kaybının şiddeti azaltıldıkça dört kanallı
dosyanın uyarısı kayboluyor; 11 kanallı motor bütün şiddetlerde uyarıyor. Varsayılan
koşul, 360 örnek, 20 tohum, "inceleme gerekli" sayısı:

| Soğutma kaybı şiddeti | Dört kanal | 11 kanal |
|---|---|---|
| 1,0 | 20/20 | 20/20 |
| 0,75 | 20/20 | 20/20 |
| 0,5 | 15/20 | 20/20 |
| 0,4 | 0/20 | 20/20 |
| 0,3 | 0/20 | 20/20 |
| 0,25 | 0/20 | 20/20 |

Uyarı almayan dört kanallı pencerelerin hepsi "ölçülen kanallarda belirti yok (kısmi
kapsam)" sonucunu aldı (0,5'te 5, daha küçük şiddetlerde 20). Alıcı aynı ölçümde yarım
şiddette 16/20, %30'da 0/20 buldu; fark tohumlardandır. Eşik 1 °C giriş artışıdır;
küçük bir soğutma kaybı pencerede bu artışa ulaşmaz. Ölçüm:
`scripts/experiments/review_conditions.py severity`.

**Ölçülen yükle açıklama (A3).** Alıcı 7 kW'ta normal dört kanallı verinin 18/20
"inceleme gerekli" aldığını ve ölçülen BT yükünün açıklamada kullanılmadığını yazdı.
Ölçümde 7 kW toplu iş yükü 20 tohumun 19'unda "inceleme gerekli" aldı; 11 kanallı motor
da aynı 19 pencerede uyardı ve hepsinde "soğutma kapasitesi sınırda" notu vardı. Pencere
içinde yük artmıyordu (ortanca 0,00 kW); giriş sıcaklığı yüksek yükte oturmaya devam
ederken ortanca 1,1 °C yükseldi. Durum değişmedi. Panelin "Ne oldu?" cümlesi artık
"neden belirlenemedi" yerine ısınmanın yükün kapasiteye yaklaşmasıyla uyumlu olduğunu ve
ölçülmeyen kanallar yüzünden başka bir nedenin dışlanamadığını yazar. Yük pencere içinde
arttıysa "artış yük artışıyla uyumlu" der ve olası neden "Yük artışıyla uyumlu · arıza
adayı değil" olur. Olay listesi de aynı kısa ifadeleri kullanır (A4).

**Sakin sonucun koşulları (motor 0.12.0, sistem denetimi bulgu 2 ve 3).** 10 Aralık
sistem denetimi, motor 0.11.0'ın bazı hatalı dosyaları da "belirti yok" saydığını buldu:
kural yalnız giriş sıcaklığının artışına ve en yüksek değerine bakıyordu, pencere süresine
hiç bakmıyordu. Motor 0.12.0 sakin sonuca dört koşul ekler:

- Eksik kanallı kaynakta, referans sensörü yoksa, giriş sıcaklığı besleme havası en az
  0,25 °C değişirken 60 s aynı kalmamalı; besleme ölçülmüyorsa bütün pencerede tek değer
  göstermemeli. Aksi halde donmuş sensör bildirilir ("veri yetersiz").
- Eksik kanallı kaynakta giriş 5 °C'nin altına inmemeli (ASHRAE A3 ve A4 sınıflarında
  izin verilen en düşük giriş).
- Eksik kanallı kaynakta dönüş ile besleme havası arasındaki fark ortalama 1 °C'nin
  altında kalmamalı. Bu ikisi "inceleme gerekli" verir; neden adayı üretilmez.
- Her kaynakta pencere en az 60 s ve 30 örnek olmalı. Daha kısa pencerede ne "belirti yok" ne de 11
  kanallı "arıza bulunmadı" verilir; sonuç "veri yetersiz" kalır. Anormallik bulunursa ne
  kadar kısa olursa olsun bildirilir.

Aynı dosyalar iki motorla çalıştırıldı (varsayılan normal pencere, dört kanal, CSV yolu,
tohum 0–19; "belirti yok" alan pencere sayısı):

| Dosya | Motor 0.11.0 | Motor 0.12.0 | Motor 0.12.0 sonucu |
|---|---|---|---|
| Değiştirilmemiş | 20/20 | 20/20 | belirti yok |
| Giriş 30. örnekten sonra donmuş | 20/20 | 0/20 | veri yetersiz (donmuş sensör) |
| Giriş 28 °C düşük (yaklaşık −5 °C) | 20/20 | 0/20 | inceleme gerekli (düşük sıcaklık) |
| Besleme = dönüş | 20/20 | 0/20 | inceleme gerekli (fark yok) |
| İlk 3 satır | 20/20 | 0/20 | veri yetersiz (pencere kısa) |
| İlk 30 satır (29 s) | 20/20 | 0/20 | veri yetersiz (pencere kısa) |
| İlk 61 satır (60 s) | 20/20 | 20/20 | belirti yok |

Eşikler ölçümle seçildi. İkizin 11 senaryosunda, iki koşulda, en düşük giriş 21,7 °C ve
en küçük ortalama dönüş–besleme farkı 4,2 °C oldu. Hiçbir pencerede giriş, besleme
değişirken 60 s aynı kalmadı. LBNL vekil eşlemesinde (giriş yerine besleme havası) en
düşük değer 6,7 °C, arızasız günlerde en küçük fark 2,05 °C'dir. 10 °C alt sınır 18
arızalı günü işaretlerdi (17'si çatı tipi ünitede). O dosyada arızasız gün olmadığı için
bu düşük değerlerin arızadan mı, olağan besleme sıcaklığından mı geldiği ayırt edilemez;
kural bir veri merkezi girişi içindir. 5 °C bu verideki hiçbir günü işaretlemez. Dönüş
havasına karşı donma kontrolü de 0,25 °C şartıyla 13 arızasız MZVAV gününün 10'unu
yanlış işaretlerdi. Bu yüzden 5 °C ve besleme havası seçildi. 60 s donmuş sensör kuralının süresi, 30 örnek
API'nin en küçük senaryo penceresidir. Kalan: BT yükü sabit 0 kW olan dosya, giriş
sıcaklığı değişiyorsa hâlâ "belirti yok" alır; donmuş yük sensörü ile gerçekten boş oda
bu kanallardan ayırt edilemez. Ölçüm: `scripts/experiments/review_conditions.py calm`;
testler `tests/integration/test_engine_0120_rules.py`.

**Sakin sonucun üst sınırı (motor 0.13.0, sistem denetimi bulgu 11).** Artış kuralı
pencerenin ilk ve son üçte birinin ortalamasını karşılaştırır; kurallar 6 dakikalık
pencereyle ayarlandı. Saatte bir satırlık 600 satırlık dosya 25 gündür ve üçte biri
yaklaşık 8 gündür. Bir günlük ısınma o ortalamayı az değiştirir ve motor 0.12.0 böyle
dosyalara "belirti yok" verdi. Motor 0.13.0, 12 saatten uzun pencereye ne "belirti yok"
ne de 11 kanallı "arıza bulunmadı" verir; sonuç "veri yetersiz" kalır ve rapor daha kısa
bir dönem ya da daha sık örneklenmiş veri ister. Anormallik bulunursa yine bildirilir.
Aynı dosyalar iki motorla çalıştırıldı (varsayılan normal pencere, 600 satır, dört kanal,
CSV yolu, tohum 0–19; "belirti yok" alan pencere sayısı):

| Dosya | Motor 0.12.0 | Motor 0.13.0 | Motor 0.13.0 sonucu |
|---|---|---|---|
| Saatte bir satır (25 gün), değiştirilmemiş | 20/20 | 0/20 | veri yetersiz (pencere uzun) |
| Saatte bir satır, son 24 satırda giriş +3 °C (1 gün) | 20/20 | 0/20 | veri yetersiz (pencere uzun) |
| Saatte bir satır, son 72 satırda giriş +2 °C (3 gün) | 20/20 | 0/20 | veri yetersiz (pencere uzun) |
| Saatte bir satır, son 200 satırda giriş +3 °C (8 gün) | 0/20 | 0/20 | inceleme gerekli (artış) |
| Dakikada bir satır (10 saat) | 20/20 | 20/20 | belirti yok |
| Dakikada bir satır, son 60 satırda giriş +3 °C (1 saat) | 20/20 | 20/20 | belirti yok (artış bulunmadı) |
| 72 saniyede bir satır (12 saat) | 20/20 | 20/20 | belirti yok |
| 73 saniyede bir satır (12,1 saat) | 20/20 | 0/20 | veri yetersiz (pencere uzun) |

Yeni kural kısa artışı bulmaz; yalnız uzun pencerede "belirti yok" demeyi bırakır. Bir
günlük ısınma 25 günlük dosyada hâlâ görünmez; dönem kısaltılıp yeniden analiz
edilmelidir. 8 günlük artış iki motorda da 20/20 bulundu. Seyrelme sınırın içinde de
kalır: 10 saatlik pencerenin son saatindeki 3 °C'lik artış iki motorda da 20 pencerenin
20'sinde "belirti yok" aldı (son üçte bir 200 dakikadır; ortalama farkı 1 °C eşiğine
ulaşmaz). Bu, bölüm 6'daki "eksik kanalda küçük arıza kaçar" sınırına girer. 12 saat ölçümle seçilmiş en iyi
değer değildir: halka açık bina verisinin günleri 600 dakikalık satırdır (08:00–17:59,
10 saatten kısa) ve bu sınır onları korur. Ölçüm:
`scripts/experiments/review_conditions.py long`; testler
`tests/integration/test_engine_0130_rules.py`.

**Değişmeyenler ve eski kayıtlar.** 22 vakalık uçtan uca değerlendirmenin bütün vaka
sonuçları motor 0.6.1, 0.7.0, 0.8.0, 0.9.0, 0.10.0, 0.11.0, 0.12.0 ve 0.13.0'da aynıdır;
yalnız süreler değişti (0.11.0 ile 0.12.0, 0.12.0 ile 0.13.0 arasında 66'şar yöntem/vaka
satırı karşılaştırıldı). Bu
bölümdeki donma, çözünürlük, kapasite, fan, sapma, dört kanal ve soğutma kaybı şiddeti
ölçümleri de 0.12.0 ve 0.13.0'da aynıdır (aynı betik iki motorda çalıştırıldı; eksik kanal kuralı
yalnız ölçülmeyen kanalı olan pencereye, "belirti yok" sonucu yalnız ölçülen kanallarda
anormallik olmayan böyle bir pencereye uygulanır; ölçümlerin pencereleri 60 s ve 30
örnekten uzun, 12 saatten kısadır).
Eski kayıtlar, sonradan eklenen kurallar kapalı olarak yeniden oynatılır ve birebir aynı
sonucu verir: motor 0.6.1 kayıtları üç kural kapalı, motor 0.7.0 kayıtları ölçüm adımı
kuralı kapalı, motor 0.8.0 kayıtları bildirilen çözünürlük kapalı, motor 0.9.0 kayıtları
eksik kanal kuralı kapalı, motor 0.10.0 kayıtları "belirti yok" sonucu kapalı, motor
0.11.0 kayıtları sakin sonucun koşulları kapalı, motor 0.12.0 kayıtları 12 saat sınırı
kapalı (iki gerçek 0.6.1, bir gerçek 0.7.0, bir
gerçek 0.8.0, dört kanallı bir gerçek 0.9.0, dört kanallı normal bir gerçek 0.10.0 ve
girişi donmuş dört kanallı bir gerçek 0.11.0 ve saatte bir satırlık 30 satırlık (29 saat)
dört kanallı bir gerçek 0.12.0 kaydıyla test edildi). Yeniden oynatma olayın durumunu
değiştirmez; bu sürümden önce açılmış olaylar kendiliğinden kapanmaz.

## 4. Gerçek bina verisi: 44 arızalı günün 0'ında teşhis

Kaynak: [PUBLIC_DATA_LBNL_AFDD.md](PUBLIC_DATA_LBNL_AFDD.md) (LBNL AFDD, OpenEI 910,
CC BY 4.0). Veri, dört gerçek klima santrali ve çatı tipi ünitesinden 62 gündür:
44 gün arızalı, 18 gün arızasız.

- Eşik, core6 ve mvp12 yöntemleri **44 arızalı günün 0'ında** teşhis üretti (aralık
  0–0,08). Her gün "veri yetersiz" ile sonuçlandı.
- **Neden:** Bu tesisler, yöntemin ihtiyaç duyduğu kanalları ölçmüyor: IT yükü, fan geri
  bildirimi, soğutma gücü, referans sıcaklık sensörü ve nem. Model bu kanallar olmadan
  uygulanamaz. Sonuç, modelin "yanlış tahmin" etmesinden değil, veri merkezi kanal
  sözleşmesinin bina santrali ölçümleriyle örtüşmemesinden gelir.
- Gerçek veri, sentetik testlerde görünmeyen bir kusuru ortaya çıkardı: ölçülmeyen kanal
  "sensör kaybı" sayılıyordu. Düzeltmeden sonra yanlış sensör kaybı adayı 62 günden 1
  güne indi; kalan gün gerçek bir 27 dakikalık veri kesintisidir.
- Betimsel kontrol: soğutmayı kesen arıza (vana tam kapalı) sıcaklıkta açıkça görünür.
  Kontrolörün telafi ettiği arızalar (kaçak, damper sıkışması) neredeyse iz bırakmaz.
- Sınıflandırıcı yalnız simülasyon verisiyle eğitildi. Bu sonuç tezin son aşamasında
  düzeltilmeye çalışılmadı; tezin sınırıdır (bkz. bölüm 6 ve 7).

**Kanal kapsamı (motor 0.9.0).** Kapsam raporu, bir pencerede hangi kanalların
ölçüldüğüne göre teşhis edilebilen ve edilemeyen arıza sınıflarını gerekçesiyle listeler.
Panelde olay raporunda, komut satırında ve LBNL deneyinin `report.json` dosyasında
görünür. Aynı 62 günde yeniden çalıştırıldı; kapsam her dosyada günden güne değişmedi:

| Dosya | Gün | Ölçülen kanal: sıkı / vekil eşleme | Teşhis edilebilen sınıf |
|---|---|---|---|
| SZCAV | 15 | 4/11 / 5/11 | F03, F08 |
| SZVAV | 11 | 4/11 / 5/11 | F03, F08 |
| MZVAV-2-1 | 15 | 4/11 / 5/11 | F03, F08 |
| RTU | 21 | 3/11 / 4/11 | F03, F08 |

Her yerde teşhis edilebilen iki sınıf, eksik sensör verisi (F03) ve haberleşme kaybı
(F08), veri kalitesinden ve zaman damgalarından çıkarılır; belirli bir kanal istemez.
Fiziksel sınıfların çoğunda kuralın okuduğu kanal ölçülmüyor; IT yükü, fan geri
bildirimi ve soğutma gücü hiçbir dosyada yok. Tek istisna kontrol salınımıdır (F09):
santrallerin vekil eşlemesinde kuralın okuduğu giriş sıcaklığı ve fan komutu ölçülür,
ama bu motor sürümü fiziksel teşhis için 11 kanalın hepsini ister. Kapsam raporu böylece
0/44 sonucunu gün gün açıklar. Skorlar değişmedi: 44 arızalı günün 0'ında "inceleme
gerekli", 62 günün hepsinde "veri yetersiz".

**Ölçülen kanallarda anormallik (motor 0.10.0).** Aynı 62 gün eksik kanal kuralıyla
yeniden çalıştırıldı. Sıkı eşlemede giriş sıcaklığı kanalı olmadığı için sonuç aynıdır.
Vekil eşlemede (santralin besleme havası giriş sıcaklığı yerine) core6 ve mvp12 44
arızalı günün 1'inde "inceleme gerekli, neden belirlenemedi" dedi: SZVAV, 15 Eylül 2017,
ısıtma serpantini vanası %50'de takılı, besleme havası 27 °C'ye ulaştı. 18 arızasız günün
0'ında uyarı çıktı. Eşik yöntemi değişmedi (0/44). Kural bu veride neredeyse hiç
tetiklenmez, çünkü kontrolör telafi eder: besleme havasının ilk üçte birden son üçte
bire değişimi arızasız günlerde −3,05 ile 0,84 °C (ortanca −0,06), arızalı günlerde −5,21
ile 0,81 °C (ortanca −0,27) arasındadır; hiçbiri 1 °C'ye ulaşmaz. Bina santrali bir veri
merkezi ünitesi değildir; bu sonuç saha başarısı ya da başarısızlığı olarak okunmamalıdır.

**Ölçülen kanallarda belirti yok (motor 0.11.0).** Aynı 62 gün yeniden çalıştırıldı.
Skorlar, kapsam ve gün gün durumlar değişmedi (44 arızalı günün 0'ında teşhis; vekil
eşlemede 1 gün "inceleme gerekli"). Sıkı eşlemede giriş sıcaklığı ölçülmediği, eşik
yöntemi de bu kuralı kullanmadığı için bütün günler "veri yetersiz" kalır. Vekil eşlemede
core6 ve mvp12 için yeni sonuç şöyledir: 18 arızasız günün 18'i ve **44 arızalı günün
35'i** "ölçülen kanallarda belirti yok (kısmi kapsam)" aldı; 8 arızalı gün veri kalitesi
yüzünden "veri yetersiz" (7'sinde hava sıcaklığı sırası ihlali, 1'inde eksik değer), 1
gün "inceleme gerekli" kaldı.
Panelde bu 35 gün olay olarak kaydedilir ama otomatik kapanır ve inceleme kuyruğuna
girmez. Bu, kısmi kapsamda sessizliğin bedelidir: kontrolörün telafi ettiği arızalar
ölçülen kanallarda iz bırakmaz. "Belirti yok" bu yüzden "arıza yok" diye okunamaz; rapor
ve panel bunu her sonuçta yazar. Bina santrali bir veri merkezi ünitesi olmadığı için bu
sayı bir saha kaçırma oranı değildir; ama pilotta ölçülmesi gereken ilk risk budur
(bölüm 8). Kuyruğa giren günler böylece arızalı günlerin 9/44'ü, arızasız günlerin
0/18'idir. Ölçüm: `scripts/experiments/lbnl_afdd_review.py`; `report.json` yöntem başına
`observation_days`, `days.csv` her gün için `observations` sütununu taşır. Motor 0.12.0
ile aynı 62 gün yeniden çalıştırıldı; gün gün gözlemler değişmedi (35/44 ve 18/18 "belirti
yok"). Sakin sonucun yeni koşulları bu verideki 35 kaçırılmış arızalı günün hiçbirini
yakalamaz: o günlerde ölçülen kanallar düzgündür (bölüm 3). Motor 0.13.0 ile de aynı 62
gün yeniden çalıştırıldı; `days.csv` birebir aynı çıktı. Günler 10 saatten kısa olduğu
için 12 saat sınırı onlara uygulanmaz.

## 5. Savunulabilir ve savunulamaz iddialar

Savunulabilir:

- Sentetik ikizde, 11 kanallı pencerelerde akış arızaların çok büyük kısmında alarm
  verir: 22 vakalık değerlendirmede 20 arızanın 20'sinde, 4.000 pencerelik testte
  arızalı 3.546 pencerenin 3.512'sinde (%99,0). Öğrenilmiş imza, aday sıralamasını kural
  tabanlı yönteme göre belirgin biçimde iyileştirir.
- Sentetik test kümesinde model olasılıkları iyi ayarlıdır: kalibrasyon hatası (ECE, 10
  aralık) 0,005. Bu yalnız ikizin kendi dağılımında ölçüldü.
- Her aday ham ölçümden yeniden hesaplanan kanıta bağlıdır. Veri yetersizse sistem
  teşhis uydurmaz, çekimser kalır.

Savunulamaz:

- "Akış sentetik ikizde hiçbir arızayı kaçırmaz." Testte arızalı pencerelerin %1'i
  alarmsız kaldı (34/3.546). Küçük arızalar kaçar: 0,5 °C sensör sapması 0/20, dört
  kanallı dosyada şiddeti 0,4 ve altındaki soğutma kaybı 0/20 (bölüm 3).
- "Sistem gerçek tesiste %95 doğrulukla arıza bulur." Saha doğruluğu hiç ölçülmedi.
- "Fan kaybı ile fan uyumsuzluğu güvenilir biçimde ayrılır." Pasif ölçümle isabet
  yaklaşık %81'dir. Fan adım testi ikizde 160/160 ayırdı, ama gürültüsüz ikizde ve
  kısmen kurgu gereği; sahada ölçülmedi (bölüm 2).
- "«Yüksek güven» arızanın gerçek olasılığıdır." Model olasılıkları sahada kalibre
  edilmedi; ayrı bir kalibrasyon adımı da yoktur. Sentetik testteki düşük ECE gerçek
  tesisteki olasılığı göstermez. Panel bu yüzden Yüksek / Orta / Düşük güven yazar; sayı yalnız açılır ayrıntıda ve
  "kalibre edilmedi" notuyla durur.
- Komut satırının referans üretecindeki küçük model hatası bir doğrulama değildir. O
  üretici modelle aynı denklemi ve parametreleri kullanır; bu değer yalnızca
  öz-tutarlılıktır. Beş arıza senaryosu ve beş tohumla (25 pencere, 120 örnek)
  ortalama MAE şöyledir: referans üreteç 0,020 °C, `dynamic-1.0` 0,000 °C, modelden
  ayrışan `dynamic-1.1` 0,096 °C (en düşük 0,025, en yüksek 0,213). Ölçüm:
  `scripts/experiments/model_error_by_generator.py`. Hiçbiri saha hatası değildir.
- "Sistem küçük sensör sapmalarını yakalar." 0,5 °C sapma 0/20 yakalandı (bölüm 3).
- "Sistem donmuş sensörü yakalar." Yalnız giriş ve referans sıcaklık sensöründe, yalnız
  bölge sıcaklığı değişirken; 1 °C çözünürlükte 120 donmanın 15'i ve 1'i (bölüm 3).
- "Fan kaybı yüksek olasılıkla gösterildiyse kesindir." Zor koşulda ve geç başlayan
  arızada fan kaybı çoğunlukla fan uyumsuzluğu sanıldı (bölüm 2).
- "Eksik kanallı dosyada «inceleme gerekli» bir arızayı gösterir." Zor koşulda normal
  pencere de aynı uyarıyı alır (360 örnekte 20/20) ve uyarı arızaları ayırmaz (bölüm 3).
- "«Ölçülen kanallarda belirti yok» arıza olmadığını gösterir." Dört kanallı dosyada
  şiddeti 0,4 ve altındaki soğutma kaybı, haberleşme kaybı ve kontrol salınımı 20/20 bu
  sonucu alır ve olay otomatik kapanır (bölüm 3). Gerçek bina verisinde 44 arızalı günün
  35'i de bu sonucu aldı (bölüm 4).

## 6. Modelin ve kapsamın sınırları

Bunlar bu turda düzeltilmeye çalışılmadı; tezde sınır olarak yazılır.

1. **Yalnız simülasyonla eğitildi.** Sınıflandırıcı dijital ikizin ürettiği veriyle
   eğitildi ve test edildi; sahada hiç ölçülmedi. Halka açık gerçek bina verisinde (LBNL)
   11 kanalın 3–5'i var ve 10 sınıftan yalnız 2'si teşhis edilebilir; 44 arızalı günün
   hiçbirinde teşhis üretilmedi (bölüm 4). Gerçek tesisteki doğruluk ölçülmedi.
2. **Fan kaybı ile fan uyumsuzluğu karışabilir.** Sentetik testte iki sınıf yaklaşık
   %81 ayrılır; zor koşulda 20 fan kaybının 16'sı, geç başlayan arızada 20'sinin 20'si
   ilk adayda uyumsuzluk sanılır (bölüm 2, tohum 0–19). Panel ikisinin karışabileceğini ve ayırt edici fan testini yazar;
   bu durumda güveni en fazla "Orta" gösterir. Fan adım testi ikizde 160/160 ayırdı;
   sahada denenmedi.
3. **0,5 °C sensör sapması yakalanmaz, 1 °C yakalanır.** 0,3 ve 0,5 °C: 0/20; 1 °C:
   20/20 (bölüm 3).
4. **Donma kontrolü yalnız iki sıcaklık sensöründe.** Giriş ve referans sıcaklık
   sensörü birbirine karşı denetlenir; referans yoksa giriş besleme havasına karşı ya da
   bütün pencerede tek değer gösterip göstermediğine göre denetlenir (motor 0.12.0). Fan
   geri bildirimi, hava debisi, soğutma gücü, IT yükü, nem, üfleme, dönüş ve ortam
   sıcaklığı donarsa uyarı verilmez. Kaba
   çözünürlükte iki sıcaklık sensörünün donması da daha az yakalanır (bölüm 3).
5. **Panelden CSV yükleme dar tutuldu.** Panel bir CSV dosyasını `canovatwin-dataset`
   ile aynı doğrulayıcıdan geçirip analiz eder: en fazla 1 MB, virgül ya da noktalı
   virgül ayırıcı, nokta ya da virgül ondalık, ofsetsiz zamanlar için seçilen saat
   dilimi. Dosyanın tamamı biçim için denetlenir (en çok 100.000 satır), ama **yalnız son
   3–600 satır incelenir**; rapor ve panel bunu dosya adıyla birlikte yazar. Son satırı
   sunucu saatinden 5 dakikadan fazla ileride olan dosya reddedilir. Eşlenmeyen
   kanal "ölçülmüyor" sayılır; 11 kanalın hepsi yoksa neden teşhisi yapılmaz, yalnız
   ölçülen kanallardaki anormallik nedensiz bildirilir; anormallik yoksa ve pencere en az
   60 s ve 30 satır, en fazla 12 saatse "ölçülen kanallarda belirti yok (kısmi kapsam)" denir ve olay
   otomatik kapanır (bölüm 3 ve 4). Dosya elle yüklenir; canlı bağlantı yoktur. Yüklenen dosyalar
   varsayılan olarak sentetik ünitelerden ayrı "Saha verisi (yüklenen)" ekipmanına
   kaydedilir.
6. **Olasılıklar kalibre edilmedi.** Ayrı bir kalibrasyon adımı uygulanmadı;
   sentetik test kümesinde kalibrasyon hatası (ECE) 0,005 ölçüldü, sahada ölçülmedi.
   Panel güven düzeyini Yüksek (≥ 0,80), Orta (0,50–0,80) ve Düşük (< 0,50) diye
   gösterir. Güven bantları sabit eşiklerden gelir; okumayı kolaylaştırır, sahadaki
   gerçek olasılığı göstermez.
7. **Eksik kanalda küçük arıza kaçar.** Dört kanallı dosyada yarım şiddetteki soğutma
   kaybı 20 pencerenin 15'inde, şiddeti 0,4 ve altındaki soğutma kaybı hiçbirinde
   yakalanmadı (eşik 1 °C giriş artışı; 11 kanalla hepsi 20/20). Artış pencerenin ilk ve
   son üçte birinin ortalamasıyla ölçüldüğü için kısa bir artış uzun pencerede seyrelir:
   dakikada bir satırlık 10 saatlik pencerede son saatindeki 3 °C artış 20 pencerenin
   20'sinde kaçtı (bölüm 3). Bu pencereler "ölçülen
   kanallarda belirti yok" alır ve olay otomatik kapanır (bölüm 3). Gerçek bina verisinde
   44 arızalı günün 35'i aynı sonucu aldı (bölüm 4). "Belirti yok" arıza yok demek
   değildir. Bu bilinçli bir karardır: alıcının istediği sakin sonuç ve temiz kuyruk,
   sessiz kaçırma riskiyle birlikte kabul edildi; risk kodla değil, bu sınırın her raporda
   ve sunumda yazılmasıyla karşılanır (son alıcı değerlendirmesi, seçenek a).

## 7. Sahaya geçmek ve gelecek çalışma

Kod bu turdan sonra donduruldu (uygulama 0.25.1, motor 0.11.0). Sistem denetiminden sonra
yalnız otomatik yeniden açma hatası düzeltildi (uygulama 0.25.2, motor değişmedi), sonra
sakin sonucun koşulları eklendi (uygulama 0.26.0, motor 0.12.0; bölüm 3), sonra API
sınırları düzeltildi (uygulama 0.26.1: ileri tarihli başlangıç 500 yerine 422 verir,
sunucu saatinden ileri tarihli CSV ve sentetik üniteye CSV reddedilir). Uygulama
0.26.2'de tez ve README metni düzeltildi (alarm iddiası, rollerin ne olduğu, kalibrasyon,
kısmi kapsam sınırları). Son olarak kalan küçük bulgular ele alındı (uygulama 0.27.0,
motor 0.13.0). Senaryo tohumu da akıştaki gibi ±(2^53 − 1) ile sınırlandı: panel JSON
sayılarını JavaScript sayısı olarak okur ve 2^53 + 1 tohumu kayıtta doğru, panelde 2^53
görünüyordu. Yüklenen dosyanın adından yön denetim karakterleri (U+202E gibi) atılır;
"x", U+202E ve "gpj.csv"den oluşan ad ekranda "xvsc.jpg" gibi görünüyordu, artık
"xgpj.csv" saklanır. 12 saatten uzun pencere "belirti yok" almaz (bölüm 3). Analiz süresi
bütçesi (duvar saatiyle 5 s) için kod değiştirilmedi: 600 örneklik 66 analizde (11
senaryo, 3 tohum, belgeli ve belgesiz) en yavaşı 25,9 ms sürdü, bütçenin yaklaşık 190'da
biri. Bütçe aşılırsa rapor yerine `DEADLINE_EXCEEDED` engeli döner; yavaş makinede sonuç
böyle farklı olabilir, ama sessizce başka bir teşhis olmaz. Yavaş bir makinede
denenmedi.
Aşağıdakiler tezde gelecek çalışma olarak kalır.

1. Hedef tesisin kendi kanalları: en azından IT yükü, fan komutu ve fan geri bildirimi,
   soğutma gücü ve bağımsız bir referans sıcaklık sensörü.
2. Bakım kayıtlarından etiketlenmiş saha pencereleri ve bunlarla yeniden eğitim. Saha
   test kümesinde hedef tutmayan model kurulmaz ([LEARNING.md](LEARNING.md)).
3. Normal işletimde saatlik yanlış alarm ve başlangıç anı tahmin hatasının sahada
   ölçülmesi.
4. Donma kontrolünün diğer kanallara genişletilmesi ve fan adım testinin gerçek bir
   fanda denenmesi.
5. Kanal sayısına göre kademeli teşhis: fiziksel teşhisin 11 kanalın hepsi yerine
   yalnız kuralın okuduğu kanallarla çalışması. Motor 0.10.0 yalnız ilk basamağı atar
   (ölçülen kanalda nedensiz anormallik). Kapsam raporu her sınıfın hangi kanala bağlı
   olduğunu zaten listeler; eksik kanalla teşhisin doğruluğu ayrıca ölçülmelidir.
6. Dosyanın tamamının pencere pencere taranması ve bulunan olayların bir zaman
   çizelgesinde gösterilmesi. Bugün 100.000 satırlık dosyanın yalnız son 600 satırı
   incelenir; daha önceki bir olay görünmez.
7. Eksik kanalda küçük arızalar için eşiğin tesis verisiyle ayarlanması ya da daha uzun
   pencerede eğilim okunması (bölüm 3, B6). Bugün dört kanallı dosyada şiddeti 0,4 ve
   altındaki soğutma kaybı görünmez.

Panelde, alıcı değerlendirmesinden kalan küçük işler:

8. Kaba çözünürlükte ve kapasiteye yakın yükte normal işletimde çıkan adaysız "inceleme
   gerekli" sayısının azaltılması: artış eşiğinin bildirilen çözünürlüğe göre ayarlanması
   ve yükle açıklanan artışın ayrı sayılması. Bugün 7 kW'ta 1 °C çözünürlükte 20 normal
   pencerenin 15–19'u, ham veride toplu iş yükünde 19'u bu sonucu alır (bölüm 3; alıcı
   18/20 ve 20/20 ölçtü). Kapasite notu nedeni yazar; yuvarlamanın etkisi özet kartında
   ayrıca yazılmaz.
9. Tek adımda "kapat ve geri bildirim ver". Bugün açık bir olay önce incelemeye alınır
   (Açık → İnceleniyor), sonra kapatılırken geri bildirim seçilir.
10. Uzman (ajan) kataloğu menüde "Teknik" başlığı altında kalmalı; bugün de orada, iş
    akışı menüsünden ayrıdır.
11. Ekipman eklemek ve analiz ayarlarını değiştirmek panelden yapılabilmeli. Bugün ikisi
    de API yapılandırma dosyasına yazılır ve sunucu yeniden başlatılınca yüklenir.
12. Kısmi kapsamda kör nokta sayacı (alıcının b seçeneği). Kısmi kapsamlı temiz sonuçlar
    yine otomatik kapanır, ama Operasyon merkezinde ekipman başına "kısmi kapsamda
    izleniyor, kör nokta var" sayacı görünür: kaç sonucun yalnız ölçülen kanallara
    dayandığı ve hangi kanalların ölçülmediği. Bugün bu bilgi yalnız olay listesinde
    ("Tüm durumlar") ve raporun kanal kapsamı bölümündedir.

## 8. Ürünleşme için gerekenler

Bunlar bir alıcının satın alma kararı için istediği, bu tezde yapılmayan işlerdir.
Sistemin korunacak ilkeleri değişmez: salt okunur, bulutsuz, emin değilse çekimser,
izlenebilir sayılar ve açık yazılmış sınırlar.

1. **Canlı BMS bağlantısı.** Bugün veri dijital ikizden ya da elle yüklenen CSV'den
   gelir. Bina otomasyon sisteminden (BMS) veya PLC'den salt okunur, tek yönlü bir okuyucu
   gerekir (BACnet/IP, Modbus TCP veya OPC UA). Sistem cihaza komut yazmaz; bağlantı
   kesintisi veri kalitesi olayı olarak görünür.
2. **Kurumsal giriş ve roller.** Bugün iki paylaşılan erişim anahtarı (okuyucu ve
   yazar) var. Kurumsal kimlik doğrulama (ör. OIDC veya SAML ile tek oturum), kişi
   başına hesap, en az okuyucu, teknisyen ve yönetici rolü ve denetim izinde gerçek kişi
   adı gerekir; paylaşılan anahtar kalkar.
3. **Bildirim.** Bugün olay yalnız panelde görünür. E-posta veya Microsoft Teams
   bildirimi, nöbet saatleri, aynı olay için tekrar bildirimin bastırılması ve olayın iş
   takip sistemine (ServiceNow, Jira) aktarılması gerekir.
4. **Çoklu ünite ve veritabanı.** Bugün tek dosyalı SQLite ve tek süreçli sunucu var;
   ekipman yalnız yapılandırma dosyasından eklenir ve panelde yalnız ayarları görünür.
   Çok sayıda ünite ve eşzamanlı yazma için sunucu veritabanı (PostgreSQL, ölçümler için
   TimescaleDB), tesis–salon–ünite hiyerarşisi, yedekleme ve kayıt saklama süresi gerekir.
5. **Kalibrasyon.** Model olasılıkları sahada kalibre edilmedi (sentetik testte ECE
   0,005). Sahadan etiketli pencerelerle
   kalibrasyon ve güvenilirlik eğrisi gerekir; o zamana kadar panel yalnız Yüksek / Orta
   / Düşük güven gösterir.
6. **Saha verisi ve yeniden eğitim.** Bölüm 7'deki kanallar ve etiketli saha pencereleri.
   Teknisyen geri bildirimi (doğru teşhis, yanlış alarm, başka neden, bilinmiyor) etiket
   kaynağı olabilir; bugün denetim izine yazılır, analiz sonucunu değiştirmez.
7. **Pilot kabul ölçütleri.** Alıcı şu hedefleri önerdi; hiçbiri ölçülmedi ve pilot
   başlamadan yazılı olarak kabul edilmelidir:
   - 3 ay, 10 ünite, veri alıcının kendi BMS dışa aktarımından;
   - bakım kaydındaki soğutma arızalarının en az %60'ı teknisyenden önce bildirilir;
   - ünite başına haftada en fazla 1 yanlış alarm;
   - teknisyenlerin en az %70'i uyarıyı "faydalıydı" diye değerlendirir;
   - kısmi kapsamda kaçırılan arıza sayısı ayrıca raporlanır: bakım kaydındaki bir
     arızanın zamanını kapsayan ve "ölçülen kanallarda belirti yok" ile otomatik kapanan
     olaylar.

   Bugünkü dört geri bildirim seçeneği "faydalıydı" sorusunu doğrudan sormaz; bu ölçütün
   nasıl sayılacağı ve "teknisyenden önce" anının bakım kaydından nasıl okunacağı önceden
   tanımlanmalıdır. Alıcının dışa aktarımı büyük olasılıkla tüm kanalları taşımaz; o
   durumda bugünkü sürüm yalnız nedensiz anormallik ya da "ölçülen kanallarda belirti
   yok" bildirir ve küçük arızaları kaçırabilir (bölüm 3).
8. **Kurulum ve işletim.** Yerinde kurulum paketi (ör. Docker imajı), sürüm yükseltme
   yolu (veritabanı şeması bugün yerinde yükseltilir), otomatik yedek ve yedekten geri
   dönme denemesi, bir üniteden belirli süre veri gelmezse "veri gelmiyor" uyarısı ve
   bağımsız bir güvenlik incelemesi.
9. **Yönetici özeti ve sağlık puanı.** Tesis veya salon düzeyinde haftalık rapor: açık
   olaylar, tekrar eden arızalar ve ünite başına bir sağlık puanı. Puanın nasıl
   hesaplanacağı ve neyi göstermediği önceden yazılmalıdır.
10. **Geri bildirimden doğruluk raporu.** Teknisyen geri bildirimi bugün yalnız sayılır
    (otomatik kapanan olaylar ayrı). Dönem başına doğru teşhis, yanlış alarm ve "başka
    neden" oranını arıza sınıfına göre veren bir rapor gerekir (örnek biçim: "3 ayda 40
    uyarı, 28'i doğru"); pilot ölçütleri buradan okunur.
