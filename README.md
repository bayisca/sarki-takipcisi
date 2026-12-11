# Spotify Yeni Şarkı Takipçisi

Spotify'da takip ettiğiniz sanatçıların yeni single'larını, albümlerini ve yer aldıkları işbirliklerini kontrol eder; yeni yayınları Telegram üzerinden bildirir. GitHub Actions ile her gün otomatik çalışacak şekilde tasarlanmıştır.

## Özellikler

- Takip edilen sanatçıları Spotify Web API üzerinden alır.
- Single, albüm ve `appears_on` kapsamındaki işbirliklerini kontrol eder.
- İlk taramada geçmiş yayınlar için bildirim göndermez; sonraki taramalarda yalnızca son 21 gündeki yeni yayınları bildirir.
- Spotify 429 yanıtlarında `Retry-After` süresine uyar ve istekler arasına bekleme koyar.
- Her sanatçıdan sonra ilerlemeyi `state.json` dosyasına kaydeder.
- GitHub Actions çalışması tamamlansa da hata alsa da güncellenen durum dosyasını commit etmeyi dener.

## Gereksinimler

- Python 3.9 veya üzeri
- Bir Spotify Developer uygulaması
- Telegram bot token'ı ve bildirim gönderilecek sohbet/kanal kimliği

Yerelde çalıştırmak için:

```bash
python -m pip install requests
python check_releases.py
```

## Kurulum

### 1. Spotify uygulamasını oluşturun

1. [Spotify Developer Dashboard](https://developer.spotify.com/dashboard) üzerinden bir uygulama oluşturun.
2. Redirect URI olarak `http://127.0.0.1:8888/callback` ekleyin.
3. Client ID ve Client Secret değerlerini alın.

### 2. Ortam değişkenlerini ayarlayın

Yerelde `.env.example` dosyasını `.env` olarak kopyalayıp değerleri doldurun. `.env` Git tarafından izlenmez.

```powershell
Copy-Item .env.example .env
```

Gerekli değişkenler:

| Değişken | Açıklama |
| --- | --- |
| `SPOTIFY_CLIENT_ID` | Spotify uygulamasının Client ID'si |
| `SPOTIFY_CLIENT_SECRET` | Spotify uygulamasının Client Secret'ı |
| `SPOTIFY_REFRESH_TOKEN` | Spotify yetkilendirmesinden alınan refresh token |
| `TELEGRAM_TOKEN` | BotFather'ın verdiği Telegram bot token'ı |
| `TELEGRAM_CHAT_ID` | Bildirimin gönderileceği sohbet veya kanal kimliği |

İsteğe bağlı olarak `SPOTIFY_REDIRECT_URI` ile varsayılan callback adresini değiştirebilirsiniz.

### 3. Refresh token alın

`.env` dosyasında `SPOTIFY_CLIENT_ID` ve `SPOTIFY_CLIENT_SECRET` tanımlıyken aşağıdaki komutu çalıştırın:

```bash
python get_refresh_token.py
```

Tarayıcıda Spotify iznini verin. Terminaldeki `refresh_token` değerini `.env` dosyanıza veya GitHub secret'ınıza `SPOTIFY_REFRESH_TOKEN` olarak ekleyin.

### 4. Telegram botunu hazırlayın

1. Telegram'da [@BotFather](https://t.me/BotFather) ile bot oluşturun ve token'ı alın.
2. Bildirim gönderilecek sohbetin/kanalın `TELEGRAM_CHAT_ID` değerini bulun.
3. Botun hedef sohbet veya kanala mesaj atma izni olduğundan emin olun.

## GitHub Actions ile çalıştırma

Repo ayarlarında **Settings → Secrets and variables → Actions** bölümünden şu repository secrets değerlerini ekleyin:

```text
SPOTIFY_CLIENT_ID
SPOTIFY_CLIENT_SECRET
SPOTIFY_REFRESH_TOKEN
TELEGRAM_TOKEN
TELEGRAM_CHAT_ID
```

Workflow varsayılan olarak her gün `00:00 UTC`'de çalışır; **Actions** sekmesinden elle de başlatılabilir. Durum dosyasını repoya yazabilmesi için workflow'a `contents: write` izni tanımlıdır.

## Proje yapısı

```text
.
├── .github/workflows/check.yml  # Zamanlanmış GitHub Actions görevi
├── check_releases.py            # Takip ve Telegram bildirim mantığı
├── get_refresh_token.py         # Yerelde refresh token alma aracı
├── .env.example                 # Anahtarsız ortam değişkeni şablonu
└── state.json                   # İzlenen yayın kimlikleri
```

## Gizlilik ve güvenlik

- Gerçek token, şifre veya client secret değerlerini hiçbir zaman commit etmeyin.
- `.env` ve `.env.*` dosyaları ignore edilir; yalnızca anahtarsız `.env.example` sürüm kontrolündedir.
- `state.json` gizli anahtar içermez; ancak takip edilen sanatçılarla ilişkili Spotify kimliklerini içerir. Bu bilgiyi paylaşmak istemiyorsanız repoyu public yapmadan önce dosyayı geçmişten de kaldırın.

## Lisans

Bu proje için henüz bir lisans tanımlanmamıştır. Public kullanıma açmadan önce uygun bir `LICENSE` dosyası ekleyin.
