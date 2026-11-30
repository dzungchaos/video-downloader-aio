import os
from typing import Callable, Optional

import yt_dlp

VIDEO_HEIGHT_TARGETS = {"1080p": 1080, "720p": 720, "480p": 480, "360p": 360}
AUDIO_BITRATE_TARGETS = {"320kbps": 320, "192kbps": 192, "128kbps": 128, "96kbps": 96}


class DownloadError(Exception):
    pass


def _base_opts() -> dict:
    return {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
    }


def probe_best_available(url: str, media_type: str) -> int:
    """Return the best height (video) or bitrate in kbps (audio) the source offers."""
    with yt_dlp.YoutubeDL(_base_opts()) as ydl:
        info = ydl.extract_info(url, download=False)
    formats = info.get("formats") or [info]
    if media_type == "video":
        heights = [f.get("height") for f in formats if f.get("height")]
        return max(heights) if heights else 0
    abrs = [f.get("abr") for f in formats if f.get("abr")]
    return int(max(abrs)) if abrs else 0


def resolve_target(requested: int, best_available: int) -> int:
    """Cap the requested quality to whatever the source actually offers."""
    if best_available and best_available < requested:
        return best_available
    return requested


def _find_output_file(out_dir: str, video_id: Optional[str], preferred_ext: str) -> str:
    candidates = [f for f in os.listdir(out_dir) if not video_id or video_id in f]
    if not candidates:
        candidates = os.listdir(out_dir)
    for f in candidates:
        if f.lower().endswith(f".{preferred_ext}"):
            return os.path.join(out_dir, f)
    if candidates:
        return os.path.join(out_dir, candidates[0])
    raise DownloadError("Download finished but no output file was found")


def download_media(
    url: str,
    media_type: str,
    quality_label: str,
    out_dir: str,
    progress_cb: Optional[Callable[[dict], None]] = None,
) -> dict:
    """Download one URL as video or audio, capped at the requested quality.

    Returns {path, title, requested_quality, resolved_target, best_available}.
    """
    targets = VIDEO_HEIGHT_TARGETS if media_type == "video" else AUDIO_BITRATE_TARGETS
    if quality_label not in targets:
        raise DownloadError(f"Unsupported quality '{quality_label}' for {media_type}")
    requested = targets[quality_label]

    try:
        best_available = probe_best_available(url, media_type)
    except Exception as exc:
        raise DownloadError(f"Could not read source info: {exc}") from exc

    target = resolve_target(requested, best_available)
    outtmpl = os.path.join(out_dir, "%(title).150B [%(id)s].%(ext)s")

    def hook(d: dict) -> None:
        if progress_cb:
            progress_cb(d)

    if media_type == "video":
        ydl_opts = {
            **_base_opts(),
            "format": f"bestvideo[height<={target}]+bestaudio/best[height<={target}]/best",
            "outtmpl": outtmpl,
            "merge_output_format": "mp4",
            "progress_hooks": [hook],
        }
        preferred_ext = "mp4"
    else:
        ydl_opts = {
            **_base_opts(),
            "format": "bestaudio/best",
            "outtmpl": outtmpl,
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": f"{target}K",
            }],
            "progress_hooks": [hook],
        }
        preferred_ext = "mp3"

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
    except Exception as exc:
        raise DownloadError(str(exc)) from exc

    filepath = _find_output_file(out_dir, info.get("id"), preferred_ext)

    return {
        "path": filepath,
        "title": info.get("title") or os.path.basename(filepath),
        "requested_quality": quality_label,
        "resolved_target": target,
        "best_available": best_available,
    }
