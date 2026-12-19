#!/usr/bin/env python3
"""A small stand-in for an Xtream panel, for trying the app without a real provider.

Serves a fixed account (demo / secret), a handful of live channels, films and series
with seasons and episodes. Every stream redirects to Apple's public test video, so
everything plays.

    python3 Scripts/mock_xtream.py [--host 127.0.0.1] [--port 8765] [--demo]
                                   [--public-url https://panel.example]
                                   [--vod-mode normal|cut|notice|encoding|keyed|broken]
                                   [--films 23000] [--series 3000]

`--films` and `--series` pad the handpicked titles with generated ones up to that many
in all, to see how the app copes with a library the size of a real one.

`--demo` replaces every real title, person and provider with generic English ones ("Sample
Channel 1", "Sample Film 2", …), categories and genres included, for a public demo; and
`--public-url` prefixes the poster links with that base address instead of the incoming
Host header. On Render (free web service): build command `pip install -r requirements.txt`,
start command
`python mock_xtream.py --host 0.0.0.0 --port $PORT --demo --public-url https://<service>.onrender.com`.

Then add `http://demo:secret@127.0.0.1:8765` as an Xtream source in the app.
"""
import argparse
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

VIDEO = "https://devstreaming-cdn.apple.com/videos/streaming/examples/img_bipbop_adv_example_ts/master.m3u8"
USERNAME, PASSWORD = "demo", "secret"
STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "MockXtream")

LIVE_CATEGORIES = [
    {"category_id": "1", "category_name": "Ulusal", "parent_id": 0},
    {"category_id": "2", "category_name": "Spor", "parent_id": 0},
]
LIVE = [
    (101, "TRT 1 HD", "1", "p01"), (102, "ATV", "1", "p02"), (103, "Show TV", "1", "p03"),
    (104, "TRT Spor", "2", "p04"), (105, "beIN Sports 1", "2", "p05"),
]

VOD_CATEGORIES = [
    {"category_id": "10", "category_name": "Aksiyon", "parent_id": 0},
    {"category_id": "11", "category_name": "Bilim Kurgu", "parent_id": 0},
    {"category_id": "12", "category_name": "Belgesel", "parent_id": 0},
]
# id, name, category, poster, year, rating, minutes, extension, plot, cast, director
MOVIES = [
    (501, "Başlangıç", "10", "p01", 2010, 8.8, 148, "mkv",
     "Rüyaların içinde çalışan bir hırsız, ters bir görev için ekibini toplar: bir fikri yerleştirmek.",
     "Leonardo DiCaprio, Marion Cotillard", "Christopher Nolan"),
    (502, "Interstellar", "11", "p02", 2014, 8.6, 169, "mp4",
     "Dünyası ölümüne yaklaşan insanlık için bir grup kaşif, uzak bir galakside yeni bir ev arar.",
     "Matthew McConaughey, Anne Hathaway", "Christopher Nolan"),
    (503, "Dune", "11", "p03", 2021, 8.0, 166, "mp4",
     "Atreides Hanedanı'nın oğlu Paul, gezegeni Arrakis'in kaderini elinde tutar.",
     "Timothée Chalamet, Zendaya", "Denis Villeneuve"),
    (504, "Kara Şövalye", "10", "p04", 2008, 9.0, 152, "mp4",
     "Gotham'ın kahramanı Batman, kaosun kendisiyle tanışır: Joker.",
     "Christian Bale, Heath Ledger", "Christopher Nolan"),
    (505, "Mad Max: Fury Yolu", "10", "p05", 2015, 8.1, 120, "mkv",
     "Çölde bir kaçış, bir kadının önderliğinde.",
     "Tom Hardy, Charlize Theron", "George Miller"),
    (506, "Oppenheimer", "11", "p06", 2023, 8.3, 180, "mp4",
     "Atom bombasının babasının hikâyesi.",
     "Cillian Murphy, Emily Blunt", "Christopher Nolan"),
    (507, "Gezegenin Sesleri", "12", "p07", 2016, 8.4, 95, "mp4",
     "Dünyanın dört bir yanından sesler ve manzaralar.",
     "", ""),
    (508, "Derin Mavi", "12", "p08", 2020, 7.9, 88, "mp4",
     "Okyanusların derinliklerinde bir yolculuk.",
     "", ""),
    (509, "Kanıt", "10", "p09", 2017, 7.6, 102, "mkv",
     "Eski bir dedektif, son bir dava için geri döner.",
     "Harrison Ford", "Denis Villeneuve"),
    (510, "Gün Batımı", "12", "p10", 2019, 8.0, 91, "mp4",
     "Bir gün batımının dünyaya hikâyesi.", "", ""),
]
# A film the panel only points at, rather than serves itself.
DIRECT_MOVIES = [
    (520, "Doğrudan Akış Filmi", "11", "p03", 2022, 7.5, 100),
]

