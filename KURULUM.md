# Her Gün Bir Ayet — Bulut Sürümü

Bilgisayarınız kapalı olsa da çalışır. Her şey GitHub'ın ücretsiz sunucularında döner, onayı Telegram'dan verirsiniz.

## Nasıl çalışır?

| Ne zaman | Ne olur |
|---|---|
| **Pazar 21:00** | Gelecek 7 günün 14 paylaşımı hazırlanır ve **Telegram'a** gelir. Her birinin altında **✔ Onayla · ↻ Değiştir · ✕ Atla** düğmeleri vardır. |
| **Her gün ~08:30 ve ~20:00** | Onaylı paylaşım Instagram'a ve Facebook sayfasına gider. Sonuç Telegram'a bildirilir. |
| **Her gün 23:00** | Telegram'dan gönderdiğiniz ayetler işlenir. |
| **Cuma sabahı** | "Kur'an'dan Bir Dua" paylaşılır. |
| **Kandil ve bayramlar** | O güne uygun ayet seçilir (`ozel_gunler.json`). |

**Önemli:** Düğmelere bastığınızda cevap hemen gelmez. Pazar gecesi 15 dakikada bir, diğer günlerde her paylaşımdan hemen önce ve saat 23:00'te işlenir.

## Sizin ayetleriniz
Telegram botuna şöyle yazın:
```
Bakara 153: Ey iman edenler! Sabır ve namaz ile Allah'tan yardım isteyin...
```
- Yazdığınız metin **olduğu gibi** görselleştirilir. Kısa ayetlerin Arapçası doğrulanmış Mushaf dosyasından eklenir.
- Yalnızca yer yazarsanız (`Ra'd 28`) Diyanet Vakfı meali kullanılır.
- Bu ayetler haftalık plana **öncelikli** girer ve **200 gün** içinde tekrar paylaşılmaz.
- Komutlar: `/durum` (bu haftanın planı), `/listem` (eklediğiniz ayetler), `/sil 3` (3 numaralı ayeti siler)

## Kurallar
- Listedeki ayetler 90 gün, dualar 300 gün, sizin ayetleriniz 200 gün içinde tekrar paylaşılmaz.
- Anlamı birbirine bağlı ayetler birlikte paylaşılır (örn. `103:1-3`). Uzunsa kaydırmalı gönderi olur.
- Arapça metin ve meal **bir kez indirilip doğrulanır** (114 sure, 6236 ayet, parmak izi kontrolü). Dosya bozulursa paylaşım durur.
- Meal: **Diyanet Vakfı** (`ayarlar.json` → `"meal"`).

## Dosyalar
| Dosya | Ne işe yarar |
|---|---|
| `ayetler.txt` | Ayet listesi; dilediğiniz gibi ekleyip çıkarabilirsiniz |
| `dualar.txt` | Cuma duaları |
| `ozel_gunler.json` | Kandil/bayram tarihleri (Diyanet takvimi; her yıl eklenmeli) |
| `ayarlar.json` | Saatler, hesap adı, etiketler, meal |
| `durum.json` | Sistemin hafızası; **elle değiştirmeyin** |

## Elle çalıştırma
GitHub'da depoda **Actions → Her Gün Bir Ayet → Run workflow** yolunu izleyin, komutu seçip çalıştırın:
`hazirla` · `paylas sabah` · `paylas aksam` · `telegram` · `test`

## Acil durumda
- Tüm paylaşımları durdurmak için: **Actions → Her Gün Bir Ayet → ⋯ → Disable workflow**
- Erişimi tamamen kesmek için: Facebook'ta **Ayarlar → İşletme Entegrasyonları** bölümünden "HerGunBirAyet Otomasyon" uygulamasını kaldırın.
