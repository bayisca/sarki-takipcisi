import requests
import json
import os
import time
from datetime import datetime

SPOTIFY_CLIENT_ID = (os.environ.get("SPOTIFY_CLIENT_ID") or "").strip()
SPOTIFY_CLIENT_SECRET = (os.environ.get("SPOTIFY_CLIENT_SECRET") or "").strip()
SPOTIFY_REFRESH_TOKEN = (os.environ.get("SPOTIFY_REFRESH_TOKEN") or "").strip()
TELEGRAM_TOKEN = (os.environ.get("TELEGRAM_TOKEN") or "").strip()
TELEGRAM_CHAT_ID = (os.environ.get("TELEGRAM_CHAT_ID") or "").strip()

missing = [
    name for name, value in {
        "SPOTIFY_CLIENT_ID": SPOTIFY_CLIENT_ID,
        "SPOTIFY_CLIENT_SECRET": SPOTIFY_CLIENT_SECRET,
        "SPOTIFY_REFRESH_TOKEN": SPOTIFY_REFRESH_TOKEN,
        "TELEGRAM_TOKEN": TELEGRAM_TOKEN,
        "TELEGRAM_CHAT_ID": TELEGRAM_CHAT_ID,
    }.items() if not value
]

if missing:
    raise SystemExit(f"Eksik ortam değişkenleri: {', '.join(missing)}")

STATE_FILE = "state.json"
REQUEST_TIMEOUT = 15


def get_access_token():
    resp = requests.post(
        "https://accounts.spotify.com/api/token",
        data={
            "grant_type": "refresh_token",
            "refresh_token": SPOTIFY_REFRESH_TOKEN,
            "client_id": SPOTIFY_CLIENT_ID,
            "client_secret": SPOTIFY_CLIENT_SECRET,
        },
        timeout=REQUEST_TIMEOUT,
    )
    if not resp.ok:
        print(f"Token alma hatası ({resp.status_code}): {resp.text}", flush=True)
    resp.raise_for_status()
    return resp.json()["access_token"]



def get_followed_artists(token):
    artists = []
    url = "https://api.spotify.com/v1/me/following?type=artist&limit=50"
    headers = {"Authorization": f"Bearer {token}"}
    seen_urls = set()

    while url and url not in seen_urls:
        seen_urls.add(url)
        try:
            resp = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT)
            if resp.status_code == 429:
                retry_after = min(int(resp.headers.get("Retry-After", 5)), 30)
                print(f"Spotify rate limit (429), {retry_after} saniye bekleniyor...", flush=True)
                time.sleep(retry_after)
                resp = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT)

            resp.raise_for_status()
            data = resp.json()
            artists_data = data.get("artists", {})
            artists.extend(artists_data.get("items", []))
            url = artists_data.get("next")
        except Exception as e:
            print(f"Takip edilen sanatçılar alınırken hata: {e}", flush=True)
            break

    return artists


def get_recent_releases(token, artist_id):
    """Sanatçının albüm/single ve yer aldığı işbirliklerini (appears_on) getirir.
    Spotify API /artists/{id}/albums uç noktasında maksimum limit 10'dur.
    Feat'lerin (appears_on) single'lar yüzünden liste dışı kalmaması için
    iki grup ayrı çekilip birleştirilir.
    """
    url = f"https://api.spotify.com/v1/artists/{artist_id}/albums"
    headers = {"Authorization": f"Bearer {token}"}
    all_items = []
    seen_ids = set()

    # single/album ve appears_on ayrı ayrı çekilir (max limit=10)
    groups = ["single,album", "appears_on"]

    for grp in groups:
        params = {
            "include_groups": grp,
            "limit": 10,
        }
        try:
            resp = requests.get(url, headers=headers, params=params, timeout=REQUEST_TIMEOUT)
            if resp.status_code == 429:
                retry_raw = resp.headers.get("Retry-After", "5")
                print(f"\n⚠️ Spotify Rate Limit (429)! Spotify'ın istediği bekleme süresi: {retry_raw} saniye.", flush=True)
                try:
                    wait_sec = int(retry_raw)
                except (TypeError, ValueError):
                    wait_sec = 5

                if wait_sec > 60:
                    print(f"Spotify uzun bir soğuma süresi ({wait_sec} sn / ~{wait_sec // 60} dk) verdi.", flush=True)
                    print("Spotify kısıtlama süresini sıfırlamamak/uzatmamak için işlem güvenli şekilde durduruldu.", flush=True)
                    raise SystemExit(1)

                print(f"{wait_sec} saniye bekleniyor ve tekrar deneniyor...", flush=True)
                time.sleep(wait_sec)
                resp = requests.get(url, headers=headers, params=params, timeout=REQUEST_TIMEOUT)
                if resp.status_code == 429:
                    print("Spotify rate limit devam ediyor. Cezayı uzatmamak için durduruldu.", flush=True)
                    raise SystemExit(1)

            if not resp.ok:
                print(f"API Yanıt Hatası ({resp.status_code}) [{grp}]: {resp.text}", flush=True)

            resp.raise_for_status()
            items = resp.json().get("items", [])
            for item in items:
                if item["id"] not in seen_ids:
                    seen_ids.add(item["id"])
                    all_items.append(item)
        except SystemExit:
            raise
        except Exception as e:
            print(f"Hata (Sanatçı ID: {artist_id}, Grup: {grp}): {e}", flush=True)

        # İki grup arasında Spotify burst limitini tetiklememek için bekleme
        time.sleep(1.0)

    # Tarihe göre en yeniden en eskiye sırala
    all_items.sort(key=lambda x: x.get("release_date", ""), reverse=True)
    return all_items




