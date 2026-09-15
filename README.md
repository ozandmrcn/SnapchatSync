# Sync.py — Snapchat Veri Arşivi Senkronizasyon Aracı

Bu araç, **eskiden** (`olddata`) ve **yeni** (`newdata`) indirdiğin Snapchat
veri dosyalarını **tek bir arşivde** (`synceddata`) birleştirir ve daima
güncel tutar.

## Temel Kural

> **Hiçbir veri silinmez; arşiv hep genişler (union).**
> İlk kurulumda eski + yeni indirmeler tek arşive birleşir; sonraki
> güncellemelerde yalnızca yeni indirme (`newdata`) mevcut `synceddata`
> arşivine eklenir.

## Klasörler

| Klasör        | Anlamı                                                        |
|---------------|---------------------------------------------------------------|
| `olddata/`    | Eski (ilk) Snapchat veri indirmesi                            |
| `newdata/`    | Yeni (son) Snapchat veri indirmesi — her indirmede güncellenir |
| `synceddata/` | Birleştirilmiş, güncel arşiv (araç bunu üretir)               |
| `synceddata/backups/` | Değişiklik öncesi otomatik `json/` + `html/` yedekleri  |

## Nasıl Çalışır

Araç, `synceddata/` içinde `json/` klasörünün olup olmadığına bakar ve
buna göre iki ayrı durumdan birini uygular:

1. **Aksiyon 1 — ilk çalıştırma (`synceddata/` yok):**
   `olddata + newdata` verileri BİRLİKTE birleştirilir
   (`json/` için: `newdata` + `olddata`) ve arşiv `synceddata/` olarak
   ilk kez oluşturulur. Hiçbir veri kaybolmaz.

2. **Aksiyon 2 — sonraki çalıştırmalar (`synceddata/` zaten var):**
   Araç artık `olddata/` klasörünün JSON verilerine HİÇ bakmaz (çünkü eski
   veriler bir önceki senkronizasyonda zaten `synceddata/` içine işlendi).
   Yalnızca `newdata/` klasöründeki YENİ veriler `synceddata/` üzerine
   eklenir (`json/` için: `synceddata` + `newdata`). Hiçbir şey silinmez;
   `olddata/` yalnızca `chat_media/` ve `memories/` gibi medya dosyaları
   taranırken envanter olarak sayılır (hepsi zaten `synceddata/` içinde
   olduğundan hiçbiri yeniden kopyalanmaz). Değişikliklerden ÖNCE `json/`
   ve `html/` klasörleri `backups/<zaman damgası>/` altına yedeklenir.

> **Özet:** `synceddata/` yoksa `olddata + newdata` birleşir; varsa
> `newdata` yalnız başına `synceddata` üzerine eklenir.

Araç her çalıştırmada şunları yapar:

- `json/` dosyalarını birleştirir (sohbet/snap mesajları zaman damgasına göre
  tekilleştirilir, arkadaş listeleri kullanıcı adına göre birleşir, vb.).
- Orijinal HTML alt sayfalarında olup JSON'da eksik kalan mesajları
  içe aktarır (tarih/hücrelerden tekrar okur, tekrar oluşmaz).
- HTML sayfalarını orijinal Snapchat görüntüleyici formatına uygun şekilde
  **yeniden üretir**: `chat_history.html`, `snap_history.html` (ana listeler),
  `chat_history/subpage_*.html`, `snap_history/subpage_*.html`,
  `friends.html`, `story_history.html`, `account_history.html`,
  `terms_history.html`, `snapchat_ai.html`, `memories_history.html`.
- Statik sayfaları (`index.html`, `account.html`, `bitmoji.html`, vb.)
  olduğu gibi kopyalar.
- Medya dosyalarını (`chat_media/`, `memories/`) kopyalar.
  **Mevcut dosyalar asla üzerine yazılmaz.**

## Kullanım

1. `olddata/` ve `newdata/` klasörlerinin bu betiğin yanında olduğundan emin ol.
   Her iki klasörün içinde `json/`, `html/` ve varsa `chat_media/`, `memories/`,
   `index.html` bulunmalıdır (Snapchat indirmesinin kendisi gibi).
2. Çalıştır:

   ```
   python sync.py
   ```

3. Ekrandaki özeti kontrol et (konuşma sayıları, alt sayfa sayıları, medya
   sayıları). Çıktı `synceddata/` içinde hazırdır; `synceddata/index.html`
   dosyasını tarayıcıda açarak arşivi gezebilirsin.

## Notlar

- Yeni bir Snapchat indirmesi geldiğinde `newdata/` içeriğini yeni indirmeyle
  değiştirip `sync.py`'yi tekrar çalıştırman yeterli.
- İlk senkronizasyon yapıldıktan sonra `olddata/` JSON verileri için bir daha
  kullanılmaz; arşiv ayağa kalktıktan sonra `olddata/` klasörü silinebilir.
- Araç hiçbir dosyayı silmez: `backups/` altında eski durum her zaman durur.
- Konsolda Türkçe karakterler farklı görünebilir; bu yalnızca görüntüleme
  meselesidir, üretilen dosyalar UTF-8 olarak doğru yazılır.