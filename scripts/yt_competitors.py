"""K치킨 경쟁사 유튜브 채널 + 뉴욕 K치킨 관련 인기 영상의 반응(조회·좋아요·댓글) 수집.
결과: data/competitors/youtube_YYYYMMDD.json
환경변수: YOUTUBE_API_KEY
"""
import json, os, sys, datetime, urllib.request, urllib.parse, urllib.error

API = "https://www.googleapis.com/youtube/v3"
KEY = os.environ.get("YOUTUBE_API_KEY", "")

BRANDS = [
    ("bb.q Chicken", "bb.q Chicken USA"),
    ("Bonchon", "Bonchon Chicken"),
    ("Kyochon", "Kyochon Chicken USA"),
    ("Pelicana", "Pelicana Chicken USA"),
    ("Coqodaq", "Coqodaq"),
    ("NeNe Chicken", "NeNe Chicken"),
    ("Mom's Touch", "Mom's Touch USA"),
]
TOPICS = [
    "Korean fried chicken NYC",
    "best Korean fried chicken New York",
    "Korean fried chicken New Jersey",
    "Coqodaq NYC review",
    "bb.q chicken review",
    "Bonchon review",
    "Pelicana chicken review",
    "Koreatown NYC food",
    "Korean restaurant NYC review",
    "NYC fried chicken shorts",
    "Queens Flushing Korean fried chicken",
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


def videos(ids):
    if not ids:
        return []
    r = get("videos", part="snippet,statistics,contentDetails", id=",".join(ids))
    out = []
    for v in r.get("items", []):
        s, st = v["snippet"], v.get("statistics", {})
        out.append({"id": v["id"], "url": f"https://youtu.be/{v['id']}", "title": s["title"], "channel": s["channelTitle"],
                    "published": s["publishedAt"][:10], "duration": v["contentDetails"]["duration"],
                    "views": int(st.get("viewCount", 0)), "likes": int(st["likeCount"]) if "likeCount" in st else None,
                    "comments": int(st["commentCount"]) if "commentCount" in st else None})
    return out


def top_comments(vid, n=6):
    r = get("commentThreads", part="snippet", videoId=vid, order="relevance", maxResults=n, textFormat="plainText")
    return [{"text": c["snippet"]["topLevelComment"]["snippet"]["textDisplay"][:280],
             "likes": c["snippet"]["topLevelComment"]["snippet"].get("likeCount", 0)} for c in r.get("items", [])]


def main():
    if not KEY:
        note("YOUTUBE_API_KEY 없음", "error"); sys.exit(1)
    out = {"fetched_utc": datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M"), "brands": [], "topics": []}
    for brand, q in BRANDS:
        s = get("search", part="snippet", q=q, type="channel", maxResults=3)
        if "_error" in s:
            note(f"검색 오류 {s['_error']}: {s['_body']}", "error"); sys.exit(1)
        cands = [i["snippet"]["channelId"] for i in s.get("items", [])]
        ch = get("channels", part="snippet,statistics,contentDetails", id=",".join(cands)) if cands else {}
        items = ch.get("items", [])
        key = brand.lower().replace(".", "").replace("'", "").split()[0]
        match = [c for c in items if key in c["snippet"]["title"].lower().replace(".", "").replace("'", "")]
        c = (match or items or [None])[0]
        if not c:
            out["brands"].append({"brand": brand, "found": False}); continue
        up = c["contentDetails"]["relatedPlaylists"]["uploads"]
        pl = get("playlistItems", part="contentDetails", playlistId=up, maxResults=15)
        vids = videos([i["contentDetails"]["videoId"] for i in pl.get("items", [])])
        for v in sorted(vids, key=lambda v: -v["views"])[:2]:
            v["top_comments"] = top_comments(v["id"])
        st = c["statistics"]
        out["brands"].append({"brand": brand, "found": True, "matched_title": c["snippet"]["title"], "channel_id": c["id"],
                              "country": c["snippet"].get("country"), "subscribers": int(st.get("subscriberCount", 0)),
                              "total_views": int(st.get("viewCount", 0)), "video_count": int(st.get("videoCount", 0)),
                              "recent_videos": vids})
    since = (datetime.datetime.utcnow() - datetime.timedelta(days=365)).strftime("%Y-%m-%dT00:00:00Z")
    for q in TOPICS:
        s = get("search", part="snippet", q=q, type="video", order="viewCount", maxResults=10, publishedAfter=since, regionCode="US")
        vids = videos([i["id"]["videoId"] for i in s.get("items", [])])
        for v in vids[:3]:
            v["top_comments"] = top_comments(v["id"])
        out["topics"].append({"query": q, "since": since[:10], "videos": vids})
    os.makedirs("data/competitors", exist_ok=True)
    path = f"data/competitors/youtube_{datetime.datetime.utcnow():%Y%m%d}.json"
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    note(f"저장: {path} — 브랜드 {sum(b['found'] for b in out['brands'])}/{len(BRANDS)}, 주제 영상 {sum(len(t['videos']) for t in out['topics'])}개")


if __name__ == "__main__":
    main()
