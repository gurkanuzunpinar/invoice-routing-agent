[English](README.md) | **Türkçe**

# Fatura Yönlendirme Ajanı

Tedarikçiler e-faturaları sık sık yanlış şubenin posta kutusuna gönderiyor. Bu sistem günde üç kez bu faturaları bulup doğru şubeye taşıyor; başında kimsenin durmasına gerek yok. Emin olmadığı faturayı muhasebe ekibine soruyor ve ekibin cevabı sonraki faturalar için kurala dönüşüyor. Her çalışmadan sonra bir yapay zekâ ajanı ne olduğunu kontrol ediyor. Ajan hataları düzeltebiliyor, ama faturaların gideceği yeri değiştiren bir düzeltmeyi insan onayı olmadan canlıya alamıyor.

17 Kasım 2026'dan beri canlıda. Bugün tek bir ofis bilgisayarında çalışıyor; bir sunucuya taşınıp 7/24 çalışabilir ([aşağıda](#bir-sunucuda-724-çalışabilir)).

> Canlıdaki kod işverenime ait ve ticari veri içeriyor, bu yüzden burada yayımlanmıyor. Bu depo bir vaka çalışması: problem, sistemin nasıl çalıştığı, arkasındaki kararlar ve canlıdaki ilk haftalar. Ticari veriler çıkarıldı, e-fatura sağlayıcısının adı verilmiyor. [`reference/`](reference/README.tr.md) içindeki kod, sentetik veriyle sıfırdan yazılmış küçük bir örnek uygulama; canlıdaki sistem değil.

---

## Problem

Bir akaryakıt perakende grubu istasyonlarını tek bir vergi numarasıyla işletiyor. e-Faturada her şubenin ayrı bir posta kutusu etiketi (PK) olabiliyor ve **faturanın hangi etikete gideceğini gönderen seçiyor**. Gönderenler de sık sık yanlış etiketi seçiyor: varsayılanı, en son kullandığını ya da merkezi.

Yanlış kutuya düşen fatura yanlış şubeye kaydediliyor. Ortada bir hata mesajı olmadığı için kimse fark etmiyor. Bu ancak biri şubelerin alışlarını tek tek kontrol ettiğinde ortaya çıkıyor; bu kontrol de her ay KDV beyannamesi hazırlanırken elle yapılıyordu. Bu kontrol yanlışların çoğunu yakalıyordu ama hepsini değil: üç yıllık arşivde, şubesi açıkça belli olan faturaların aylık kontrolden sonra bile dönemine göre %2 ile %23'ü hâlâ yanlış kutudaydı. Kontrolden önce bu oran çok daha yüksekti.

## Entegrasyon yok; sistem bir muhasebe çalışanı gibi çalışıyor

API entegrasyonu olsaydı iş çok daha basit olurdu, ama burada böyle bir imkân yoktu. Bu yüzden sistem bir muhasebe çalışanının yaptığını yapıyor: aynı kutu listelerine bakıyor, aynı ipuçlarını okuyor ve faturayı **çalışanın kullandığı aktarma işleviyle** taşıyor.

