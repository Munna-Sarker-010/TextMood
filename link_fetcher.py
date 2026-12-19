"""Link to CSV helpers for TextMood.

detect_platform() tells which site a link belongs to.
fetch_comments() downloads the comments of a page link for free.
YouTube works now (no API key). Other platforms are added one at a time.
"""

import csv
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlparse

PLATFORMS = {
    "youtube": {"name": "YouTube", "hint": "Free. No API key needed. Needs internet."},
    "daraz": {"name": "Daraz", "hint": "Free. No API key needed. Needs internet."},
    "appstore": {"name": "App Store", "hint": "Free. No API key needed. Needs internet."},
    "googleplay": {"name": "Google Play", "hint": "Free. No API key needed. Needs internet."},
    "steam": {"name": "Steam", "hint": "Free. No API key needed. Needs internet."},
    "goodreads": {"name": "Goodreads", "hint": "Free. No API key needed. Needs internet."},
    "amazon": {"name": "Amazon", "hint": "Not free from a link. Use Import File below."},
    "facebook": {"name": "Facebook", "hint": "Not free from a link. Use Import File or Paste Text below."},
    "instagram": {"name": "Instagram", "hint": "Not free from a link. Use Import File or Paste Text below."},
    "tiktok": {"name": "TikTok", "hint": "Not free from a link. Use Import File or Paste Text below."},
}

# Domains that belong to each platform. A trailing dot means "starts with".
_HOST_RULES = (
    ("youtube", ("youtube.com", "youtu.be", "youtube-nocookie.com")),
    ("daraz", ("daraz.com.bd", "daraz.pk", "daraz.lk", "daraz.com.np", "daraz.com.mm", "daraz.")),
    ("appstore", ("apps.apple.com", "itunes.apple.com")),
    ("googleplay", ("play.google.com",)),
    ("steam", ("store.steampowered.com", "steampowered.com", "steamcommunity.com")),
    ("goodreads", ("goodreads.com",)),
    ("steam", ("store.steampowered.com", "steampowered.com", "steamcommunity.com")),
    ("goodreads", ("goodreads.com",)),
    ("amazon", ("amazon.", "amzn.")),
    ("facebook", ("facebook.com", "fb.watch", "fb.com")),
    ("instagram", ("instagram.com",)),
    ("tiktok", ("tiktok.com",)),
)

class LinkFetchError(Exception):
    """A problem the user can read and fix."""


def detect_platform(url):
    """Return the platform key for a link, or 'unknown'."""
    url = (url or "").strip()
    if not url:
        return "unknown"
    if "://" not in url:
        url = "https://" + url
    try:
        host = (urlparse(url).hostname or "").lower()
    except ValueError:
        return "unknown"
    for prefix in ("www.", "m.", "mobile."):
        if host.startswith(prefix):
            host = host[len(prefix):]
    if not host or "." not in host:
        return "unknown"
    for key, domains in _HOST_RULES:
        for d in domains:
            if d.endswith("."):
                if host.startswith(d):
                    return key
            elif host == d or host.endswith("." + d):
                return key
    return "unknown"


def fetch_comments(url, limit=200, progress=None, cookies_browser=None, cookiefile=None):
    """Download comments for a page link.

    Returns a list of dicts: author, comment, likes, date, platform, link.
    Raises LinkFetchError with a short, readable message on failure.
    """
    platform = detect_platform(url)
    if platform == "youtube":
        return _fetch_youtube(url, limit, progress, cookies_browser=cookies_browser,
                              cookiefile=cookiefile)
    if platform == "daraz":
        return _fetch_daraz(url, limit, progress)
    if platform == "appstore":
        return _fetch_appstore(url, limit, progress)
    if platform == "googleplay":
        return _fetch_googleplay(url, limit, progress)
    if platform == "steam":
        return _fetch_steam(url, limit, progress)
    if platform == "goodreads":
        return _fetch_goodreads(url, limit, progress)
    if platform == "steam":
        return _fetch_steam(url, limit, progress)
    if platform == "goodreads":
        return _fetch_goodreads(url, limit, progress)
    name = PLATFORMS.get(platform, {}).get("name", "this site")
    raise LinkFetchError(f"Downloading comments from {name} is not added yet.")


