# -*- coding: utf-8 -*-
"""
Astronomy Picture of the Day - NASA Science service (no API key needed).

On September 2026 APOD moved from apod.nasa.gov to science.nasa.gov/apod and
the old api.nasa.gov/planetary/apod was closed.
All the functions are blocking: call them through deferToThread.
"""
import json
import ssl
from datetime import date, timedelta
from html import unescape
from os import makedirs
from os.path import exists, getsize, join
from random import randint
from re import I, S, search, sub
from threading import Thread
from urllib.request import Request, urlopen

BASE_URL = "https://science.nasa.gov/wp-json/wp/v2/apod-basic"
CACHE_DIR = "/tmp/apod_cache/"
UA = "Mozilla/5.0 (X11; Linux) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
PAGE = 25           # the service never gives more entries per page
MAX_RECENT = 365
MAX_RANDOM = 100
FIRST_DAY = date(1995, 6, 20)
FIELDS = "date,title,media_type,explanation,hdurl"


def fetch(url, timeout=20):
    """Bytes of a page, also on boxes with old certificates"""
    req = Request(url, headers={
        "User-Agent": UA,
        "Accept": "application/json,image/jpeg,image/png,*/*;q=0.5"})
    try:
        return urlopen(req, timeout=timeout).read()
    except Exception as e:
        if "CERTIFICATE" not in str(e).upper():
            raise
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return urlopen(req, timeout=timeout, context=ctx).read()


def clean(text):
    """Plain text of an explanation"""
    text = sub(r"<br\s*/?>", "\n", text or "")
    text = unescape(sub(r"<[^>]+>", "", text))
    text = sub(r"^\s*Explanation:\s*", "", text)
    # links to games and previews at the end: useless on a TV
    text = sub(r"\n+\s*(?:Tomorrow's picture|Jigsaw|APOD Submissions).*$",
               "", text, flags=S)
    return sub(r"[ \t]+", " ", text).strip()


def scaled(url, width=1920, height=1080):
    """The same picture in the size of the screen: originals can be huge"""
    if "/content/dam/science/" not in url or url.lower().endswith(".gif"):
        return url
    return "%s?w=%d&h=%d&fit=clip" % (
        url.replace("/content/dam/science/", "/dynamicimage/assets/science/"),
        width, height)


def _media(page):
    """Picture and video written in the page of a day"""
    img = search(r'<img[^>]+src="([^"]+)"', page, I)
    video = search(r'<(?:iframe|video|source)[^>]+src="([^"]+)"', page, I)
    video = unescape(video.group(1)) if video else ""
    if video.startswith("//"):
        video = "https:" + video
    return unescape(img.group(1)) if img else "", video


def normalize(item):
    hdurl = item.get("hdurl") or ""
    media = item.get("media_type") or "image"
    video = ""
    complete = "basic_html" in item
    if complete:
        img, video = _media(item["basic_html"] or "")
        if img and media != "video":
            hdurl = img.replace(
                "/dynamicimage/assets/science/", "/content/dam/science/")
    return {
        "date": item.get("date") or "",
        "title": unescape(item.get("title") or ""),
        "explanation": clean(item.get("explanation")),
        "media_type": media,
        "hdurl": hdurl,
        "url": scaled(hdurl) if hdurl else "",
        "video": video,
        # videos and old entries need the page of that day
        "complete": complete or (
            media == "image" and "/apod/" in hdurl)}


def _entries(url):
    data = json.loads(fetch(url).decode("utf-8", "replace"))
    if isinstance(data, dict):
        data = [data]
    return [normalize(x)
            for x in data if isinstance(x, dict) and x.get("date")]


def entry(day):
    """All the data of one day, day = YYYY-MM-DD"""
    found = _entries("%s/%s" % (BASE_URL, day.replace("-", "")[2:]))
    if not found:
        raise ValueError("no picture for " + day)
    return found[0]


def latest():
    return _entries("%s?per_page=1" % BASE_URL)[0]


def _run(function, values):
    """Four requests together; a failure does not lose the other ones"""
    values = list(values)
    results = [[] for x in values]
    todo = list(enumerate(values))

    def work():
        while todo:
            try:
                index, value = todo.pop(0)
            except IndexError:
                return
            try:
                results[index] = function(value)
            except Exception as e:
                print("[apod] %s: %s" % (value, e))

    threads = [Thread(target=work) for x in range(min(4, len(values)))]
    for thread in threads:
        thread.daemon = True
        thread.start()
    for thread in threads:
        thread.join()
    return results


def recent(count):
    count = min(count, MAX_RECENT)
    url = "%s?per_page=%d&_fields=%s&page=" % (BASE_URL, PAGE, FIELDS)
    # the first page alone: without network the error comes at once
    items = _entries(url + "1")
    pages = range(2, (count + PAGE - 1) // PAGE + 1)
    for page in _run(lambda n: _entries(url + str(n)), pages):
        items += page
    return _unique(items)[:count]


def random(count):
    today = date.today()
    span = (today - FIRST_DAY).days
    count = min(count, MAX_RANDOM, span)
    days = set()
    while len(days) < count:
        days.add((FIRST_DAY + timedelta(randint(0, span))).isoformat())
    items = _run(lambda day: [entry(day)], sorted(days))
    return _unique([x for one in items for x in one])


def _unique(items):
    seen = set()
    return [x for x in items
            if not (x["date"] in seen or seen.add(x["date"]))]


def picture(item):
    """Download the picture of an entry, return the file"""
    if not exists(CACHE_DIR):
        makedirs(CACHE_DIR)
    base = join(CACHE_DIR, "pic_" + item["date"])
    for ext in (".jpg", ".png", ".gif"):
        if exists(base + ext) and getsize(base + ext) > 0:
            return base + ext
    data = None
    for url in (item["url"], item["hdurl"]):
        if not url:
            continue
        try:
            data = fetch(url, 30)
        except Exception as e:
            print("[apod] picture %s: %s" % (url, e))
            continue
        # Enigma2 goes by the file name: take it from the real content
        if data[:3] == b"\xff\xd8\xff":
            path = base + ".jpg"
        elif data[:4] == b"\x89PNG":
            path = base + ".png"
        elif data[:4] == b"GIF8":
            path = base + ".gif"
        else:
            data = None
            continue
        with open(path, "wb") as f:
            f.write(data)
        return path
    raise ValueError("picture not available")
