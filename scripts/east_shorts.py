"""미시시피강 동쪽(뉴욕지사 권역) K치킨 인기 유튜브 쇼츠 + 썸네일 수집.
결과: data/east_shorts/shorts_YYYYMMDD.json, data/east_shorts/thumbs/<id>.jpg
틱톡 URL 목록(data/east_shorts/tiktok_urls.txt)이 있으면 oEmbed로 제목·썸네일도 받는다.
환경변수: YOUTUBE_API_KEY
"""
import json, os, sys, datetime, urllib.request, urllib.parse, urllib.error

API = "https://www.googleapis.com/youtube/v3"
KEY = os.environ.get("YOUTUBE_API_KEY", "")
OUT = "data/east_shorts"
QUERIES = [
    "Korean fried chicken NYC", "Korean fried chicken New Jersey", "Korean fried chicken Philadelphia",
    "Korean fried chicken Boston", "Korean fried chicken Atlanta", "Korean fried chicken Chicago",
    "Korean fried chicken DC Virginia", "Korean fried chicken Florida", "Korean fried chicken Ohio Michigan",
    "Korean fried chicken Queens Flushing", "Koreatown NYC fried chicken", "bb.q chicken NYC",
    "Bonchon chicken", "Pelicana chicken", "Coqodaq", "Korean fried chicken review shorts",
]


def note(m, lv="notice"):
    if KEY:
        m = m.replace(KEY, "***")
    print(f"::{lv}::" + m.replace("%", "%25").replace("\n", "%0A"))


def get(path, **p):
    p["key"] = KEY
    try:
        with urllib.request.urlopen(f"{API}/{path}?" + urllib.parse.urlencode(p), timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return {"_error": e.code, "_body": e.read().decode(errors="replace")[:300]}


def dl(url, path):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as r, open(path, "wb") as f:
            f.write(r.read())
        return True
    except Exception as e:
        note(f"썸네일 실패 {url[:60]}: {e}", "warning")
        return False


def main():
    os.makedirs(f"{OUT}/thumbs", exist_ok=True)
    since = (datetime.datetime.utcnow() - datetime.timedelta(days=365)).strftime("%Y-%m-%dT00:00:00Z")
    found = {}
    for q in QUERIES:
        s = get("search", part="snippet", q=q, type="video", videoDuration="short", order="viewCount",
                maxResults=15, publishedAfter=since, regionCode="US", relevanceLanguage="en")
        if "_error" in s:
            note(f"검색 오류 {s['_error']}: {s['_body']}", "error"); sys.exit(1)
        for it in s.get("items", []):
            found.setdefault(it["id"]["videoId"], []).append(q)
    ids = list(found)
    vids = []
    for i in range(0, len(ids), 50):
        r = get("videos", part="snippet,statistics,contentDetails", id=",".join(ids[i:i + 50]))
        for v in r.get("items", []):
            s, st = v["snippet"], v.get("statistics", {})
            vids.append({"platform": "youtube", "id": v["id"], "url": f"https://www.youtube.com/shorts/{v['id']}",
                         "title": s["title"], "channel": s["channelTitle"], "published": s["publishedAt"][:10],
                         "duration": v["contentDetails"]["duration"], "tags": s.get("tags", [])[:10],
                         "description": (s.get("description") or "")[:300],
                         "views": int(st.get("viewCount", 0)), "likes": int(st.get("likeCount", 0) or 0),
                         "comments": int(st.get("commentCount", 0) or 0), "queries": found[v["id"]]})
    vids.sort(key=lambda v: -v["views"])
    for v in vids:
        p = f"{OUT}/thumbs/yt_{v['id']}.jpg"
        if os.path.exists(p) or dl(f"https://i.ytimg.com/vi/{v['id']}/hqdefault.jpg", p):
            v["thumb"] = p
    for v in vids[:40]:
        c = get("commentThreads", part="snippet", videoId=v["id"], order="relevance", maxResults=4, textFormat="plainText")
        v["top_comments"] = [x["snippet"]["topLevelComment"]["snippet"]["textDisplay"][:200] for x in c.get("items", [])]
        p = f"{OUT}/thumbs/yt_{v['id']}.jpg"
        if os.path.exists(p) or dl(f"https://i.ytimg.com/vi/{v['id']}/hqdefault.jpg", p):
            v["thumb"] = p
    tiktok = []
    tp = f"{OUT}/tiktok_urls.txt"
    if os.path.exists(tp):
        for line in open(tp, encoding="utf-8"):
            parts = line.strip().split("\t")
            if not parts or not parts[0].startswith("http"):
                continue
            url = parts[0]
            try:
                with urllib.request.urlopen("https://www.tiktok.com/oembed?url=" + urllib.parse.quote(url, safe=""), timeout=30) as r:
                    o = json.load(r)
            except Exception as e:
                note(f"틱톡 oEmbed 실패 {url}: {e}", "warning"); o = {}
            vid = url.rstrip("/").split("/")[-1]
            item = {"platform": "tiktok", "id": vid, "url": url, "title": o.get("title", ""), "channel": o.get("author_name", ""),
                    "views_text": parts[1] if len(parts) > 1 else ""}
            if o.get("thumbnail_url"):
                p = f"{OUT}/thumbs/tt_{vid}.jpg"
                if os.path.exists(p) or dl(o["thumbnail_url"], p):
                    item["thumb"] = p
            tiktok.append(item)
    ip = f"{OUT}/thumb_urls.txt"
    if os.path.exists(ip):
        for line in open(ip, encoding="utf-8"):
            parts = line.rstrip("\n").split("\t")
            if len(parts) == 2 and parts[1].startswith("http"):
                dl(parts[1], f"{OUT}/thumbs/{parts[0]}.jpg")
    path = f"{OUT}/shorts_{datetime.datetime.utcnow():%Y%m%d}.json"
    json.dump({"fetched_utc": datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M"), "region": "미시시피강 동쪽",
               "youtube": vids, "tiktok": tiktok}, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    note(f"저장 {path}: 쇼츠 {len(vids)}개, 틱톡 {len(tiktok)}개, 썸네일 {sum('thumb' in v for v in vids + tiktok)}개")


if __name__ == "__main__":
    main()