# ----------------------------------------------------------
# YouTube (free, no API key)
# ----------------------------------------------------------
_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


def _youtube_video_id(url):
    try:
        p = urlparse(url if "://" in url else "https://" + url)
    except ValueError:
        return None
    host = (p.hostname or "").lower()
    for prefix in ("www.", "m.", "music."):
        if host.startswith(prefix):
            host = host[len(prefix):]
    parts = [x for x in p.path.split("/") if x]
    vid = None
    if host == "youtu.be":
        vid = parts[0] if parts else None
    elif host in ("youtube.com", "youtube-nocookie.com"):
        if p.path.startswith("/watch"):
            v = parse_qs(p.query).get("v")
            vid = v[0] if v else None
        elif len(parts) >= 2 and parts[0] in ("shorts", "live", "embed", "v"):
            vid = parts[1]
    if vid and _VIDEO_ID_RE.match(vid):
        return vid
    return None


class _YTLogger:
    """Keeps yt-dlp quiet and turns its progress lines into short status text."""

    def __init__(self, progress):
        self._progress = progress

    def debug(self, msg):
        if self._progress and "Downloading comment" in msg:
            m = re.search(r"\((\d+)/~(\d+)\)", msg)
            if m:
                self._progress(f"Downloading comments… {m.group(1)} of about {m.group(2)}")

    def warning(self, msg):
        pass

    def error(self, msg):
        pass


def _friendly_yt_error(msg):
    low = (msg or "").lower()
    if "comments are disabled" in low or "commentsdisabled" in low:
        return "Comments are turned off for this video."
    if "private video" in low or "this video is private" in low:
        return "This video is private. Only public videos work."
    if "video unavailable" in low or "not available" in low or "has been removed" in low:
        return "This video is not available. Check the link."
    if any(k in low for k in ("timed out", "timeout", "getaddrinfo", "connection", "network",
                              "urlopen error", "ssl", "proxy", "temporary failure")):
        return "No internet connection, or YouTube did not answer. Check your internet and try again."
    if "could not copy" in low and "cookie" in low:
        return ("Could not read cookies from the browser. Close that browser completely, then try again. "
                "Or export cookies to a text file and use the Cookie file button.")
    if "failed to decrypt" in low or "dpapi" in low:
        return ("Could not decrypt the browser cookies. Try a different browser, or export cookies to a "
                "text file and use the Cookie file button.")
    if "sign in" in low or "confirm you're not a bot" in low or "not a bot" in low:
        return ("YouTube asked for a sign-in check. Close the browser you chose, then try again. "
                "Or wait a minute and retry. You can also export cookies to a text file and use the "
                "Cookie file button.")
    return "YouTube did not give the comments. Check the link and try again."


def _fetch_youtube(url, limit, progress, cookies_browser=None, cookiefile=None):
    vid = _youtube_video_id(url)
    if not vid:
        raise LinkFetchError("This YouTube link has no video. Copy the full video link and try again.")
    try:
        from yt_dlp import YoutubeDL
    except ImportError:
        raise LinkFetchError("The YouTube downloader is missing from this build.")

    yt_args = {"comment_sort": ["top"]}
    try:
        lim = int(limit or 0)
    except (TypeError, ValueError):
        lim = 0
    if lim > 0:
        # yt-dlp order: total, top-level, replies, replies per thread
        yt_args["max_comments"] = [str(lim), str(lim), str(lim), str(lim)]

    opts = {
        "skip_download": True,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "no_color": True,
        "getcomments": True,
        "socket_timeout": 20,
        "extractor_args": {"youtube": yt_args},
        "logger": _YTLogger(progress),
    }
    if cookiefile:
        opts["cookiefile"] = cookiefile
    if cookies_browser:
        opts["cookiesfrombrowser"] = (cookies_browser,)
    if progress:
        progress("Connecting to YouTube…")
    try:
        with YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as e:
        raise LinkFetchError(_friendly_yt_error(str(e)))

    raw = (info or {}).get("comments") or []
    out = []
    for c in raw:
        text = (c.get("text") or "").strip()
        if not text:
            continue
        ts = c.get("timestamp")
        date = ""
        if isinstance(ts, (int, float)):
            try:
                date = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
            except (OverflowError, OSError, ValueError):
                date = ""
        likes = c.get("like_count")
        out.append({
            "author": c.get("author") or "",
            "comment": text,
            "likes": likes if likes is not None else "",
            "date": date,
            "rating": "",
            "platform": "youtube",
            "link": url,
        })
    if not out:
        raise LinkFetchError("No comments found on this video.")
    return out