Bu yaklaşımı başka işlerde de değerli kılan şey şu: ön muhasebe ve operasyondaki pek çok rutin iş, kullanılan programların entegrasyonu olmadığı için hâlâ elle yapılıyor. Entegrasyon olmaması tasarımı da etkiliyor. Dışarıdaki sisteme dokunan tek adım aktarma; gerçek muhasebe kaydını değiştiriyor ve önceden denenemiyor. Bu yüzden bu adım olabildiğince küçük tutuluyor ve en sıkı onay kuralları ona uygulanıyor ([aşağıda](#değişiklikler-canlıya-nasıl-alınıyor)).

## Nasıl çalışıyor

```mermaid
flowchart LR
    A[Zamanlanmış çalışma<br/>günde 3 kez] --> B[Fatura arşivini güncelle<br/>yalnızca okuma]
    B --> C[Kuralları, ekip kararlarını<br/>ve geçmişi yeniden oku]
    C --> D{Kanıt}
    D -- kesin --> E[Taşı<br/>çalışanın yaptığı gibi]
    D -- belirsiz --> F[Karar listesi<br/>muhasebe ekibine]
    F -- cevaplar --> C
    E --> G[Sonraki çalışma:<br/>taşıma gerçekten olmuş mu?]
    G --> H[Yapay zekâ denetçisi<br/>çalışmayı kontrol eder]
    H -- öneriler --> F
```

- **Arşiv.** Sistem kurulurken gelen bütün faturaları indirdi: altı şube kutusundan, Ekim 2023 – Ekim 2026 arası 13.741 fatura. Her çalışmada arşive yalnızca yeni faturalar ekleniyor. Faturalar okunurken "okundu" olarak işaretlenmiyor.
- **Kurallar.** Başlangıçta muhasebe ekibinin yazdığı kurallar vardı. Aynı soru tekrar tekrar gelince ekibin cevabı yeni bir kurala dönüşüyor. Her kuralın yanında kimin koyduğu ve tarihi duruyor.
- **Kanıt.** Sistem her faturada hangi şubeye ait olduğunu gösteren ipuçlarını arıyor. İpuçlarının üç derecesi var:
  - *Kesin:* istasyonun EPDK bayilik lisans numarası.
  - *Güçlü:* istasyona özgü bir adres ya da açıklamada geçen şube adı.
  - *Orta:* gönderenin bulunduğu il ya da daha önceki faturaları.

  Karar yalnızca en güçlü ipucuna göre veriliyor. En güçlü ipuçları iki farklı şubeyi gösteriyorsa fatura ekibe soruluyor.
- **Öğrenme.** Ekip bir soruyu cevapladığında sistem bunu hem o fatura hem de o gönderen için hatırlıyor. Bazı gönderenlerde belli ipuçlarının yanılttığını da öğreniyor. Örneğin bir akaryakıt dağıtıcısı teslim adresine müşterinin şantiyesini yazıyor, bir elektrik şirketi başka bir ilden fatura kesiyor, bir abone numarası bütün şubelerde aynı. Sistem bu ipuçlarını yalnızca o gönderenin faturalarında dikkate almıyor.
- **Sormadan taşıma.** Kesin ipucu varsa ve başka bir ipucu farklı bir şubeyi göstermiyorsa fatura sorulmadan taşınıyor. Güçlü ipucuyla sorulmadan taşıma için ekibin o gönderende sistemin önerisini beş kez onaylamış ve hiç düzeltmemiş olması gerekiyor; tek bir düzeltme bu güveni sıfırlıyor. Geri kalan bütün faturalar, sistemin önerisi ve gerekçesiyle ekibin karar listesine düşüyor.
- **Taşımanın kontrolü.** Sistem, bir faturayı taşıdım demekle yetinmiyor; faturayı sağlayıcının listesinde yeni kutusunda görene kadar işi bitmiş saymıyor. Sonraki çalışmada uyuşmayan her durumu raporluyor: gerçekleşmemiş bir taşıma, birinin elle taşıdığı bir fatura ya da kurallar değiştiği için artık başka şubeye gitmesi gereken bir fatura.

Her kararın gerekçesi [docs/DECISIONS.tr.md](docs/DECISIONS.tr.md) dosyasında.

Aşağıdaki sayfa ekibin göreceği ekranın örnek uygulamadaki karşılığı. Sayfadaki bütün isimler, şubeler ve fatura numaraları uydurma.

![Örnek uygulamadaki karar sayfası](docs/dashboard.png)

## Yapay zekâ denetçisi

Bir çalışma bittiğinde sistem, sonucu kontrol etmesi için bir kodlama ajanını (Claude Code) arka planda başlatabiliyor. Bunu her seferinde yapmıyor. İlk iki hafta bir şey değiştiğinde her seferinde çalıştı; şimdi bir sorun bulunduğunda, bir aktarma başarısız olduğunda ve haftada bir rastgele kontrol için çalışıyor.

| Yapabildikleri | Yapamadıkları |
|---|---|
| çalışma raporunu okumak, verileri sorgulamak | fatura taşımak, aktarma ya da giriş koduna dokunmak |
| şüpheli taşımaları faturanın aslıyla karşılaştırmak | faturanın nereye gideceğine karar vermek: önerir, karar ekibindir |
| bir hatanın sebebini bulmak, kodu düzeltmek, test eklemek, commit atmak | kimsenin istemediği bir iş kuralı eklemek |
| yaptığı düzeltmeyi canlıya alınması için göndermek | kendi düzeltmesini onaylamak; onay adımını, yetkilerini ya da talimatını değiştirmek |
| bir sonraki kontrol için not bırakmak | şifreleri okumak, internete erişen araçları kullanmak |

Bu sınırlar yalnızca talimatta yazılı değil, teknik olarak uygulanıyor. Ajan yalnızca izin verilen komutları çalıştırabiliyor ve izin verilen klasörlere erişebiliyor; geri kalan her şey reddediliyor ([`supervisor/permissions.json`](supervisor/permissions.json); talimatın tamamı [`supervisor/SUPERVISOR.md`](supervisor/SUPERVISOR.md) dosyasında, İngilizce). Asıl güvence şu: zamanlanmış görev, ajanın değiştiremediği ayrı bir canlı kopyadan çalışıyor. Oraya bir değişiklik ancak aşağıdaki onay adımından geçerek ulaşabiliyor.

Ajan çalışamazsa, örneğin kullanım sınırına takılırsa ya da zaman aşımına uğrarsa, fatura taşıma işi bundan etkilenmiyor.

## Değişiklikler canlıya nasıl alınıyor

Kod üzerindeki değişiklikleri ya ben bir oturumda ya da denetçi yapıyor; ikisi de test kopyasında çalışıyor. Bir değişiklik canlıya ancak şu adımlardan geçerse alınıyor:

1. **Testler** geçmeli.
2. **Gerçek veriyle karşılaştırma.** Yeni sürüm ve canlıdaki sürüm, gerçek verinin bir kopyası üzerinde ayrı ayrı çalıştırılıyor. Tek bir faturada bile farklı karar çıkarsa değişiklik durduruluyor ve farklar listeleniyor. Değişiklik ancak bir insan gerekçesini yazarak onaylarsa canlıya alınıyor.
3. **Aktarma ve giriş kodu.** Bu koda dokunan her değişiklik onay istiyor, çünkü bu kısım gerçek veriyle karşılaştırılarak denenemiyor.
4. **Eski sürüme dönüş.** Yeni sürüm çökerse sistem bir sonraki çalışmada sorunsuz çalışan son sürüme geri dönüyor ve işi yeniden yapıyor. Ne olduğunu denetçi inceliyor.

İlk on altı günde 29 değişiklik bu adımlardan geçti. İkisi testlerde kaldı, on biri faturaların kararını değiştireceği için onay bekledi, biri canlıda çöktü ve sistem kendiliğinden eski sürüme döndü.

## İlk on altı gün

| | 17 Kasım – 2 Aralık 2026 |
|---|---|
| Otomatik taşınan fatura | 194 |
| Sonradan yanlış çıkan taşıma | 2; ikisini de sistemin kendi kontrolleri yakaladı ([ayrıntılar](docs/PRODUCTION_LOG.tr.md)) |
| Başarısız aktarma denemesi | 13, çoğu sağlayıcı tarafında zaman aşımı; hiçbiri faturayı yanlış şubeye göndermedi |
| Denetçi kontrolü | 46: 41'i tamamlandı, 5'i kullanım sınırına takıldı; her biri ortalama 3 dakika |
| Canlıya alma denemesi | 29: 2'si testlerde kaldı, 11'i onaya düştü, 9'u onaylandı |
| Eski sürüme otomatik dönüş | 1 |
| Kurallar | toplam 70; 54'ü bu iki haftada ekibin cevaplarından eklendi |

Ters gidenler dahil bütün kayıt [docs/PRODUCTION_LOG.tr.md](docs/PRODUCTION_LOG.tr.md) dosyasında. Canlıya almadan önce sistemi geçmiş veriyle denedim: yalnızca Eylül 2026'dan önceki faturalardan öğrendi, sonra Eylül'ün 584 faturasına karar verdi. 24'ünü otomatik taşıdı, 15'ini onaya sundu, 545'ini olduğu yerde bıraktı.

## Bir sunucuda 7/24 çalışabilir

Sistem bugün ofisteki tek bir Windows bilgisayarında, Windows Görev Zamanlayıcı ile günde üç kez çalışıyor. Bu bir bütçe tercihi; teknik bir sınır değil.

Sistemi o bilgisayara bağlayan hiçbir şey yok. Bir veri klasörü, bir git deposu ve komut satırından çalışan betiklerden oluşuyor; denetçi ajan da komut satırı aracı. Bir sunucuya taşındığında:

- bilgisayarın açık olmasına bağlı kalmadan **7/24 çalışır**;
- faturalar günde üç kez yerine **birkaç dakikada bir** kontrol edilebilir, yani yanlış kutuya düşen fatura saatlerce beklemez;
- bunun için tasarımı değiştirmek gerekmez; yalnızca zamanlayıcının taşınması yeterli.

Bu taşıma henüz yapılmadı.

## Yalnızca fatura için değil

Bu sistemde faturaya özgü olan yalnızca iki şey var: kurallar ve aktarma adımı. Geri kalan yapı, ön muhasebede ve operasyonda elle yapılan pek çok rutin işte aynen kullanılabilir:

1. Program düzenli aralıklarla çalışır ve yeni gelen işleri bulur.
2. Her işi kurallara göre değerlendirir. Eminse kendisi yapar, emin değilse bir insana sorar.
3. İnsanın verdiği cevap yeni bir kurala dönüşür; zamanla daha az soru sorar.
4. Yaptığı her işlemin gerçekten gerçekleştiğini bir sonraki çalışmada kontrol eder.
5. Bir yapay zekâ ajanı her çalışmayı denetler ve hataları düzeltir. Ama işin sonucunu değiştiren bir düzeltme, insan onayı olmadan canlıya alınmaz.

Başka bir işi bu yapıya taşımak için yalnızca üç şeyi yeniden yazmak gerekiyor: ne okunacak, neye göre karar verilecek ve işlem nerede yapılacak.

| İş | Ne okunur | Neye göre karar verilir | İşlem nerede yapılır |
|---|---|---|---|
| **Fatura yönlendirme (bu sistem)** | şubelerin e-fatura kutuları | lisans numarası, adres, gönderenin geçmişi | e-fatura sağlayıcısında faturayı doğru şubeye taşıma |
| Tahsilat eşleştirme | banka hesap hareketleri | tutar, açıklama, müşterinin önceki ödemeleri | muhasebe programında ödemeyi doğru faturayla kapatma |
| Banka mutabakatı | banka ekstresi ve muhasebe kayıtları | tarih, tutar, karşı taraf | eşleşmeyen kalemleri muhasebeye listeleme |
| Belge dağıtımı | gelen e-postalar ve ekleri | gönderen, konu, belge türü | belgeyi doğru klasöre ya da kişiye iletme |

Fatura dışındaki satırlar örnek; henüz yapılmadı.

Bu işlerin ortak noktası, kullanılan programların birbirine bağlanamaması. API ya da entegrasyon yoksa iş genellikle bir çalışana kalıyor. Bu yapı, o çalışanın yaptığını aynı adımlarla yapıyor ve emin olmadığında ona soruyor.

Aynı şirkette daha küçük ikinci bir iş zaten bu yapıyla çalışıyor: stokları ve fiyatları her gün kontrol eden bir rapor. Raporu sabit kurallar hazırlıyor, üstünde bir yapay zekâ analisti veriyi yorumluyor. Analist hiçbir şeyi değiştiremiyor ve işini belli bir süre içinde bitirmek zorunda.

## Nasıl geliştirildi

Yazılımı kendi kendime öğrendim. Kodun çoğunu kodlama ajanları yazdı; [Z raporu vaka çalışmamda](https://github.com/gurkanuzunpinar/z-report-pipeline/blob/main/README.tr.md) anlattığım yöntemle: ajanın yazdığı her şey, bağımsız bir kontrolden geçene kadar taslaktır. Burada bu kural canlıda çalışan ajan için de geçerli. Ajan önerir; kararı testler, gerçek veriyle karşılaştırma ve bir insan verir.

| Kim | Neye karar veriyor |
|---|---|
| Muhasebe ekibi | faturanın hangi şubeye ait olduğuna; bütün iş kuralları onlardan geliyor |
| Ben | insan onayı olmadan neyin yapılabileceğine, neyin kanıt sayılacağına, risk derecelerine, canlıya alınacak sürümlere |
| Kodlama ajanı, benim oturumlarımda | benimle birlikte kurduğumuz mimariye göre kodu ve testleri yazar |
| Kodlama ajanı, denetçi olarak | çalışmaları ve taşımaları kontrol eder, düzeltme önerir; düzeltmesi ancak onay adımından geçerse canlıya alınır |

## Rakamlarla

| | |
|---|---|
| Arşiv | 13.741 fatura, altı şube kutusu, üç yıl |
| Çalışma | günde 3 kez, kendi kendine, 17 Kasım 2026'dan beri |
| Kod | Python, 47 test, 39 commit |
| Teknolojiler | Python · SQLite · Excel (karar listesi) · pytest · git worktree · Claude Code · Windows Görev Zamanlayıcı |

## Bu depoda

- [`docs/DECISIONS.tr.md`](docs/DECISIONS.tr.md): tasarım kararları ve bedelleri
- [`docs/PRODUCTION_LOG.tr.md`](docs/PRODUCTION_LOG.tr.md): yaşanan sorunlar dahil canlıdaki ilk on altı gün
- [`supervisor/`](supervisor/): denetçinin talimatı ve yetki listesi; İngilizceye çevrilmiş, isimler çıkarılmış
- [`reference/`](reference/README.tr.md): sentetik faturalarla çalışan küçük bir örnek uygulama; testleri her güncellemede otomatik çalışıyor. Sekiz haftalık simülasyonda 81 faturayı kendi başına taşıyor ve hiçbirinde yanılmıyor; faturada geçen ilk şubeye taşıyan basit bir yöntem ise 148 faturayı yanlış şubeye gönderiyor. Ekibe sorulan soru haftada 13'ten 3'e iniyor.

---

Gürkan Uzunpınar · [LinkedIn](https://www.linkedin.com/in/gurkanuzunpinar) · [GitHub](https://github.com/gurkanuzunpinar)
