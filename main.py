from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
import yt_dlp
import httpx
import asyncio
 
app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"]
)
 
INVIDIOUS_INSTANCES = [
    "https://iv.melmac.space",
    "https://invidious.projectsegfau.lt",
    "https://yt.artemislena.eu",
    "https://inv.riverside.rocks",
    "https://invidious.nerdvpn.de",
    "https://y.com.sb",
    "https://invidious.tiekoetter.com"
]
 
YDL_OPTS_BASE = {
    "quiet": True,
    "no_warnings": True,
    "skip_download": True,
    "nocheckcertificate": True,
    "http_headers": {
        "User-Agent": "Mozilla/5.0 (Linux; Android 13) "
                      "AppleWebKit/537.36 Chrome/120.0.0.0 "
                      "Mobile Safari/537.36",
        "Accept-Language": "en-US,en;q=0.9",
    }
}
 
@app.api_route("/", methods=["GET", "HEAD"])
def health():
    return {"status": "ok", "service": "FreeStream Backend"}
 
@app.get("/formats/{video_id}")
def get_formats(video_id: str):
    strategies = [
        # Strategy 1: Android client
        {**YDL_OPTS_BASE, "extractor_args": {
            "youtube": {"client": ["android"]}
        }},
        # Strategy 2: Web client
        {**YDL_OPTS_BASE, "extractor_args": {
            "youtube": {"client": ["web"]}
        }},
        # Strategy 3: iOS client
        {**YDL_OPTS_BASE, "extractor_args": {
            "youtube": {"client": ["ios"]}
        }},
        # Strategy 4: TV embed
        {**YDL_OPTS_BASE, "extractor_args": {
            "youtube": {"client": ["tv_embedded"]}
        }},
    ]
 
    last_error = None
    for i, opts in enumerate(strategies):
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(
                    f"https://www.youtube.com/watch?v={video_id}",
                    download=False
                )
            formats = []
            for f in info.get("formats", []):
                url = f.get("url", "")
                if not url or "manifest" in url.lower():
                    continue
                has_v = f.get("vcodec", "none") != "none"
                has_a = f.get("acodec", "none") != "none"
                if not has_v and not has_a:
                    continue
                formats.append({
                    "url": url,
                    "ext": f.get("ext", "mp4"),
                    "format_note": f.get("format_note", ""),
                    "filesize": f.get("filesize") or
                                f.get("filesize_approx") or 0,
                    "height": f.get("height") or 0,
                    "fps": f.get("fps") or 0,
                    "abr": f.get("abr") or 0,
                    "type": "combined" if has_v and has_a
                            else "video" if has_v else "audio"
                })
            if formats:
                formats.sort(key=lambda x: (
                    {"combined":0,"video":1,"audio":2}[x["type"]],
                    -(x["height"] or 0),
                    -(x["abr"] or 0)
                ))
                return {
                    "title": info.get("title", video_id),
                    "duration": info.get("duration", 0),
                    "thumbnail": info.get("thumbnail", ""),
                    "formats": formats,
                    "strategy": i + 1
                }
        except Exception as e:
            last_error = str(e)
            continue
 
    raise HTTPException(
        status_code=400,
        detail=f"All strategies failed. Last error: {last_error}"
    )
 
@app.get("/metadata/{video_id}")
async def get_metadata(video_id: str):
    async with httpx.AsyncClient(timeout=8) as client:
        for instance in INVIDIOUS_INSTANCES:
            try:
                r = await client.get(
                    f"{instance}/api/v1/videos/{video_id}"
                )
                if r.status_code == 200:
                    data = r.json()
                    return {
                        "title": data.get("title",""),
                        "description": data.get("description",""),
                        "lengthSeconds": data.get("lengthSeconds",0),
                        "viewCount": data.get("viewCount",0),
                        "likeCount": data.get("likeCount",0),
                        "author": data.get("author",""),
                        "authorId": data.get("authorId",""),
                        "thumbnailUrl": (data.get("videoThumbnails",[{}])[0]
                                        .get("url","")),
                        "isShort": data.get("lengthSeconds",999) <= 60,
                        "instance": instance
                    }
            except Exception:
                continue
    raise HTTPException(status_code=404, detail="Metadata not found")
 
@app.get("/search")
async def search(
    q: str = Query(...),
    page: int = 1,
    type: str = "video"
):
    async with httpx.AsyncClient(timeout=8) as client:
        for instance in INVIDIOUS_INSTANCES:
            try:
                r = await client.get(
                    f"{instance}/api/v1/search",
                    params={"q": q, "page": page,
                            "type": type, "sort_by": "relevance"}
                )
                if r.status_code == 200:
                    return {"results": r.json(), "instance": instance}
            except Exception:
                continue
    raise HTTPException(status_code=503, detail="Search unavailable")
 
@app.get("/trending")
async def trending(region: str = "US", type: str = "default"):
    async with httpx.AsyncClient(timeout=8) as client:
        for instance in INVIDIOUS_INSTANCES:
            try:
                r = await client.get(
                    f"{instance}/api/v1/trending",
                    params={"region": region, "type": type}
                )
                if r.status_code == 200:
                    return {"results": r.json(), "instance": instance}
            except Exception:
                continue
    raise HTTPException(status_code=503, detail="Trending unavailable")
 
@app.get("/channel/{channel_id}")
async def channel(channel_id: str):
    async with httpx.AsyncClient(timeout=8) as client:
        for instance in INVIDIOUS_INSTANCES:
            try:
                r = await client.get(
                    f"{instance}/api/v1/channels/{channel_id}"
                )
                if r.status_code == 200:
                    return r.json()
            except Exception:
                continue
    raise HTTPException(status_code=404, detail="Channel not found")
 
@app.get("/channel/{channel_id}/videos")
async def channel_videos(channel_id: str, page: int = 1):
    async with httpx.AsyncClient(timeout=8) as client:
        for instance in INVIDIOUS_INSTANCES:
            try:
                r = await client.get(
                    f"{instance}/api/v1/channels/{channel_id}/videos",
                    params={"page": page}
                )
                if r.status_code == 200:
                    return r.json()
            except Exception:
                continue
    raise HTTPException(status_code=404, detail="Channel videos not found")
 
@app.get("/comments/{video_id}")
async def comments(video_id: str):
    async with httpx.AsyncClient(timeout=8) as client:
        for instance in INVIDIOUS_INSTANCES:
            try:
                r = await client.get(
                    f"{instance}/api/v1/comments/{video_id}"
                )
                if r.status_code == 200:
                    return r.json()
            except Exception:
                continue
    raise HTTPException(status_code=404, detail="Comments not found")
