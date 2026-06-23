from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import yt_dlp
 
app = FastAPI()
app.add_middleware(
    CORSMiddleware, allow_origins=["*"],
    allow_methods=["GET"], allow_headers=["*"]
)
 
@app.get("/")
def health():
    return {"status": "ok", "service": "FreeStream"}
 
@app.get("/formats/{video_id}")
def get_formats(video_id: str):
    try:
        with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True}) as ydl:
            info = ydl.extract_info(
                f"https://www.youtube.com/watch?v={video_id}",
                download=False
            )
        formats = []
        for f in info.get("formats", []):
            url = f.get("url", "")
            if not url or "manifest" in url:
                continue
            has_video = f.get("vcodec", "none") != "none"
            has_audio = f.get("acodec", "none") != "none"
            if not has_video and not has_audio:
                continue
            formats.append({
                "url": url,
                "ext": f.get("ext", "mp4"),
                "format_note": f.get("format_note", ""),
                "filesize": f.get("filesize") or f.get("filesize_approx") or 0,
                "height": f.get("height") or 0,
                "fps": f.get("fps") or 0,
                "abr": f.get("abr") or 0,
                "type": "combined" if has_video and has_audio
                        else "video" if has_video else "audio"
            })
        formats.sort(key=lambda f: (
            {"combined":0,"video":1,"audio":2}[f["type"]],
            -(f["height"] or 0), -(f["abr"] or 0)
        ))
        return {"title": info.get("title", video_id),
                "duration": info.get("duration", 0),
                "formats": formats}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
