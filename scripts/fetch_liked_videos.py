"""
Fetch raw data from the user's YouTube "Liked Videos" playlist, for the
youtube-liked-videos Hermes cron jobs (Import Inicial + Sincronizacao
Incremental) to classify/summarize/tag.

This script does ONLY mechanical fetching (API calls + transcript
download) -- no LLM classification/summary here. The Hermes cron run reads
this script's JSON output and does the classification/summary/tags itself
(that's "the LLM" in this pipeline; see docs/deploy.md).

Credentials (NEVER put these in this repo): read from env vars, meant to
live in $HERMES_HOME/.env --
    YOUTUBE_OAUTH_CLIENT_ID
    YOUTUBE_OAUTH_CLIENT_SECRET
    YOUTUBE_OAUTH_REFRESH_TOKEN

Usage:
    python fetch_liked_videos.py                      # full history (Import Inicial), no transcript (metadata only -- fast, avoids YouTube transcript rate-limiting on large batches)
    python fetch_liked_videos.py --since 2026-11-01T00:00:00Z   # only liked after this (Sincronizacao Incremental), no transcript
    python fetch_liked_videos.py --video-id dQw4w9WgXcQ          # single video (used both for Adicao Manual por Link AND to fetch the transcript of a video already classified as AI-related) -- transcript IS fetched in this mode
    python fetch_liked_videos.py --since ... --with-transcript   # force transcript fetch even in bulk mode (slower, riskier wrt rate limits -- normally not needed)

Prints a JSON array to stdout, one object per video:
    {
      "video_id", "title", "channel", "published_at", "liked_at",
      "description", "thumbnail_url", "transcript_text" (joined captions, "" if unavailable OR not fetched in this mode)
    }
"""
import argparse
import json
import os
import sys

import google.auth.transport.requests
import google.oauth2.credentials
import googleapiclient.discovery
import googleapiclient.errors

try:
    from youtube_transcript_api import YouTubeTranscriptApi
    from youtube_transcript_api._errors import (
        TranscriptsDisabled, NoTranscriptFound, VideoUnavailable,
        IpBlocked, RequestBlocked,
    )
except ImportError:
    YouTubeTranscriptApi = None
    TranscriptsDisabled = NoTranscriptFound = VideoUnavailable = IpBlocked = RequestBlocked = Exception

LIKED_PLAYLIST_ID = "LL"  # special alias for the authenticated user's Liked Videos playlist


def get_credentials():
    client_id = os.environ.get("YOUTUBE_OAUTH_CLIENT_ID")
    client_secret = os.environ.get("YOUTUBE_OAUTH_CLIENT_SECRET")
    refresh_token = os.environ.get("YOUTUBE_OAUTH_REFRESH_TOKEN")
    missing = [n for n, v in [
        ("YOUTUBE_OAUTH_CLIENT_ID", client_id),
        ("YOUTUBE_OAUTH_CLIENT_SECRET", client_secret),
        ("YOUTUBE_OAUTH_REFRESH_TOKEN", refresh_token),
    ] if not v]
    if missing:
        print(f"Missing env vars: {', '.join(missing)}", file=sys.stderr)
        sys.exit(1)

    creds = google.oauth2.credentials.Credentials(
        token=None,
        refresh_token=refresh_token,
        client_id=client_id,
        client_secret=client_secret,
        token_uri="https://oauth2.googleapis.com/token",
    )
    creds.refresh(google.auth.transport.requests.Request())
    return creds


def fetch_transcript_text(video_id: str) -> dict:
    """Returns {"text": str, "blocked": bool}. `blocked=True` means the fetch
    failed because YouTube is rate-limiting/IP-blocking this host right now --
    NOT because the video truly lacks captions. Callers must NEVER treat a
    blocked result as "no transcript available"; retry later instead."""
    if YouTubeTranscriptApi is None:
        return {"text": "", "blocked": False}
    try:
        api = YouTubeTranscriptApi()
        transcript = api.fetch(video_id, languages=["pt", "pt-PT", "pt-BR", "en"])
        return {"text": " ".join(snippet.text for snippet in transcript), "blocked": False}
    except (TranscriptsDisabled, NoTranscriptFound, VideoUnavailable):
        # Confirmed: this video genuinely has no captions (or is unavailable).
        return {"text": "", "blocked": False}
    except (IpBlocked, RequestBlocked):
        # YouTube is blocking this host right now -- not a caption-availability fact.
        return {"text": "", "blocked": True}
    except Exception:
        # Unknown failure: treat conservatively as "unknown/blocked", never as confirmed-empty,
        # so a caller doesn't silently record a permanent "no transcript" on a transient error.
        return {"text": "", "blocked": True}


def fetch_video_details(youtube, video_ids):
    """Returns {video_id: {title, channel, published_at, description, thumbnail_url}}"""
    details = {}
    for i in range(0, len(video_ids), 50):
        batch = video_ids[i:i + 50]
        resp = youtube.videos().list(part="snippet", id=",".join(batch)).execute()
        for item in resp.get("items", []):
            sn = item["snippet"]
            details[item["id"]] = {
                "title": sn.get("title"),
                "channel": sn.get("channelTitle"),
                "published_at": sn.get("publishedAt"),
                "description": sn.get("description"),
                "thumbnail_url": (sn.get("thumbnails", {}).get("high") or sn.get("thumbnails", {}).get("default") or {}).get("url"),
            }
    return details


def fetch_liked_playlist_items(youtube, since: str | None):
    """Yields (video_id, liked_at) from the Liked Videos playlist, newest first.
    Stops early once items older than `since` are reached (API returns newest-first)."""
    page_token = None
    while True:
        resp = youtube.playlistItems().list(
            part="snippet",
            playlistId=LIKED_PLAYLIST_ID,
            maxResults=50,
            pageToken=page_token,
        ).execute()
        for item in resp.get("items", []):
            liked_at = item["snippet"]["publishedAt"]  # date added to the Liked playlist == like date
            if since and liked_at <= since:
                return
            video_id = item["snippet"]["resourceId"]["videoId"]
            yield video_id, liked_at
        page_token = resp.get("nextPageToken")
        if not page_token:
            return


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--since", help="ISO timestamp; only videos liked after this (incremental sync)")
    parser.add_argument("--video-id", help="Fetch a single video by id (manual add-by-link enrichment, or transcript fetch for an already-classified video)")
    parser.add_argument("--with-transcript", action="store_true", help="Force transcript fetch in bulk mode too (slower, risk of rate-limiting)")
    args = parser.parse_args()

    creds = get_credentials()
    youtube = googleapiclient.discovery.build("youtube", "v3", credentials=creds)

    fetch_transcript = bool(args.video_id) or args.with_transcript

    if args.video_id:
        details = fetch_video_details(youtube, [args.video_id])
        video_id_liked_pairs = [(args.video_id, None)]
    else:
        video_id_liked_pairs = list(fetch_liked_playlist_items(youtube, args.since))
        details = fetch_video_details(youtube, [v for v, _ in video_id_liked_pairs])

    results = []
    for video_id, liked_at in video_id_liked_pairs:
        d = details.get(video_id)
        if not d:
            continue  # video deleted/private since being liked
        transcript = fetch_transcript_text(video_id) if fetch_transcript else {"text": "", "blocked": False}
        results.append({
            "video_id": video_id,
            "title": d["title"],
            "channel": d["channel"],
            "published_at": d["published_at"],
            "liked_at": liked_at,
            "description": d["description"],
            "thumbnail_url": d["thumbnail_url"],
            "transcript_text": transcript["text"],
            "transcript_blocked": transcript["blocked"],
        })

    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