SERIES_CATEGORIES = [
    {"category_id": "20", "category_name": "Yerli Dizi", "parent_id": 0},
    {"category_id": "21", "category_name": "Yabancı Dizi", "parent_id": 0},
]
# id, name, category, poster, year, rating, genre, plot, cast, [(season, [episode titles])]
SERIES = [
    (30, "Behzat Ç.", "20", "p01", 2010, 9.1, "Polisiye",
     "Ankara'da işlenen cinayetleri çözmekle görevli bir polis ekibinin hikâyesi.",
     "Erdal Beşikçioğlu", [
         (1, ["Şehrin Gölgesinde", "Kayıp Bir Gün", "Karanlık Sırlar", "Son Perde"]),
         (2, ["Yeni Bir Başlangıç", "Sessiz Tanık", "Geçmişin İzleri", "Kefaret"]),
     ]),
    (31, "Ezel", "20", "p02", 2009, 8.9, "Dram",
     "İhanete uğrayan bir adam, intikam için geri döner: yeni bir yüzle, yeni bir adla.",
     "Kenan İmirzalıoğlu, Cansu Dere", [
         (1, ["Kayıp", "Yeni Yüz", "Seçim"]),
     ]),
    (32, "Breaking Bad", "21", "p04", 2008, 9.5, "Dram",
     "Teşhis konan bir kimya öğretmeni, ailesini sağlamak için bambaşka bir yola girer.",
     "Bryan Cranston, Aaron Paul", [
         (1, ["Pilot", "Cat's in the Bag", "...And the Bag's in the River"]),
         (2, ["Seven Thirty-Seven", "Grilled", "Bit by a Dead Bee"]),
         (3, ["No Más", "Caballo Sin Nombre", "I.F.T."]),
     ]),
    (33, "Chernobyl", "21", "p05", 2019, 9.3, "Tarih",
     "1986'daki felaketin ve onu örtenlerin hikâyesi.",
     "Jared Harris, Stellan Skarsgård", [
         (1, ["1:23:45", "Please Remain Calm", "Open Wide, O Earth"]),
     ]),
    (34, "Dark", "21", "p06", 2017, 8.7, "Bilim Kurgu",
     "Kayıp bir çocuk, küçük bir kasabanın nesiller boyu süren sırlarını ortaya çıkarır.",
     "Louis Hofmann", [
         (1, ["Gizemler", "Yalanlar", "Geçmiş ve Şimdi"]),
         (2, ["Başlangıçlar", "Kayıp Zamanlar"]),
     ]),
]


def generated_films(count, demo=False):
    """Films numbered on from the handpicked ones, so their ids stay the same between runs."""
    films = []
    for id_ in range(max(movie[0] for movie in MOVIES) + 1, max(movie[0] for movie in MOVIES) + 1 + count):
        template = MOVIES[id_ % len(MOVIES)]
        films.append((id_, ("Sample Film %05d" if demo else "Film %05d") % id_, template[2],
                      "p%02d" % (id_ % 10 + 1), 1970 + id_ % 55,
                      5.0 + id_ % 40 / 10, 80 + id_ % 90, "mp4", template[8], template[9], template[10]))
    return films


def generated_series(count, demo=False):
    series = []
    for id_ in range(max(s[0] for s in SERIES) + 1, max(s[0] for s in SERIES) + 1 + count):
        template = SERIES[id_ % len(SERIES)]
        episodes = (["Sample Episode 1", "Sample Episode 2", "Sample Episode 3"] if demo
                    else ["Birinci Bölüm", "İkinci Bölüm", "Üçüncü Bölüm"])
        series.append((id_, ("Sample Series %05d" if demo else "Dizi %05d") % id_, template[2],
                       "p%02d" % (id_ % 10 + 1), 1970 + id_ % 55,
                       5.0 + id_ % 40 / 10, template[6], template[7], template[8], [(1, episodes)]))
    return series


