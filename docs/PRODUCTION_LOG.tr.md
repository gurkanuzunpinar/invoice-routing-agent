[English](PRODUCTION_LOG.md) | **Türkçe**

# Canlıda ilk on altı gün

17 Kasım – 2 Aralık 2026: günde üç zamanlanmış çalışma, başında kimse yok. Rakamlar sistemin kendi kayıtlarından alındı (taşıma kaydı, denetçi kaydı, canlıya alma kaydı ve olay kaydı). Fatura numaraları, gönderen ve şube adları çıkarıldı.

## Rakamlarla

| | |
|---|---|
| Otomatik taşınan fatura | 194 |
| Sonradan yanlış çıkan taşıma | 2 (aşağıda) |
| Başarısız aktarma denemesi | 13 |
| Deneme çalışması (karar verir ama taşımaz) | 12, devreye alırken |
| Denetçi kontrolü | 46: 41'i tamamlandı, 5'i kullanım sınırına takıldı |
| Ortalama kontrol süresi | yaklaşık 3 dakika |
| Canlıya alma denemesi | 29: 27'si testleri geçti, 11'i faturaların kararını değiştirecekti, 9 onay verildi |
| Eski sürüme otomatik dönüş | 1 |
| Kurallar | toplam 70; 54'ü bu iki haftada eklendi |

## İki yanlış taşıma

**Sonradan gelen bir kuralla çelişen cevap.** İlk gün ekip bir fatura için "A şubesine taşınsın" dedi, sistem de taşıdı. Ertesi gün ekip yeni bir kural ekledi: üzerinde araç plakası geçen fatura o aracın şubesine aittir. Bu faturanın aracı B şubesindeydi. Denetçi sonraki kontrolünde taşınmış faturanın artık kurallarla çeliştiğini fark etti ve geri taşınmasını önerdi. Sistem bir faturayı en fazla bir kez geri taşıyor; böylece kural değişiklikleri faturayı şubeler arasında gidip getiremiyor. Fatura B'ye taşındı, ertesi sabahki liste de bunu doğruladı.

**Bir gönderende yanlış ipucu.** Sistem bir faturayı, o gönderende yanlış yeri gösteren bir ipucuna dayanarak A şubesine taşıdı. Oysa bir çalışma arkadaşı faturayı zaten elle doğru şubeye taşımıştı. Sonraki çalışmada sistem faturayı ne eski ne yeni kutuda buldu, durumu raporladı ve o andan sonra faturayı arkadaşın koyduğu yerde bıraktı. Bundan genel bir kural çıktı: birinin elle taşıdığı fatura orada kalır, bir daha sorulmaz.

İki hatayı da sistemin kendi kontrolleri bir gün içinde yakaladı. Eskiden aylık kontrolde ikisi de ancak ay sonunda ortaya çıkardı.

## Yaşanan sorunlar

**Giriş üç sabah üst üste zaman aşımına uğradı.** O sabahlar hiçbir fatura taşınmadı, bir sonraki çalışmaya kaldı. Denetçi sebebi buldu: giriş adımı sayfanın tamamen yüklenmesini bekliyordu ve sayfa bazen hiç "yüklendi" durumuna geçmiyordu. Denetçi bunun yerine belirli bir öğenin görünmesini bekleyen ve gerekirse yeniden deneyen bir düzeltme yazdı, commit etti ve canlıya alınması için gönderdi. Değişiklik giriş koduna dokunduğu için ben onaylayana kadar bekletildi.

**İş olduktan sonra gelen zaman aşımları.** "Başarısız" görünen aktarmaların bir kısmı aslında başarılıydı: sağlayıcı taşımayı kabul etmiş, cevap geç gelmişti. Böyle bir durumda körlemesine yeniden denemek faturayı iki kez taşıyabilirdi. Bu yüzden aktarma adımı, kaynak kutuda o faturayla eşleşen tek bir kayıt bulamazsa hiçbir şey yapmıyor; gerçekte ne olduğu bir sonraki listede netleşiyor. 13 başarısız denemenin çoğu böyle sonuçlandı.

**Yanlış sebebe bağlanan bir eski sürüme dönüş.** 21 Kasım'da yeni bir sürüm canlıya alındıktan hemen sonra bir çalışma çöktü ve sistem, tasarlandığı gibi sorunsuz çalışan son sürüme döndü. Denetçi sorunun yeni kodda olmadığını buldu: ekibin karar dosyasındaki bozuk bir satır dosyayı okuyan kodu çökertmiş, bir karar da kaybolmuştu. Bundan sonra iki şey değişti: bozuk satırlar artık bir uyarıyla atlanıyor ve sistem çökmek yerine kendi önerisine göre devam ediyor; ekipten de kaybolan kararı yeniden girmesi istendi. Sistem kötü bir sürümle kötü bir girdiyi birbirinden ayıramıyor; bu yüzden her eski sürüme dönüş olduğu gibi kabul edilmiyor, inceleniyor.

**Denetçinin komutları reddedildi.** İki gün boyunca denetçi, bakması gereken konularda "yapılacak bir şey yok" raporu verdi. Sebebi, komutlarının izin listesindeki biçime uymamasıydı (komutun başına eklenen bir klasör yolu ya da art arda bağlanmış iki komut). Komutlar reddedildi; izin listesi de zaten bunun için var. Düzeltme iki yere girdi: talimata (her seferinde tek komut, listedeki biçimiyle) ve kayda. Kayıt artık her reddi gösteriyor; böylece reddedilen bir komut "yapılacak bir şey yok" ile karıştırılamıyor.

**Kullanım sınırları.** Beş kontrol aboneliğin kullanım sınırında yarıda kaldı. Fatura taşıma işi normal şekilde devam etti. Yarıda kalan kontrol yapılmış sayılmadığı için bir sonraki çalışmada aynı durum yeniden kontrol ediliyor.

## Denetçi aslında ne yaptı

Kontrollerin çoğu kod değişikliği olmadan bitiyor. Asıl katkısı kontrolde ve tuttuğu notlarda:

- her otomatik taşımayı faturanın aslıyla karşılaştırdı ve bir sonraki listede doğruladı
- ekibi bekleyen her fatura için öneri ve gerekçe yazdı; ekip sabah soruları önceden incelenmiş olarak buluyor
- tekrarlayan uyarıların sebeplerini not etti; sonraki kontrol aynı şeyi baştan çözmek zorunda kalmıyor
- birkaç düzeltme yaptı; her birini testiyle birlikte yazdı ve her biri onay adımından geçerek canlıya alındı

## Bu vaka çalışmasını yazarken bulunan açık

Örnek uygulamayı yazarken canlıdaki sistemde hâlâ duran bir açık ortaya çıktı. Güven her gönderen için tek bir sayaçla tutuluyor ve iki ayrı iş için kullanılıyor: güçlü ipucuyla faturayı sormadan taşımak ve hiç ipucu olmayan faturayı sormadan yerinde bırakmak. Yani taşıma önerileri beş kez onaylanmış bir gönderenin ipucu olmayan bir faturası, kimseye sorulmadan yanlış kutuda kalabilir. Sentetik veride bu sekiz haftada bir kez oldu. Örnek uygulama ikisini ayrı sayıyor ve bunu kontrol eden bir testi var. Canlıdaki sistemin düzeltmesi bekliyor.