def load_state():
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def send_telegram(message):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "disable_web_page_preview": False,
    }
    try:
        resp = requests.post(url, json=payload, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        return True
    except Exception as e:
        print(f"Telegram mesajı gönderilemedi: {e}", flush=True)
        return False


def parse_release_date(release_date_str):
    """Spotify'ın yıl/ay/gün hassasiyetindeki yayın tarihini date nesnesine çevirir."""
    if not release_date_str:
        return None
    try:
        parts = release_date_str.split("-")
        year = int(parts[0])
        month = int(parts[1]) if len(parts) > 1 else 1
        day = int(parts[2]) if len(parts) > 2 else 1
        return datetime(year, month, day).date()
    except Exception:
        return None


def is_future_release(release_date_str):
    release_date = parse_release_date(release_date_str)
    return release_date is not None and release_date > datetime.now().date()


def is_recent_release(release_date_str, max_days=21):
    """Yayın tarihinin bugün ile son max_days gün arasında olup olmadığını kontrol eder."""
    release_date = parse_release_date(release_date_str)
    if release_date is None:
        return False

    diff_days = (datetime.now().date() - release_date).days
    return 0 <= diff_days <= max_days


def format_release_message(artist_name, release):
    release_name = release.get("name", "Bilinmeyen Parça")
    release_type = release.get("album_type", "single")
    album_group = release.get("album_group", "")
    spotify_url = release.get("external_urls", {}).get("spotify", "")
    all_artists = [a.get("name") for a in release.get("artists", []) if a.get("name")]
    artists_str = ", ".join(all_artists) if all_artists else artist_name

    # İşbirliği / Konuk / Ana sanatçı tespiti
    if album_group == "appears_on" or (len(all_artists) > 1 and all_artists[0].lower() != artist_name.lower()):
        header = f"🤝 {artist_name} yeni bir işbirliğinde yer aldı!"
    elif release_type == "album":
        header = f"💿 {artist_name} yeni bir albüm çıkardı!"
    else:
        header = f"🎵 {artist_name} yeni bir şarkı çıkardı!"

    msg = f"{header}\n\n🏷️ {artists_str} - {release_name}\n🔗 {spotify_url}"
    return msg


def main():
    token = get_access_token()
    state = load_state()
    artists = get_followed_artists(token)

    total_artists = len(artists)
    print(f"Toplam {total_artists} takip edilen sanatçı taranıyor...", flush=True)

    try:
        for i, artist in enumerate(artists, 1):
            artist_id = artist["id"]
            artist_name = artist["name"]

            print(f"[{i}/{total_artists}] Kontrol ediliyor: {artist_name}", flush=True)
            releases = get_recent_releases(token, artist_id)
            time.sleep(1.0)  # Spotify rate limit koruması için bekleme

            if not releases:
                continue

            current_release_ids = [r["id"] for r in releases]
            last_known = state.get(artist_id)
            future_release_ids = {
                r["id"] for r in releases if is_future_release(r.get("release_date"))
            }

            # Eski format tek string veya yeni format list uyumluluğu
            if isinstance(last_known, str):
                known_ids = {last_known}
            elif isinstance(last_known, list):
                known_ids = set(last_known)
            else:
                known_ids = None

            if known_ids is None:
                # İlk defa karşılaşılan sanatçı için spam olmaması amacıyla mevcutları kaydet
                # Gelecek tarihli yayınlar state'e alınmaz; yayımlandığında bildirilebilir.
                state[artist_id] = [r_id for r_id in current_release_ids if r_id not in future_release_ids][:50]
            else:
                # Önceki sürümler yanlışlıkla gelecekteki bir yayını kaydetmiş olabilir.
                # Onu state'ten çıkararak yayın günü yeniden değerlendirilmesini sağla.
                known_ids -= future_release_ids
                new_releases = [
                    r for r in releases
                    if r["id"] not in known_ids and is_recent_release(r.get("release_date"), max_days=21)
                ]

                # Yeni yayınları kronolojik sırayla (eskiden yeniye) bildir
                failed_release_ids = set()
                for release in reversed(new_releases):
                    msg = format_release_message(artist_name, release)
                    print(f" -> Yeni bildirim gönderiliyor: {artist_name} - {release.get('name')}", flush=True)
                    if not send_telegram(msg):
                        failed_release_ids.add(release["id"])
                    time.sleep(0.5)  # Telegram rate limit önlemi

                # Başarısız gönderimler state'e işlenmez; sonraki çalışmada yeniden denenir.
                # Gelecek tarihli yayınlar da yayımlanana kadar state dışında tutulur.
                combined_ids = []
                remembered_current_ids = [
                    r_id for r_id in current_release_ids
                    if r_id not in future_release_ids and r_id not in failed_release_ids
                ]
                for r_id in remembered_current_ids + list(known_ids):
                    if r_id not in combined_ids:
                        combined_ids.append(r_id)
                state[artist_id] = combined_ids[:50]

            # Her sanatçıdan sonra state'i kaydet (yarıda kesilse bile ilerleme kaybolmaz)
            save_state(state)

        print("Tarama başarıyla tamamlandı.", flush=True)
    finally:
        save_state(state)
        print("Durum (state.json) kaydedildi.", flush=True)


if __name__ == "__main__":
    main()