# English for the category and genre names, which the demo keeps and so has to translate.
ENGLISH = {
    "Ulusal": "National", "Spor": "Sports", "Aksiyon": "Action", "Bilim Kurgu": "Sci-Fi",
    "Belgesel": "Documentary", "Yerli Dizi": "Local Series", "Yabancı Dizi": "Foreign Series",
    "Polisiye": "Crime", "Dram": "Drama", "Tarih": "History",
}


def demo_categories():
    """The categories with their names in English, ids as they are."""
    return [
        [dict(category, category_name=ENGLISH.get(category["category_name"], category["category_name"]))
         for category in categories]
        for categories in (LIVE_CATEGORIES, VOD_CATEGORIES, SERIES_CATEGORIES)
    ]


def demo_library(live, movies, series, direct_movies):
    """Generic English content for a public demo: no real titles, people or providers.

    Ids, categories, posters, years and ratings stay, so the library keeps its shape
    (seasons, episode counts, category spread); only what a viewer could read changes.
    """
    live = [(id_, "Sample Channel %d" % index, category, poster)
            for index, (id_, _name, category, poster) in enumerate(live, start=1)]
    demo_movies = []
    for index, movie in enumerate(movies, start=1):
        id_, _name, category, poster, year, rating, minutes, ext = movie[:8]
        demo_movies.append((id_, "Sample Film %d" % index, category, poster, year, rating, minutes, ext,
                            "A sample description of the content.", "", ""))
    demo_series = []
    for index, entry in enumerate(series, start=1):
        id_, _name, category, poster, year, rating, genre = entry[:7]
        seasons = [(season, ["Sample Episode %d" % number for number in range(1, len(titles) + 1)])
                   for season, titles in entry[9]]
        demo_series.append((id_, "Sample Series %d" % index, category, poster, year, rating,
                            ENGLISH.get(genre, genre),
                            "A sample description of the content.", "", seasons))
    demo_direct = [(id_, "Sample Film %d" % index, category, poster, year, rating, minutes)
                   for index, (id_, _name, category, poster, year, rating, minutes)
                   in enumerate(direct_movies, start=len(movies) + 1)]
    return live, demo_movies, demo_series, demo_direct


