# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""How long the browser may keep what the web console serves.

/api/ answers: never kept. Everything else (the pages, their modules, vendor/ with three.js and
the icon font, models/ with the R2 model): kept, but asked again every time; the server answers
304 when the file has not changed (its ETag), so the ~1 MB of three.js and the model is not
downloaded again on every page change, and an update (a new three.js, a new model) reaches every
browser at once. vendor/ is not kept for a week without asking: its files load each other (the
loaders, the font files) by paths that carry no version, so a ?v= could not reach them all."""

import gzip
import threading

GZIP_TYPES = (".js", ".mjs", ".css", ".html", ".json", ".svg")     # text: three.js drops to ~170 KB
API = "no-store"
REVALIDATE = "no-cache"


def cache_control(path):
    return API if path.split("?")[0].startswith("/api/") else REVALIDATE


def etag(st, encoding=""):
    """A tag that changes with the file's size or modification time (to the nanosecond): a deploy
    that leaves an older modification time still changes it (Last-Modified alone would not).
    The gzip answer has its own tag, so a 304 never mixes the two encodings."""
    suffix = f"-{encoding[:2]}" if encoding else ""
    return f'"{st.st_size:x}-{st.st_mtime_ns:x}{suffix}"'


def wants_gzip(path, accept_encoding):
    """True for a text file when the browser accepts gzip (listed without q=0)."""
    if not path.split("?")[0].lower().endswith(GZIP_TYPES):
        return False
    for item in accept_encoding.split(","):
        name, _, params = item.partition(";")
        if name.strip().lower() == "gzip":
            q = params.replace(" ", "").lower()
            if q.startswith("q="):
                try:
                    return float(q[2:]) > 0
                except ValueError:
                    return False
            return True
    return False


class GzipCache:
    """The compressed bytes of each text file, made on the first request and kept in memory while
    the file's size and modification time stay the same (no precompression step in the build)."""

    def __init__(self):
        self._items = {}
        self._lock = threading.Lock()

    def get(self, fs_path, st):
        key = (fs_path, st.st_size, st.st_mtime_ns)
        with self._lock:
            hit = self._items.get(fs_path)
            if hit and hit[0] == key:
                return hit[1]
        with open(fs_path, "rb") as f:
            data = gzip.compress(f.read(), mtime=0)
        with self._lock:
            self._items[fs_path] = (key, data)      # one entry per file: an older version is dropped
        return data
