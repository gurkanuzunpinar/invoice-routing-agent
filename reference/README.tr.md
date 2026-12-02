[English](README.md) | **Türkçe**

# Örnek uygulama

Fatura yönlendirme motorunun ve kontrollerinin, sentetik veriyle sıfırdan yazılmış küçük ve çalıştırılabilir bir sürümü. Bütün isimler, yerler, lisans numaraları ve kodlar uydurma. Yalnızca Python'un standart kütüphanesini kullanıyor; testler için `pytest` gerekiyor.

```
python -m router.evaluate     # sekiz haftalık simülasyon, basit bir yöntemle karşılaştırmalı
python -m router.dashboard    # out/dashboard.html sayfasını üretir
python -m pytest -q
```

## İçinde ne var

| Modül | Ne yapıyor |
|---|---|
| `synth.py` | Dört şubeli bir şirket ve alışkanlıkları canlıdaki sistemden alınmış sekiz gönderen. Tuzaklar da var: teslim adresine müşterinin şantiyesini yazan bir dağıtıcı, başka ilden fatura kesen bir elektrik şirketi, bütün şubelerde aynı olan bir abone numarası, kendi ilinden uzaktaki bir şubeye çalışan bir nakliyeci, bize ait olmayan bir bayilik lisansı ve bir şubeyle aynı sokakta görünen merkez adresi |
| `engine.py` | İpucu dereceleri, çelişkiler, her gönderende hangi ipucunun yanılttığını öğrenme, şubeye ait numaralar, ekibin cevaplarından öğrenme ve gönderen bazında güven ("taşı" ve "yerinde kalsın" için ayrı ayrı) |
| `checks.py` | Taşımadan sonraki kontroller: doğrulanamayan taşıma, iki kez kaydedilen taşıma, elle taşınan fatura, kuralı sonradan değişen fatura, gerçekleştikten sonra zaman aşımına uğrayan aktarma, vazgeçilen fatura |
| `gate.py` | Canlıya alma adımı (testler; gerçek veriyle karşılaştırmada hiçbir kararın değişmemesi ya da bir insanın onayı; aktarma kodu için her zaman onay) ve eski sürüme otomatik dönüş |
| `dashboard.py` | Muhasebe ekibi için yalnızca okunabilen sayfa: onları bekleyen faturalar, sorulmadan taşınanlar, geçerli kurallar |
| `evaluate.py` | Simüle edilen bir ekibin bütün soruları cevapladığı haftalık simülasyon; karşılaştırma için yanında basit bir yöntem |

## Sonuçlar

```
       week     invoices         auto   wrong_auto        asked         left       missed  naive_moves  naive_wrong
          1           50            6            0           13           31            0           29           21
          2           50            8            0           14           28            0           28           17
          3           50           10            0            6           34            0           32           27
          4           50            9            0            6           35            0           25           15
          5           50            8            0            5           37            0           21           16
          6           50           11            0            6           33            0           23           15
          7           50           17            0            2           31            0           24           17
          8           50           12            0            1           37            0           28           20
      total          400           81            0           53          266            0          210          148

Engine: 81 automatic moves, 0 wrong; 0 misrouted invoices left without a question; 53 questions.
Naive router: 210 moves, 148 of them to the wrong branch.
30 seeds x 8 weeks: 0 silent errors; questions per week 13.3 in weeks 1-2 -> 3.4 in weeks 7-8.
```

Çıktı İngilizce; sütunların anlamı:

- **auto**: sorulmadan taşınan fatura. **asked**: ekibe sorulan. **left**: olduğu yerde bırakılan.
- **wrong_auto**: sorulmadan yanlış şubeye taşınan fatura. **missed**: yanlış kutuda olduğu halde sorulmadan bırakılan fatura. İkisi de fark edilmeden kalacak hatalar; biri sıfırdan büyükse `evaluate` hata veriyor.
- **naive**: faturada geçen ilk şubeye taşıyan basit yöntem. Akla yatkın görünüyor ama yukarıdaki tuzakların hepsine düşüyor.

Ekibin cevapları güvene ve kurala dönüştükçe sorular azalıyor. Hiçbir zaman sıfıra inmiyor, çünkü bize ait olmayan lisans numarasını taşıyan fatura her zaman soruluyor. Bu bilinçli bir tercih.

## Sınırlar

- Tuzakları ben yazdım. Bu yüzden sonuçlar mekanizmaların çalıştığını gösteriyor, motorun gerçek faturalardaki başarısını değil. Gerçek rakamlar [canlı kayıtlarında](../docs/PRODUCTION_LOG.tr.md).
- Simüle edilen ekip hiç hata yapmıyor. Gerçek bir ekip yapar; tek bir düzeltmenin güveni sıfırlamasının bir sebebi de bu.
- Canlıdaki sistemde bir sürüm bir git commit'i; gerçek veritabanlarının kopyaları üzerinde ayrı bir klasörde (git worktree) çalıştırılıyor. Burada sürüm yalnızca bir `Settings` değeri. Canlıya alma adımının mantığı aynı.
- Aktarma adımı burada yok. Dışarıdaki sisteme dokunan tek kısım o ve bu depo nasıl çalıştığını anlatmıyor.

## Testler gerçekten bir şey yakalıyor mu?

Bunu görmek için kodun bir kopyasında her korumayı tek tek bilerek bozdum ve testleri çalıştırdım:

- "taşı" ve "yerinde kalsın" için tek güven sayacı
- gönderen bazında ipucu kontrolünün kaldırılması
- başka şubeyi gösteren zayıf ipucunun yok sayılması
- bize ait olmayan lisans korumasının kaldırılması
- merkez adresinin ipucu sayılması
- değişen kararları görmeyen bir canlıya alma adımı
- aktarma kodundaki değişikliği görmeyen bir canlıya alma adımı
- taşımanın, taşımadan önce alınmış bir listeyle kontrol edilmesi
- sayfadaki özel karakterlerin etkisizleştirilmemesi (HTML escape)

Dokuzunda da testler hatayı yakaladı.
