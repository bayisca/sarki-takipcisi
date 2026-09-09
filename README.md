# Spotify Yeni Şarkı Takipçisi

Bu proje, Spotify hesabınızda takip ettiğiniz sanatçıların yeni single, albüm ve konuk olduğu işbirliklerini (feat / `appears_on`) otomatik olarak kontrol eder ve yeni yayınları anında Telegram üzerinden bildirir.

---

## 🎯 Özellikler

- **Takip Edilen Sanatçıları Dinleme:** Kullanıcının takip ettiği tüm sanatçıları Spotify Web API üzerinden otomatik tarar.
- **Tekliler, Albümler ve İşbirlikleri:** Sadece ana single ve albümleri değil, sanatçının konuk olduğu parçaları (`appears_on`) da yakalar.
- **Akıllı Mesaj Biçimlendirme:** Şarkının türüne göre (Albüm, Tekli veya İşbirliği 🤝) özel Telegram bildirimleri gönderir.
- **Spam Önleme (Son 21 Gün Filtresi):** İlk kez taranan veya eski albümleri tekrar yüklenen sanatçılarda gereksiz eski bildirimleri engellemek için son 21 gün filtresi uygular.
- **Spotify Rate Limit Koruması:**
  - İstekler ve sanatçılar arasına eklenen insani bekleme süreleri (1.0 sn) ile ani hız aşımlarını (burst 429) engeller.
  - Spotify kota/limit durumunda `Retry-After` süresine göre güvenli bekleme veya durdurma yapar.
- **Kademeli Durum Kaydı (Progressive State Saving):** Her sanatçı tarandıktan hemen sonra `state.json` kaydedilir. İşlem beklenmedik şekilde dursa dahi o ana kadar taranan sanatçılar kaybolmaz.
- **GitHub Actions Entegrasyonu:** Günde bir kez otomatik çalışır, `if: always()` kuralı ile her durumda durum dosyasını GitHub'a geri commitler.

---

## 📁 Proje Yapısı

```text
.
├── .github/
│   └── workflows/
│       └── check.yml          # Günlük GitHub Actions otomasyonu
├── check_releases.py         # Şarkı takip, API istekleri ve bildirim mantığı
├── get_refresh_token.py      # İlk kurulumda Spotify Refresh Token alma aracı
├── state.json                # Sanatçıların son bilinen yayın ID'leri
└── README.md                 # Proje dokümantasyonu
```

---

## 🔄 Çalışma Mantığı

```mermaid
flowchart TD
    A[GitHub Actions (Cron 00:00 UTC)] --> B[check_releases.py]
    B --> C[Spotify Access Token Yenile]
    C --> D[Takip Edilen Sanatçıları Listele]
    D --> E[Sanatçı İçin Albüm & Feat'leri Tara]
    E --> F{Yeni Parça Var mı?}
    F -- Evet (Son 21 gün) --> G[Telegram Bildirimi Gönder]
    F -- Hayır --> H[State Güncelle & Kaydet]
    G --> H
    H --> I[Sonraki Sanatçıya Geç]
    I --> J[GitHub'a state.json Commit & Push]
```

---

## ⚙️ Kurulum ve Yapılandırma

### 1. Bağımlılıklar

Python 3.9+ gereklidir. Gerekli kütüphaneyi yükleyin:

```bash
pip install requests
```

### 2. Spotify Geliştirici Uygulaması Oluşturma

1. [Spotify Developer Dashboard](https://developer.spotify.com/dashboard) adresine gidin.
2. **"Create App"** butonuna tıklayarak yeni bir uygulama açın.
3. **Redirect URI** olarak `http://127.0.0.1:8888/callback` adresini ekleyin ve kaydedin.
4. **Client ID** ve **Client Secret** değerlerinizi alın.

### 3. Refresh Token Alma

`get_refresh_token.py` scriptini çalıştırarak tarayıcınız üzerinden hesabınızı yetkilendirin:

```bash
python get_refresh_token.py
```

İşlem tamamlandığında terminalde `refresh_token` değeriniz görünecektir.

### 4. Telegram Botu Oluşturma

1. Telegram'da [@BotFather](https://t.me/botfather) ile konuşarak yeni bir bot oluşturun ve `TELEGRAM_TOKEN` değerini alın.
2. Bildirimi alacağınız sohbetin veya kanalın `TELEGRAM_CHAT_ID` bilgisini öğrenin (örn. [@userinfobot](https://t.me/userinfobot) üzerinden).

### 5. GitHub Secrets Tanımlama

Projeyi GitHub'a yükledikten sonra, reponuzun **Settings > Secrets and variables > Actions** sekmesine şu ortam değişkenlerini ekleyin:

- `SPOTIFY_CLIENT_ID`
- `SPOTIFY_CLIENT_SECRET`
- `SPOTIFY_REFRESH_TOKEN`
- `TELEGRAM_TOKEN`
- `TELEGRAM_CHAT_ID`

---

## 🛡️ Hız Sınırı (Rate Limit) Yönetimi

Spotify Web API, özellikle geliştirme aşamasındaki ("Development Mode") uygulamalar için sıkı kotalar uygular:

- **İstekler Arası Bekleme:** Her albüm grubu ve sanatçı kontrolü arasında `time.sleep(1.0)` uygulanarak saniyede en fazla 1 istek gönderilir.
- **Kademeli Kayıt:** Olası bir kota aşımında (HTTP 429) script durdurulsa bile, taranmış olan tüm sanatçıların durumu `state.json` dosyasına işlenmiş olur.
- **Workflow Güvenliği:** GitHub Actions içindeki `State dosyasini commitle` adımı `if: always()` ile çalışır; böylece işlem hata alsa dahi ilerleme repoya kaydedilir.
- **Çalışma Sıklığı:** Workflow varsayılan olarak **günde 1 kez** (`0 0 * * *`) çalışacak şekilde ayarlanmıştır. Bu sayede Spotify'ın günlük kota sınırına asla takılmaz.

---

## 📄 Durum Dosyası Yapısı (`state.json`)

`state.json`, her sanatçı için son taranan 50 yayın ID'sini liste halinde saklar:

```json
{
  "4inwzuD2iBZK8Ck3ft7Wlk": [
    "05jwTfDpVJmxvaXeBr7SLf",
    "2X8nK1p12..."
  ]
}
```

Bu sayede sanatçı birden fazla yeni şarkı/albüm çıkarsa dahi hiçbiri atlanmadan sırayla tespit edilir ve iletilir.