def clock(minutes):
    return "%02d:00:00" % (minutes // 60) if minutes % 60 == 0 else "%d:%02d:00" % (minutes // 60, minutes % 60)


def episodes_of(series):
    """Episode ids follow on from the series id, so they are stable between runs."""
    episodes = {}
    next_id = series[0] * 1000 + 1
    for season, titles in series[9]:
        list_ = []
        for number, title in enumerate(titles, start=1):
            list_.append({
                "id": next_id, "episode_num": number, "title": title, "container_extension": "mp4",
                "info": {"duration_seconds": 2700 + 60 * number},
            })
            next_id += 1
        episodes[str(season)] = list_
    return episodes


class Handler(BaseHTTPRequestHandler):
    vod_mode = "normal"
    extra_films = []
    extra_series = []
    # Base address for poster links; None falls back to the incoming Host header.
    public_url = None
    # What server_info reports, so the app builds stream addresses against the real panel.
    bind_host = "127.0.0.1"
    bind_port = 8765

    def log_message(self, format, *args):
        sys.stderr.write("%s %s\n" % (self.command, self.path))

    def public_base(self):
        if self.public_url:
            return self.public_url.rstrip("/")
        return "http://" + (self.headers.get("Host") or "127.0.0.1")

    def send(self, status, body, content_type="application/json"):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        url = urlparse(self.path)
        query = parse_qs(url.query)
        path = url.path

        # Health check for the platform (Render asks for a live HTTP response).
        if path == "/":
            return self.send(200, "ok", "text/plain")

        if path.startswith("/posters/"):
            return self.poster(path)

        if path.endswith("player_api.php"):
            if query.get("username") != [USERNAME] or query.get("password") != [PASSWORD]:
                return self.send(200, json.dumps({"user_info": {"status": "Disabled"}}))
            return self.api(query.get("action", [None])[0], query)

        # The same channels as an M3U playlist, which is how apps that do not speak the API see the panel.
        if path.endswith("get.php"):
            base = self.public_base()
            lines = ["#EXTM3U"]
            for id_, name, category, poster in LIVE:
                lines.append('#EXTINF:-1 tvg-id="%d" tvg-logo="%s/posters/%s.jpg" group-title="%s",%s'
                             % (id_, base, poster, category, name))
                lines.append("%s/live/%s/%s/%d.ts" % (base, USERNAME, PASSWORD, id_))
            return self.send(200, "\n".join(lines) + "\n", "audio/x-scpls")

        # Streams: /live|movie|series/<user>/<pass>/<id>.<ext>
        parts = path.strip("/").split("/")
        if len(parts) == 4 and parts[1] == USERNAME and parts[2] == PASSWORD:
            self.send_response(302)
            self.send_header("Location", VIDEO)
            self.end_headers()
            return

        self.send(404, "not found", "text/plain")

    def poster(self, path):
        name = os.path.basename(path)
        file = os.path.join(STATIC, name)
        if not os.path.isfile(file):
            return self.send(404, "no such picture", "text/plain")
        with open(file, "rb") as handle:
            return self.send(200, handle.read(), "image/jpeg")

    def account_info(self):
        return json.dumps({
            "user_info": {
                "username": USERNAME, "password": PASSWORD, "message": "", "auth": 1,
                "status": "Active", "exp_date": "1900000000", "is_trial": "0",
                "active_cons": "1", "created_at": "1600000000", "max_connections": "2",
            },
            "server_info": self.server_info(),
        })

    def server_info(self):
        # A public URL wins: the app must reach the panel through it, not through a local address.
        if self.public_url:
            base = urlparse(self.public_url)
            default_port = 443 if base.scheme == "https" else 80
            return {"url": base.hostname, "port": str(base.port or default_port), "https_port": "443",
                    "server_protocol": base.scheme, "timezone": "Europe/Istanbul"}
        host = "127.0.0.1" if self.bind_host == "0.0.0.0" else self.bind_host
        return {"url": host, "port": str(self.bind_port), "https_port": "443",
                "server_protocol": "http", "timezone": "Europe/Istanbul"}

    def api(self, action, query):
        base = self.public_base()

        if action is None:
            return self.send(200, self.account_info())

        if action == "get_live_categories":
            return self.send(200, json.dumps(LIVE_CATEGORIES))

        if action == "get_live_streams":
            return self.send(200, json.dumps([
                {"num": i, "name": name, "stream_id": id_, "category_id": category,
                 "stream_icon": "%s/posters/%s.jpg" % (base, poster), "epg_channel_id": ""}
                for i, (id_, name, category, poster) in enumerate(LIVE, start=1)
            ]))

        if action == "get_vod_categories":
            if self.vod_mode == "broken":
                return self.send(200, json.dumps({"error": "VOD categories unavailable"}))
            return self.send(200, json.dumps(VOD_CATEGORIES))

        if action == "get_vod_streams":
            wanted = query.get("category_id", [None])[0]
            movies = []
            for id_, name, category, poster, year, rating, minutes, ext, plot, cast, director in MOVIES + self.extra_films:
                if wanted and category != wanted:
                    continue
                movies.append({
                    "num": id_, "name": name, "stream_type": "movie", "stream_id": id_,
                    "stream_icon": "%s/posters/%s.jpg" % (base, poster),
                    "backdrop_path": ["%s/posters/b%s.jpg" % (base, poster[1:])],
                    "container_extension": ext, "category_id": category, "releaseDate": "%d-01-01" % year,
                    "rating": str(rating), "rating_5based": str(round(rating / 2, 1)), "plot": plot,
                    "cast": cast, "director": director, "duration": clock(minutes), "youtube_trailer": "",
                })
            for id_, name, category, poster, year, rating, minutes in DIRECT_MOVIES:
                if wanted and category != wanted:
                    continue
                movies.append({
                    "num": id_, "name": name, "stream_type": "movie", "stream_id": id_,
                    "stream_icon": "%s/posters/%s.jpg" % (base, poster),
                    "container_extension": "", "direct_source": VIDEO, "category_id": category,
                    "releaseDate": "%d-01-01" % year, "rating_5based": str(rating), "duration": clock(minutes),
                })
            return self.send_vods(movies, wanted)

        if action == "get_series_categories":
            return self.send(200, json.dumps(SERIES_CATEGORIES))

        if action == "get_series":
            wanted = query.get("category_id", [None])[0]
            return self.send(200, json.dumps([
                {"num": i, "name": name, "series_id": id_, "cover": "%s/posters/%s.jpg" % (base, poster),
                 "backdrop_path": ["%s/posters/b%s.jpg" % (base, poster[1:])], "category_id": category,
                 "releaseDate": "%d-01-01" % year, "rating_5based": str(rating), "genre": genre,
                 "plot": plot, "cast": cast}
                for i, (id_, name, category, poster, year, rating, genre, plot, cast, _) in enumerate(SERIES + self.extra_series, start=1)
                if not wanted or category == wanted
            ]))

        if action == "get_series_info":
            wanted = int(query.get("series_id", ["0"])[0])
            for series in SERIES + self.extra_series:
                if series[0] == wanted:
                    return self.send(200, json.dumps({
                        "seasons": [{"season_number": season, "name": "Season %d" % season} for season, _ in series[9]],
                        "episodes": episodes_of(series),
                    }))
            return self.send(200, "{}")

        # Real Xtream player_api.php falls back to account info for unknown actions.
        return self.send(200, self.account_info())

    def send_vods(self, movies, wanted):
        mode = self.vod_mode
        if mode == "broken":
            return self.send(200, json.dumps({"error": "Panel VOD library temporarily unavailable"}))
        if wanted or mode == "normal":
            return self.send(200, json.dumps(movies))
        if mode == "cut":
            partial = json.dumps(movies[:3])
            return self.send(200, partial[:-25])
        if mode == "notice":
            notice = "<br />\n<b>Notice</b>: Undefined index: rating in /panel/player_api.php on line 312<br />\n"
            return self.send(200, notice + json.dumps(movies) + notice)
        if mode == "encoding":
            raw = json.dumps(movies, ensure_ascii=False).encode("utf-8")
            # Replace "Başlangıç" with Windows-1254 bytes inside the UTF-8 payload.
            raw = raw.replace("Başlangıç".encode("utf-8"), b"Ba\xfe" + b"lang\xfd\xe7", 1)
            return self.send(200, raw)
        if mode == "keyed":
            keyed = {str(index * 2 + 1): movie for index, movie in enumerate(movies)}
            return self.send(200, json.dumps(keyed))
        return self.send(200, json.dumps(movies))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--host", default="127.0.0.1", help="Bind address; 0.0.0.0 on a host like Render")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT") or 8765))
    parser.add_argument("--demo", action="store_true",
                        help="Replace every real title, person and provider with generic English ones")
    parser.add_argument("--public-url", default=None,
                        help="Public base URL for poster links, e.g. https://rue-demo-panel.onrender.com")
    parser.add_argument(
        "--vod-mode",
        choices=["normal", "cut", "notice", "encoding", "keyed", "broken"],
        default="normal",
        help="Simulate panel response quirks for get_vod_streams",
    )
    parser.add_argument("--films", type=int, default=0, help="How many films to serve in all")
    parser.add_argument("--series", type=int, default=0, help="How many series to serve in all")
    arguments = parser.parse_args()
    if arguments.demo:
        global LIVE, MOVIES, SERIES, DIRECT_MOVIES, LIVE_CATEGORIES, VOD_CATEGORIES, SERIES_CATEGORIES
        LIVE, MOVIES, SERIES, DIRECT_MOVIES = demo_library(LIVE, MOVIES, SERIES, DIRECT_MOVIES)
        LIVE_CATEGORIES, VOD_CATEGORIES, SERIES_CATEGORIES = demo_categories()
    Handler.vod_mode = arguments.vod_mode
    Handler.public_url = arguments.public_url
    Handler.bind_host = arguments.host
    Handler.bind_port = arguments.port
    Handler.extra_films = generated_films(
        max(0, arguments.films - len(MOVIES) - len(DIRECT_MOVIES)), arguments.demo)
    Handler.extra_series = generated_series(max(0, arguments.series - len(SERIES)), arguments.demo)
    server = ThreadingHTTPServer((arguments.host, arguments.port), Handler)
    print("Mock Xtream panel on http://%s:%s as %s / %s (vod-mode=%s%s)"
          % (arguments.host, arguments.port, USERNAME, PASSWORD, arguments.vod_mode,
             ", demo" if arguments.demo else ""))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
