# Sync.py — Snapchat Veri Arşivi Senkronizasyon Aracı

Bu araç, **eskiden** (`olddata`) ve **yeni** (`newdata`) indirdiğin Snapchat
veri dosyalarını **tek bir arşivde** (`synceddata`) birleştirir ve daima
güncel tutar.

## Temel Kural

> **Hiçbir veri silinmez; arşiv hep genişler (union).**
> İlk kurulumda eski + yeni indirmeler tek arşive birleşir; sonraki
> güncellemelerde yalnızca yeni indirme (`newdata`) mevcut `synceddata`
> arşivine eklenir.

## Klasörler (ZIP Desteği)

| Kaynak (klasör)  | Kaynak (ZIP)        | Anlamı                                           |
|--------------------|---------------------|--------------------------------------------------|
| `olddata/`         | `olddata.zip`       | Eski (ilk) Snapchat veri indirmesi               |
| `newdata/`         | `newdata.zip`       | Yeni (son) Snapchat veri indirmesi (güncellenir)  |
| `firstdata/`       | `firstdata.zip`     | İlk kurulum / formatlama — tek kaynak (varsa)     |
| `synceddata/`      | `synceddata.zip`    | Birleştirilmiş, güncel arşiv (araç bunu üretir)   |

- **Karışık kombinasyonlar geçerlidir**: her rol (olddata/newdata/synceddata)
  için klasör ya da ZIP bağımsızca denenir. Örn. `newdata.zip` + `olddata`
  (klasör), `olddata.zip` + `newdata` (klasör) veya `newdata.zip` +
  `synceddata` (klasör) gibi durumların hepsi sorunsuz çalışır.
- Bir rolde **hem klasör hem ZIP** varsa yalnızca o rol için sorulur
  (ör. `newdata: hangisi okunsun? [1] klasör [2] newdata.zip`).
- Yalnızca ZIP ya da yalnızca klasör varsa **sorulmaz**, otomatik kullanılır.
- `firstdata/` (veya `.zip`) varsa **tek kaynak** olarak alınır; diğer kaynaklar görmezden gelinir (ilk kurulum formatı).
- `synceddata` (klasör ya da genişletilecek `.zip`) varsa olddata artık rol
  oynamadığı için **olddata sorulmaz** (yalnızca medya envanteri olur).
- Sonuç **her zaman** `synceddata/` klasörü olarak yazılır; araç sonucu asla
  ZIP olarak kaydetmez.
- `synceddata.zip` yalnızca varsa (klasör yoksa) zip'ten klasöre genişletilir;
  mevcut `synceddata/` klasörü asla değiştirilmez.
- Yedekler değişikliklerden önce `synceddata/backups/` altına alınır.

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

### Kullanıcı Adı Karşılaştırması

Her iki kaynağın `account.json` → `Basic Information` → `Username` alanları
otomatik olarak karşılaştırılır:

- **Aynı kullanıcı adı** (veya yalnızca birinde ad var) → sorunsuz devam eder.
- **Farklı kullanıcı adları** → araç size iki seçeneği listeler (`[1]` ve `[2]`)
  ve hangisinin "baskın" olacağını `input()` ile sorar. Seçim yapılırana
  kadar hatalı girdilerde tekrar sorulur.

Seçilen kullanıcının `account.json` bilgileri arşivde baskın olur; aynı
kullanıcı adı `IsSender` alanı için referans olarak kullanılır.

### Araç ne yapar?

Araç her çalıştırmada şunları yapar:

- `json/` dosyalarını birleştirir (sohbet/snap mesajları zaman damgasına göre
  tekilleştirilir, arkadaş listeleri kullanıcı adına göre birleşir, vb.).
- Orijinal HTML alt sayfalarında olup JSON'da eksik kalan mesajları
  içe aktarır (tarih/hücrelerden tekrar okur, tekrar oluşmaz).
- HTML sayfalarını orijinal Snapchat görüntüleyici formatına uygun şekilde
  **yeniden üretir**: `chat_history.html`, `snap_history.html` (ana listeler),
  `saved_media.html` (sol menüden erişilen Saklanan Medya galerisi),
  `chat_history/subpage_*.html`, `snap_history/subpage_*.html`,
  `friends.html`, `story_history.html`, `account_history.html`,
  `terms_history.html`, `snapchat_ai.html`, `memories_history.html`,
  `account.html`, `user_profile.html`, `ranking.html`, `location_history.html`,
  `subscriptions.html`, `cameos_metadata.html`, `bitmoji.html`,
  `snap_map_places_history.html`, `in_app_reports.html`, `talk_history.html`,
  `faq.html`, `in_app_surveys.html`, `feature_emails.html`, `search_history.html`.
- Statik sayfa `index.html` her çalışmada en yeni kaynaktan arşiv köküne
  **üzerine yazılarak** kopyalanır.