# ----------------------------------------------------------
# Apple App Store (free RSS reviews)
# ----------------------------------------------------------
def _parse_appstore_url(url):
    try:
        p = urlparse(url if "://" in url else "https://" + url)
    except ValueError:
        return None, None
    host = (p.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    if "apple.com" not in host:
        return None, None
    parts = [x for x in p.path.split("/") if x]
    country = "us"
    if parts and len(parts[0]) == 2 and parts[0].isalpha():
        country = parts[0].lower()
    app_id = None
    for part in parts:
        if part.startswith("id") and part[2:].isdigit():
            app_id = part[2:]
            break
    if not app_id:
        m = re.search(r"[?&]id=(\d+)", p.query)
        if m:
            app_id = m.group(1)
    if not app_id:
        return None, None
    return country, app_id


def _fetch_appstore(url, limit, progress):
    country, app_id = _parse_appstore_url(url)
    if not app_id:
        raise LinkFetchError("This App Store link has no app ID. Copy the full app link and try again.")
    try:
        lim = int(limit or 0)
    except (TypeError, ValueError):
        lim = 0
    if lim <= 0:
        lim = 500
    out = []
    seen = set()
    page = 1
    while len(out) < lim and page <= 10:
        if progress:
            progress(f"Downloading App Store reviews\u2026 {len(out)}")
        api = (f"https://itunes.apple.com/{country}/rss/customerreviews/page={page}"
               f"/id={app_id}/sortby=mostrecent/json")
        try:
            with urllib.request.urlopen(api, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            if out:
                break
            raise LinkFetchError("No internet connection, or the App Store did not answer. Check your internet and try again.")
        entries = (data.get("feed") or {}).get("entry") or []
        if not entries:
            break
        new_on_page = 0
        for e in entries:
            text = (e.get("content") or {}).get("label") or (e.get("summary") or {}).get("label") or ""
            text = str(text).strip()
            if not text:
                continue
            rid = (e.get("id") or {}).get("label") or text
            if rid in seen:
                continue
            seen.add(rid)
            author = (e.get("author") or {}).get("name", {}).get("label") or ""
            rating = (e.get("im:rating") or {}).get("label") or ""
            date = ((e.get("updated") or {}).get("label") or "")[:10]
            likes = (e.get("im:voteCount") or {}).get("label") or ""
            out.append({
                "author": author,
                "comment": text,
                "likes": likes,
                "date": date,
                "rating": rating,
                "platform": "appstore",
                "link": url,
            })
            new_on_page += 1
            if len(out) >= lim:
                break
        if new_on_page == 0:
            break
        page += 1
    if not out:
        raise LinkFetchError("No reviews found for this app.")
    return out


# ----------------------------------------------------------
# Google Play (free, via google-play-scraper)
# ----------------------------------------------------------
def _parse_googleplay_url(url):
    try:
        p = urlparse(url if "://" in url else "https://" + url)
    except ValueError:
        return None, "en", "us"
    if "play.google.com" not in (p.hostname or "").lower():
        return None, "en", "us"
    q = parse_qs(p.query)
    pkg = (q.get("id") or [None])[0]
    if not pkg:
        m = re.search(r"/details\?id=([^&]+)", p.path + "?" + p.query)
        if m:
            pkg = m.group(1)
    if not pkg:
        return None, "en", "us"
    lang = (q.get("hl") or ["en"])[0]
    country = (q.get("gl") or ["us"])[0]
    return pkg, lang, country


def _fetch_googleplay(url, limit, progress):
    pkg, lang, country = _parse_googleplay_url(url)
    if not pkg:
        raise LinkFetchError("This Google Play link has no app ID. Copy the full app link and try again.")
    try:
        from google_play_scraper import reviews as gp_reviews, Sort
    except ImportError:
        raise LinkFetchError("The Google Play downloader is missing from this build.")
    try:
        lim = int(limit or 0)
    except (TypeError, ValueError):
        lim = 0
    count = lim if lim > 0 else 200
    if progress:
        progress("Connecting to Google Play\u2026")
    try:
        rs, _token = gp_reviews(pkg, lang=lang, country=country, sort=Sort.NEWEST, count=count)
    except Exception as e:
        raise LinkFetchError(f"Google Play did not give the reviews. Check the link and try again. ({e})")
    out = []
    for r in rs or []:
        text = (r.get("content") or "").strip()
        if not text:
            continue
        at = r.get("at")
        date = ""
        if at is not None:
            try:
                date = at.strftime("%Y-%m-%d")
            except Exception:
                date = str(at)[:10]
        out.append({
            "author": r.get("userName") or "",
            "comment": text,
            "likes": r.get("thumbsUpCount") if r.get("thumbsUpCount") is not None else "",
            "date": date,
            "rating": r.get("score") if r.get("score") is not None else "",
            "platform": "googleplay",
            "link": url,
        })
        if lim > 0 and len(out) >= lim:
            break
    if not out:
        raise LinkFetchError("No reviews found for this app.")
    return out

# ----------------------------------------------------------
# Daraz (free, no API key, public review list)
# ----------------------------------------------------------
_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def _parse_daraz_url(url):
    """Return (host, item_id) for a Daraz product link, or None."""
    try:
        p = urlparse(url if "://" in url else "https://" + url)
    except ValueError:
        return None
    host = (p.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    if not (host.startswith("daraz.") or ".daraz." in host):
        return None
    m = re.search(r"-i(\d+)", p.path) or re.search(r"[?&]itemId=(\d+)", "?" + p.query)
    if not m:
        return None
    return host, m.group(1)


def _get_json(url, referer, timeout=20):
    req = urllib.request.Request(url, headers={
        "User-Agent": _UA,
        "Accept": "application/json, text/plain, */*",
        "Referer": referer,
    })
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    return json.loads(raw.decode("utf-8", errors="replace"))


def _fetch_daraz(url, limit, progress):
    info = _parse_daraz_url(url)
    if not info:
        raise LinkFetchError("This Daraz link has no product ID. Open the product page and copy its full link.")
    host, item_id = info
    api_host = host if host.startswith("my.") else "my." + host
    referer = f"https://{host}/"
    page_size = 50
    try:
        lim = int(limit or 0)
    except (TypeError, ValueError):
        lim = 0

    out = []
    seen = set()
    page = 1
    total_pages = 1
    total_items = 0
    while page <= total_pages:
        if progress:
            if total_items:
                progress(f"Downloading Daraz reviews… {len(out)} of {total_items}")
            else:
                progress("Connecting to Daraz…")
        api = (f"https://{api_host}/pdp/review/getReviewList?itemId={item_id}"
               f"&pageSize={page_size}&filter=0&sort=0&pageNo={page}")
        try:
            data = _get_json(api, referer)
        except urllib.error.HTTPError as e:
            raise LinkFetchError(f"Daraz did not give the reviews (error {e.code}). Check the link and try again.")
        except (urllib.error.URLError, TimeoutError, OSError):
            raise LinkFetchError("No internet connection, or Daraz did not answer. Check your internet and try again.")
        except ValueError:
            raise LinkFetchError("Daraz did not give the reviews. Check the link and try again.")
        if not isinstance(data, dict) or not data.get("success"):
            raise LinkFetchError("Daraz did not give the reviews. Check the link and try again.")

        model = data.get("model") or {}
        paging = model.get("paging") or {}
        try:
            total_pages = max(1, int(paging.get("totalPages") or 1))
            total_items = int(paging.get("totalItems") or 0)
        except (TypeError, ValueError):
            total_pages, total_items = 1, 0
        items = model.get("items") or []
        if not items:
            break

        for it in items:
            text = (it.get("reviewContent") or "").strip()
            if not text:
                continue
            rid = it.get("reviewRateId")
            if rid is not None:
                if rid in seen:
                    continue
                seen.add(rid)
            likes = it.get("likeCount")
            if likes is None:
                likes = it.get("upVotes")
            out.append({
                "author": (it.get("buyerName") or "").strip() or "Anonymous",
                "comment": text,
                "likes": likes if likes is not None else "",
                "date": (it.get("boughtDate") or it.get("reviewTime") or "").strip(),
                "rating": it.get("rating") if it.get("rating") is not None else "",
                "platform": "daraz",
                "link": url,
            })
            if lim > 0 and len(out) >= lim:
                break
        if lim > 0 and len(out) >= lim:
            break
        page += 1

    if not out:
        raise LinkFetchError("No written reviews found on this product.")
    return out


# ----------------------------------------------------------
# Steam (free, no API key, public user reviews)
# ----------------------------------------------------------
def _parse_steam_url(url):
    try:
        p = urlparse(url if "://" in url else "https://" + url)
    except ValueError:
        return None
    host = (p.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    if not (host == "store.steampowered.com" or host.endswith(".steampowered.com")
            or host == "steamcommunity.com" or host.endswith(".steamcommunity.com")):
        return None
    m = re.search(r"/app/(\d+)", p.path)
    if not m:
        m = re.search(r"[?&]appid[s]?=(\d+)", "?" + p.query)
    return m.group(1) if m else None


def _fetch_steam(url, limit, progress):
    appid = _parse_steam_url(url)
    if not appid:
        raise LinkFetchError("This Steam link has no app ID. Copy the full store page link and try again.")
    try:
        lim = int(limit or 0)
    except (TypeError, ValueError):
        lim = 0
    if lim <= 0:
        lim = 200
    out = []
    seen = set()
    cursor = "*"
    while len(out) < lim:
        if progress:
            progress(f"Downloading Steam reviews\u2026 {len(out)}")
        payload = json.dumps({
            "appid": int(appid),
            "filter": 1,
            "language": "all",
            "purchase_type": 1,
            "num_per_page": min(100, lim - len(out)),
            "cursor": cursor,
        })
        api = ("https://api.steampowered.com/IUserReviewsService/GetAppReviews/v1/?input_json="
               + urllib.parse.quote(payload))
        req = urllib.request.Request(api, headers={"User-Agent": _UA})
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as e:
            if e.code == 429:
                raise LinkFetchError("Steam is busy right now. Wait a minute and try again.")
            raise LinkFetchError(f"Steam did not give the reviews (error {e.code}). Check the link and try again.")
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            raise LinkFetchError("No internet connection, or Steam did not answer. Check your internet and try again.")
        body = (data or {}).get("response") or {}
        reviews = body.get("reviews") or []
        if not reviews:
            break
        new_count = 0
        for r in reviews:
            text = (r.get("review") or "").strip()
            if not text:
                continue
            rid = r.get("recommendationid")
            if rid is not None:
                if rid in seen:
                    continue
                seen.add(rid)
            author = ((r.get("author") or {}).get("steamid") or "")
            ts = r.get("timestamp_created")
            date = ""
            if isinstance(ts, (int, float)):
                try:
                    date = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
                except (OverflowError, OSError, ValueError):
                    date = ""
            out.append({
                "author": author,
                "comment": text,
                "likes": r.get("votes_up") if r.get("votes_up") is not None else "",
                "date": date,
                "rating": "5" if r.get("voted_up") else "1",
                "platform": "steam",
                "link": url,
            })
            new_count += 1
            if len(out) >= lim:
                break
        next_cursor = body.get("cursor") or ""
        if new_count == 0 or not next_cursor or next_cursor == cursor:
            break
        cursor = next_cursor
    if not out:
        raise LinkFetchError("No reviews found for this app.")
    return out


# ----------------------------------------------------------
# Goodreads (free, public book page, no API key)
# ----------------------------------------------------------
def _parse_goodreads_url(url):
    try:
        p = urlparse(url if "://" in url else "https://" + url)
    except ValueError:
        return False
    host = (p.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    return host == "goodreads.com" or host.endswith(".goodreads.com")


def _unescape_goodreads_text(raw):
    t = raw
    try:
        t = json.loads('"' + raw + '"')
    except Exception:
        pass
    # Decode any leftover \\uXXXX escapes.
    def _u(m):
        try:
            return chr(int(m.group(1), 16))
        except ValueError:
            return m.group(0)
    t = re.sub(r"\\u([0-9a-fA-F]{4})", _u, t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = (t.replace("&nbsp;", " ").replace("&amp;", "&").replace("&quot;", '"')
          .replace("&#39;", "'").replace("&lt;", "<").replace("&gt;", ">"))
    return re.sub(r"\s+", " ", t).strip()


def _fetch_goodreads(url, limit, progress):
    if not _parse_goodreads_url(url):
        raise LinkFetchError("This is not a Goodreads book link. Copy the full book page link.")
    try:
        lim = int(limit or 0)
    except (TypeError, ValueError):
        lim = 0
    if lim <= 0:
        lim = 200
    if progress:
        progress("Connecting to Goodreads\u2026")
    req = urllib.request.Request(url if "://" in url else "https://" + url,
                                 headers={"User-Agent": _UA})
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            page = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        raise LinkFetchError(f"Goodreads did not give the page (error {e.code}). Check the link and try again.")
    except (urllib.error.URLError, TimeoutError, OSError):
        raise LinkFetchError("No internet connection, or Goodreads did not answer. Check your internet and try again.")
    out = []
    seen = set()
    for m in re.finditer(r'"text":"([^"]{40,6000})"', page):
        text = _unescape_goodreads_text(m.group(1))
        if len(text) < 40 or " " not in text:
            continue
        if text in seen:
            continue
        seen.add(text)
        out.append({
            "author": "",
            "comment": text,
            "likes": "",
            "date": "",
            "rating": "",
            "platform": "goodreads",
            "link": url,
        })
        if len(out) >= lim:
            break
    if not out:
        raise LinkFetchError("No reviews found on this book page.")
    return out


# ----------------------------------------------------------
# Import comments from a file saved from any site
# ----------------------------------------------------------
_TEXT_KEYS = {
    "comment", "comments", "review", "reviews", "reviewcontent", "review content",
    "reviewtext", "review text", "review body", "reviewbody", "text", "content", "body",
    "message", "description", "summary", "opinion", "note", "feedback", "caption",
    "tweet", "post text", "comment text", "commenttext",
}
_AUTHOR_KEYS = {
    "author", "author name", "authorname", "user", "username", "user name", "name",
    "reviewer", "reviewer name", "reviewername", "buyer", "buyer name", "buyername",
    "profile", "profile name", "profilename", "nickname", "screen name", "display name",
    "customer", "full name", "from", "channel",
}
_DATE_KEYS = {
    "date", "review date", "reviewdate", "review time", "reviewtime", "time", "created",
    "created at", "createdat", "timestamp", "datetime", "date time", "bought date",
    "boughtdate", "published", "published at", "publishedat",
}
_RATING_KEYS = {"rating", "stars", "star", "rate", "score", "overall rating", "review rating", "star rating"}
_LIKES_KEYS = {
    "likes", "like", "like count", "likecount", "likes count", "upvotes", "up votes",
    "helpful", "helpful votes", "helpful count", "favorites", "favorite count", "hearts", "reactions",
}
_LINK_KEYS = {"link", "url", "post link", "permalink", "page", "source url"}
_PLATFORM_KEYS = {"platform", "source", "site", "network"}


def _norm_key(k):
    return re.sub(r"[\s_\-]+", " ", str(k).strip().lower())


def _text_of(v):
    """Return simple text from a value that may be nested."""
    if v is None:
        return ""
    if isinstance(v, dict):
        for k in ("text", "content", "name", "value", "title", "displayName"):
            if v.get(k):
                return _text_of(v[k])
        return ""
    if isinstance(v, list):
        return " ".join(x for x in (_text_of(i) for i in v) if x).strip()
    return str(v).strip()


def _format_date(v):
    s = _text_of(v)
    if not s:
        return ""
    try:
        num = float(s)
    except ValueError:
        return s
    if num > 1e11:  # milliseconds
        num /= 1000.0
    if num > 1e8:
        try:
            return datetime.fromtimestamp(num, tz=timezone.utc).strftime("%Y-%m-%d")
        except (OverflowError, OSError, ValueError):
            return s
    return s


def _clean_rating(v):
    s = _text_of(v)
    if not s:
        return ""
    m = re.search(r"\d+(?:\.\d+)?", s)
    return m.group(0) if m else s


def _pick_key(keys, wanted):
    norm = {k: _norm_key(k) for k in keys}
    for k, n in norm.items():
        if n in wanted:
            return k
    for k, n in norm.items():
        for w in wanted:
            if len(w) >= 6 and len(n) >= 6 and (w in n or n in w):
                return k
    return None


def _find_text_key(keys, rows):
    k = _pick_key(keys, _TEXT_KEYS)
    if k:
        return k
    # No known header: pick the column with the longest average text.
    best, best_len = None, 0.0
    for col in keys:
        vals = [_text_of(r.get(col)) for r in rows[:30]]
        vals = [v for v in vals if v]
        if not vals:
            continue
        avg = sum(len(v) for v in vals) / len(vals)
        if avg > best_len:
            best, best_len = col, avg
    if best and best_len >= 10:
        return best
    return None


def _rows_to_comments(rows):
    if not rows:
        raise LinkFetchError("The file has no rows to import.")
    keys = []
    for r in rows[:20]:
        for k in r.keys():
            if k not in keys:
                keys.append(k)
    tkey = _find_text_key(keys, rows)
    if not tkey:
        raise LinkFetchError("No comment or review text was found in this file.")
    akey = _pick_key(keys, _AUTHOR_KEYS)
    dkey = _pick_key(keys, _DATE_KEYS)
    rkey = _pick_key(keys, _RATING_KEYS)
    lkey = _pick_key(keys, _LIKES_KEYS)
    link_key = _pick_key(keys, _LINK_KEYS)
    pkey = _pick_key(keys, _PLATFORM_KEYS)
    out = []
    for r in rows:
        text = _text_of(r.get(tkey))
        if not text:
            continue
        out.append({
            "author": _text_of(r.get(akey)) if akey else "",
            "comment": text,
            "likes": _text_of(r.get(lkey)) if lkey else "",
            "date": _format_date(r.get(dkey)) if dkey else "",
            "rating": _clean_rating(r.get(rkey)) if rkey else "",
            "platform": (_text_of(r.get(pkey)) if pkey else "") or "file",
            "link": _text_of(r.get(link_key)) if link_key else "",
        })
    if not out:
        raise LinkFetchError("No comment or review text was found in this file.")
    return out


def _find_json_rows(obj):
    if isinstance(obj, list):
        if obj and isinstance(obj[0], dict):
            return obj
        return None
    if isinstance(obj, dict):
        for k in ("comments", "comment", "reviews", "review", "items", "data", "results",
                  "rows", "records", "entries", "model"):
            if k in obj:
                r = _find_json_rows(obj[k])
                if r:
                    return r
        for v in obj.values():
            r = _find_json_rows(v)
            if r:
                return r
    return None


def load_comments_file(path):
    """Read comments from a CSV, TSV, JSON or TXT file saved from any site.

    Returns a list of dicts: author, comment, likes, date, rating, platform, link.
    """
    ext = os.path.splitext(path)[1].lower()
    try:
        if ext == ".json":
            with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
                data = json.load(f)
            rows = _find_json_rows(data)
            if not rows:
                raise LinkFetchError("No comments list was found in this JSON file.")
            return _rows_to_comments(rows)
        if ext == ".txt":
            with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
                lines = [ln.strip() for ln in f if ln.strip()]
            if not lines:
                raise LinkFetchError("The text file is empty.")
            return [{"author": "", "comment": ln, "likes": "", "date": "", "rating": "",
                     "platform": "file", "link": ""} for ln in lines]
        # CSV, TSV or another text table
        with open(path, "r", encoding="utf-8-sig", errors="replace", newline="") as f:
            sample = f.read(8192)
            f.seek(0)
            try:
                dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
            except csv.Error:
                dialect = csv.excel
            rows = list(csv.DictReader(f, dialect=dialect))
        rows = [{k: v for k, v in r.items() if k is not None} for r in rows]
        return _rows_to_comments(rows)
    except LinkFetchError:
        raise
    except (OSError, ValueError, csv.Error):
        raise LinkFetchError("Could not read this file. Use a CSV, JSON or TXT file with comment text.")
