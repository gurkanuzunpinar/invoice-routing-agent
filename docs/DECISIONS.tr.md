[English](DECISIONS.md) | **Türkçe**

# Tasarım kararları

Sistem neden böyle çalışıyor ve her tercih neye mal oluyor. Bir karar örnek uygulamada da varsa, ilgili fonksiyonun adı köşeli parantez içinde.

## Faturanın nereye gideceği

### 1. Fatura sorulmadan yalnızca kesin ipucuyla taşınır
Yanlış taşınan fatura yanlış şubeye kaydedilir ve sonradan bunu yakalayacak bir kontrol yoktur. Bir soru ise ekibin bir dakikasını alır. Bu yüzden ipuçlarının üç derecesi var:

- **Kesin:** istasyonun EPDK bayilik lisans numarası, ekibin koyduğu bir kural ya da ekibin o fatura için verdiği cevap. Daha zayıf bir ipucu başka şubeyi göstermiyorsa fatura sorulmadan taşınır.
- **Güçlü:** istasyona özgü bir adres, açıklamada geçen şube adı ya da geçmiş faturalardan öğrenilen bir numara. Fatura ancak ekibin beş kez onaylayıp hiç düzeltmediği bir gönderendeyse sorulmadan taşınır.
- **Orta:** gönderenin bulunduğu il ya da önceki faturaları. Tek başına hiçbir faturayı taşımaz, yalnızca öneriye yön verir.

Bedeli: ilk haftalarda daha çok soru. Ekibin cevapları kurala ve güvene dönüştükçe sorular azalıyor. [`engine.route`]

### 2. Çelişkiyi insan çözer
Aynı derecedeki iki ipucu iki ayrı şubeyi gösteriyorsa çoğu zaman biri yanıltıcıdır; örneğin teslim adresi olarak yazılmış müşteri şantiyesi. Karar yalnızca en güçlü dereceye göre verilir; o derecede iki şube çıkarsa fatura öneri olmadan ekibe sorulur. Daha zayıf bir ipucu başka şubeyi gösteriyorsa sistem yine öneri yapar, ama faturayı sormadan taşımaz. [`engine.decide`]

### 3. Bir ipucunun güvenilirliği gönderene göre değişir
Aynı tür ipucu bir gönderende doğru, başka birinde yanlış olabilir. Ulusal bir akaryakıt dağıtıcısı teslim adresine müşterinin şantiyesini yazar; bölgesel bir elektrik şirketi başka bir ilden fatura keser; bir şubenin yakınındaki nakliyeci aslında başka bir şubeye çalışır.

Sistem her gönderen için her ipucu türünü, şubesi kesin bilinen faturalarla karşılaştırıyor. Lisans numarası olan faturalar bütün ipuçlarını sınamak için kullanılıyor. Lisans yoksa güçlü ipuçları yalnızca orta derecedeki ipuçlarını sınıyor; kendilerini sınayamazlar. Bir gönderende %10'dan fazla yanılan ipucu, yalnızca o gönderenin faturalarında dikkate alınmıyor. [`engine.learn`]

### 4. Bütün şubelerde aynı olan numara şubeyi göstermez
Sayaç numarası ya da telefon hattı tek bir şubeye aittir. Abone numarası ise bütün şubelerin faturasında aynı olabilir. Bir numaranın ipucu sayılması için, şubesi bilinen faturalarının hepsinin aynı şubeye ait olması ve faturalarının en az yarısının şubesinin bilinmesi gerekiyor. Şubesi bilinen iki fatura numarayı güçlü, tek fatura orta ipucu yapıyor. [`engine.derived_evidence`]

### 5. Bizim olmayan bir lisans numarası her tahmini durdurur
Bazı faturalarda bize ait olmayan bir bayilik lisansı yazıyor, örneğin eski bir bayininki. Gönderenin geçmişi bir şubeyi işaret etse bile hangi istasyon olduğu belli değil. Sistem tahmin yürütmüyor, faturayı soruyor. Bu yüzden bazı faturalar hep sorulacak; bu bilinçli bir tercih. [`engine.derived_evidence`]

### 6. Merkez adresi ipucu sayılmaz
Gönderenler şube hangisi olursa olsun şirketin kayıtlı merkez adresini yazıyor ve bu adres istasyonlardan birinin olduğu yerde. Bu adresi ipucu saysaydık her fatura o şubeye giderdi. Kayıtlı adres hiçbir şubeyi göstermez; merkezin bulunduğu il de tek başına göstermez. [`engine.direct_evidence`]

## İnsanlar ve öğrenme

### 7. Kuralları insanlar koyar
Kendi kuralını kendisi yazan bir sistem, yanlış bir kuralı yüzlerce faturaya güvenle uygulayabilir. İş kuralları muhasebe ekibinden geliyor ve kimin, ne zaman koyduğuyla birlikte kaydediliyor. Ekibin tek bir fatura için verdiği cevap, sistemin o fatura için çıkardığı her sonucun önüne geçiyor. Denetçi kural önerebilir ama ekleyemez. Kurallar ancak insanlar cevap verdikçe çoğalıyor; ilk iki haftada 54 kural eklendi.

### 8. Tek bir düzeltme güveni sıfırlar
Güven yalnızca artsaydı, alışkanlığı değişen bir gönderen gözden kaçardı. Bir gönderen, önerileri beş kez onaylanıp hiç düzeltilmediğinde güven kazanıyor; tek bir düzeltme bunu sıfırlıyor. [`engine.Trust`]