- Medya dosyalarını (`chat_media/`, `memories/`) kopyalar.
  **Mevcut dosyalar asla üzerine yazılmaz.**
- Her çalıştırma kaydı `synceddata/backups/_history.json` içine eklenir
  ve `synceddata/backups/index.html` üretilir.

## Modern Görüntüleyici

Yeniden üretilen sayfalar, arşiv gezintisini kolaylaştıran modern bir arayüzle
sunulur:

- **Modern karşılama sayfası** (`synceddata/index.html`): İlk ekran artık
  ham Snapchat çıktısı değil; koyu temalı, hayalet logolu, hesap/medya/anı
  sayılarını gösteren (chip'ler) ve tüm bölümleri kartlar hâlinde (#22 bölüm)
  listeleyen, **her koşuda yeniden üretilen** modern bir sayfa. Footer'dan
  `backups/index.html` (senkronizasyon geçmişi) açılabilir.
- **Anılar galerisi** (`memories_history.html`): İndirme tablosu yerine,
  `memories/` klasöründeki yerel dosyalara dayalı **grid galeri**. Kayıtlar
  **en yeni → en eski** sırayla listelenir (DESC). Karta tıklayınca büyük
  görünüm açılır; modal içinde sol/sağ oklar ve klavye (← → ESC) ile
  bir anıdan diğerine gezilebilir. Modal altında **küçük resim şeridi**
  (thumbnail strip) görünür; şerit activated resmi sararak konum belirtir.
  Tarih, konum ve tür bilgisi kart altında görünür.
- **Modal resim şeridi** (tüm medya modallarında): Alt şeridin iki yanında
  **sola/sağa kaydırma ok düğmeleri** bulunur (scroll olmadan da gezilebilir);
  şeridin **kaydırma çubuğu** koyu modal temasıyla uyumlu renklendirilmiştir.
  **Videoların şerit önizlemesi**: video yerine oynat ikonu göstermek yerine,
  videoların ilk karesi canvas ile kırpılarak (async, önbellekli) gerçek bir
  thumbnail gösterilir; kare üretilemezse oynat simgesi kalır.
- **Anı eşleme**: Önce `mid=` içeren URL'ler ilgili dosyayla eşlenir.
  Dışa aktarımda indirme URL'si **boş** olan anılar ise eşlenmemiş dosyalarla
  tarih bazında eşlenir; böylece URL'siz yeni dışa aktarımlar da galeriye girer.
- **Medya önce kopyalanır**: Sync akışında `chat_media/` ve `memories/`
  kopyalama adımı HTML üretiminden **önce** çalışır; böylece yeni indirilen
  anı/medya dosyaları üretilen galeri ve thumbnail'lerde her zaman görünür.
- **Sohbet/snap medyası** (`chat_history/subpage_*.html`): `Media IDs`'i
  `chat_media/` dosyalarıyla eşleşen mesajların thumbnail'i doğrudan kart
  içinde gösterilir; tıklayınca o konuşmadaki diğer medyalar arasında
  gezilebilen modal açılır. Videoların kart önizlemesi `#t=0.1` ile ilk
  kareden başlatılır.
- **Konuşma başına "Medya" düğmesi**: İçinde medya olan her sohbet/snap alt
  sayfasının sağ altında sarı bir **"Medya (N)"** düğmesi (FAB) görünür;
  tıklanınca o konuşmanın medyalarının tamamı aynı modal + resim şeridiyle
  hemen açılır.
- **Saklanan Medya galerisi** (`saved_media.html`): `chat_media/` dosyalarının
  tamamı (yeni → eski) **"Saklanan Medya"** sayfasında grid olarak listelenir;
  bu sayfaya **sol menüdeki "Saklanan Medya"** bağlantısıyla her sayfadan
  erişilir. **Sayfalı (sayfalanmış) yükleme**: aynı sayfada kalınır, ilk 75
  medya anında gösterilir; alttaki **"N daha fazla göster"** düğmesi sonraki
  75'lik grupları ekler (tek dosya, çok sayfa yok) — böylece yüzlerce kart
  tarayıcıya aynı anda yüklenmez ve sayfa akıcı açılır. Sahip bilgisi veride
  mevcutsa kart etiketi yön + kişi + konuşma + tarih gösterir (örn.
  `Ben → yildiz_ayy2020 · 2026-07-20 ...` veya `nesrinimaskim → Bana ·
  2026-09-07 ...`) ve alt satırda kaynak (`Sohbet`/`Snap`) yazar; bilinmiyorsa
  en azından tarih gösterilir. Her kartın tıklanmasıyla modal + alt resim
  şeridi açılır; şerit performans için yalnızca aktif medyanın çevresindeki
  bir penceredeki küçük resimleri oluşturur ve sonradan sayfalanarak eklenen
  kartlar için tek sefer bağlanan delegasyonla çalışır. Galeri ana sayfalardan
  **taşındı**; böylece `chat_history.html` ve `snap_history.html` artık
  galerisiz, hızlı açılır.
- **Çoklu kullanıcı adı**: Birden çok farklı kullanıcı adı birleştirildiyse
  `account.html`'nin sonuna **"Toplanan (Senkronize Edilen) Kullanıcı Adları"**
  bölümü eklenir (kaynak → kullanıcı adı tablosu + uyarı notu).
- **Türkçe başlıklar**: Veriden gelen bilinen İngilizce bölüm/kayıt adları
  otomatik olarak Türkçeye çevrilir (örn. `Login History` → `Oturum Açma
  Geçmişi`, `Statistics` → `İstatistikler`); veri dili ne olursa olsun çıktı
  Türkçe kalır.
- **My AI** (`snapchat_ai.html`): Tablo yerine **kart görünümü**; her kayıtta
  renkli `SNAP`/`CHAT` rozeti. SNAP kayıtlarında dosya adı + kamera simgesi
  gösterilir (medya dosyaları Snapchat arşivine dahil edilmediği için
  thumbnail yoktur).
- **Ortak modern stil**: Yuvarlatılmış köşeler, gölgeler, hover/aktif
  efektleri, sol panele renkli vurgu ve veri tablolarına şeritli satır
  görünümü tüm yeniden üretilen sayfalara otomatik uygulanır.

- **Türkçe başlıklar + chrome çevirisi**: Veriden gelen İngilizce bölüm/kayıt
  adları otomatik Türkçeye çevrilir; sol menü, h1 başlıkları, tablo başlıkları
  ve giriş paragrafları Türkçe kalır.
- **Tek hesap zorla / çoklu hesap yasağı**: Farklı kullanıcı adları tespit
  edilirse işlem durur (hata döner, `__pycache__/last_error.log` yazılır); tek
  hesap senkronizasyonu zorunludur.
- **Saklanan Medya (`saved_media.html`)**: `chat_media/` dosyaları grid halde,
  sayfalı (1/2/3…) pagination, modal + resim şeridi.
- **Anılar (`memories_history.html`)**: Disk'teki tüm `memories/` görselleri
  listelenir; yeni/dış hesaplardan gelenler de dahil (JSON yoksa fallback).
- **Badge kaldırıldı**: Görsel rozet sistemi kullanılamaz; tek hesap zorla.

## Kullanım

1. `olddata/`/`newdata/` **klasörlerini** ya da `olddata.zip`/`newdata.zip`
   **dosyalarını** bu betiğin yanına koy (her birinin içinde `json/`, `html/`
   ve varsa `chat_media/`, `memories/`, `index.html` bulunmalıdır — Snapchat
   indirmesinin kendisi gibi). Hem klasör hem ZIP varsa program sorar.
2. Çalıştır:

   ```
   python sync.py
   ```

3. Ekrandaki özeti kontrol et (konuşma sayıları, alt sayfa sayıları, medya
   sayıları, seçilen kullanıcı). Çıktı `synceddata/` içinde hazırdır;
   `synceddata/index.html` dosyasını tarayıcıda açarak arşivi gezebilirsin.
4. Yedek geçmişini ve hangi kullanıcı bilgilerinin kullanıldığını görmek için
   `synceddata/backups/index.html` dosyasını açabilirsin.

## Notlar

- Yeni bir Snapchat indirmesi geldiğinde `newdata/` içeriğini yeni indirmeyle
  değiştirip `sync.py`'yi tekrar çalıştırman yeterli.
- İlk senkronizasyon yapıldıktan sonra `olddata/` JSON verileri için bir daha
  kullanılmaz; arşiv ayağa kalktıktan sonra `olddata/` klasörü silinebilir.

---

## Instagram Aracı (`insta/sync.py`)

Instagram veri arşivi senkronizasyon aracı (`insta/` dizini):

- `cd insta && python sync.py`
- Girdi: `insta/newdata/*.zip` (Instagram HTML dışa aktarım formatı)
- Çıktı: `insta/synceddata/` (sohbet sayfaları, arama, veri sayfaları, medya sayfası)
- Çoklu hesap destekler; `index.html` profil seçici ile `chats.html`, `followers.html`, `media.html` vb. filtrelenir.
- `synceddata/raw/` ZIP'lerde medya hariç (`.jpg`/`.mp4`/`.gif` vb. hariç) orijinal arşiv saklanır.
- `media.html`: tüm medya dosyaları listelenir; her medya için "Mesaja Git" (`msg=` parametresi) ve "İndir" linki vardır.
- Araç hiçbir dosyayı silmez: `backups/` altında eski durum her zaman durur.
- Konsolda Türkçe karakterler farklı görünebilir; bu yalnızca görüntüleme
  meselesidir, üretilen dosyalar UTF-8 olarak doğru yazılır.