### 9. "Taşı" ve "yerinde kalsın" için güven ayrı sayılır
Bir gönderenin taşıma önerilerinin onaylanması, hiç ipucu olmayan faturaları hakkında bir şey söylemez. Bu yüzden ikisi ayrı sayılıyor. İpucu olmayan bir fatura, ancak ekip o gönderen için yeterince "yerinde kalsın" dediyse sorulmadan bırakılıyor. Bir düzeltme iki sayacı da sıfırlıyor.

Bunu örnek uygulamayı yazarken fark ettim: sentetik veride bir fatura kimseye sorulmadan yanlış kutuda kaldı. Canlıdaki sistem hâlâ tek sayaç kullanıyor; düzeltmesi bekliyor ([canlı kayıtları](PRODUCTION_LOG.tr.md)). [`engine.Trust`]

### 10. Geçmiş aylara dokunulmaz
Önceki aylar kapandı, KDV beyannameleri verildi. Yalnızca sistemin devreye girdiği aydan itibaren tarihli faturalar taşınıyor ya da soruluyor. Üç yıllık arşiv yalnızca öğrenmek için kullanılıyor; eski hatalı kayıtlar olduğu gibi bırakılıyor.

## Dışarıdaki sistemde işlem yapmak

### 11. Taşıma, sağlayıcının listesinde görünene kadar bitmiş sayılmaz
Aktarma "başarılı" dönüp aslında olmamış olabilir ya da gerçekleştikten sonra zaman aşımına uğrayabilir. Her çalışmada sistem kendi taşıma kaydını sağlayıcının listesiyle karşılaştırıyor; yalnızca taşımadan sonra alınmış listelere bakarak. Gerçekleşmeyen taşımalar, beklenmedik bir kutuda duran faturalar, kurallar değiştiği için artık başka şubeye gitmesi gereken faturalar ve tekrar tekrar başarısız olan aktarmalar raporlanıyor. Birinin elle taşıdığı fatura, konduğu yerde kalıyor. Taşınmış bir fatura en fazla bir kez geri taşınıyor; böylece bir kural değişikliği faturayı şubeler arasında gidip getiremiyor. [`checks.review`]

### 12. Aktarma, bir çalışanın yaptığının aynısıdır
Faturaları taşımak için bir entegrasyon yok. Sistem, bir çalışanın kullandığı aktarma işlevini kullanıyor: her seferinde tek bir faturayı ve ancak kaynak kutuda o faturayla eşleşen tek bir kayıt bulduktan sonra. Sağlayıcının sisteminde başka hiçbir şeyi okumuyor ya da değiştirmiyor. Entegrasyon olmadan çalışabilmesini sağlayan bu, ama gerçek veriyle karşılaştırarak önceden denenemeyen tek kısım da bu. Bir sonraki karar buradan çıkıyor.

## Sistemi değiştirmek

### 13. Canlı ayrı bir kopya; oraya yalnızca onaylı değişiklik girer
Kendi başına kod yazıp çalıştırabilen bir ajan, faturaların nereye gideceğini değiştirememeli. Zamanlanmış görev ayrı bir canlı kopyadan çalışıyor. Bir değişiklik oraya ancak testleri geçerse ve gerçek verinin kopyası üzerinde çalıştırıldığında hiçbir faturanın kararı değişmiyorsa alınıyor. Bir karar değişiyorsa ya da değişiklik aktarma veya giriş koduna dokunuyorsa, bir insanın gerekçesiyle birlikte kayda geçen onayı gerekiyor. Yeni sürüm çökerse sistem bir kez, sorunsuz çalışan son sürüme geri dönüyor ve bu da inceleniyor. Böylece denetçi sabah dokuzda, ofiste kimse yokken bir hatayı düzeltebiliyor, ama sistemin davranışını değiştiren bir şeyi canlıya alamıyor. [`gate.release`, `gate.Deployment`]

### 14. Fatura taşıma işi denetçiyi beklemez
Görev denetçiyi bekleseydi, denetçi onu durdurabilecek bir şey daha olurdu; kullanım sınırına takılmak da gerçekten oluyor. Görev hiçbir zaman beklemiyor. Denetçi yalnızca bakılacak bir şey olduğunda çalışıyor: bir sorun, bir hata, bir çökme, haftalık rastgele kontrol ve ilk iki hafta boyunca her değişiklik. Yarıda kalan kontrol yapılmış sayılmıyor. Denetçinin notları bir sohbette değil, dosyalarda tutuluyor: öğrendikleri, açık konular, beklediği onaylar. Kullanım sınırı yüzünden yapılamayan beş kontrolün fatura taşımaya hiçbir etkisi olmadı.

### 15. Ekip ayrı bir uygulamada değil, Excel'de cevap veriyor
Ekibin neyin beklediğini ve neyin taşındığını görmesi gerekiyor, ama bir web uygulaması çalıştırılması ve korunması gereken bir şey daha demek. Her çalışma bir karar listesi (her fatura için öneri ve gerekçenin yazdığı bir Excel), bir çalışma raporu ve bir masaüstü bildirimi üretiyor. Ekip cevabını karar dosyasına yazıyor. Örnek uygulamada aynı veriden üretilen, yalnızca okunabilen bir sayfa da var; canlıdaki sistem için sıradaki adım bu. [`dashboard`]
