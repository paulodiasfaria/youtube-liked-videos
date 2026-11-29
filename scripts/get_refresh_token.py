"""
One-time helper: obtain a YouTube Data API v3 refresh_token for the
youtube-liked-videos cron pipeline.

Run this ONCE locally. It does NOT open your browser automatically (so it
never touches your existing Edge session) -- it prints a URL for you to
open yourself, waits for you to approve, and catches the redirect on a
local port.

Prereqs (set in $HERMES_HOME/.env BEFORE running this):
    YOUTUBE_OAUTH_CLIENT_ID=...
    YOUTUBE_OAUTH_CLIENT_SECRET=...

The Google Cloud OAuth client must be of type "Desktop app" (installed
app) -- that type allows the http://localhost loopback redirect this
script uses. If it's a "Web application" client, add
http://localhost:8765/ to its authorized redirect URIs first.

Usage:
    python scripts/get_refresh_token.py

On success, prints the refresh_token and appends it to $HERMES_HOME/.env
as YOUTUBE_OAUTH_REFRESH_TOKEN (skips if that key is already set there).
"""
import os
import sys

from dotenv import load_dotenv
from google_auth_oauthlib.flow import InstalledAppFlow

HERMES_HOME = os.environ.get("HERMES_HOME", os.path.expanduser("~/.hermes"))
ENV_PATH = os.path.join(HERMES_HOME, ".env")

SCOPES = ["https://www.googleapis.com/auth/youtube.readonly"]


def main():
    load_dotenv(ENV_PATH)
    client_id = os.environ.get("YOUTUBE_OAUTH_CLIENT_ID")
    client_secret = os.environ.get("YOUTUBE_OAUTH_CLIENT_SECRET")
    if not client_id or not client_secret:
        print(f"Set YOUTUBE_OAUTH_CLIENT_ID and YOUTUBE_OAUTH_CLIENT_SECRET in {ENV_PATH} first.", file=sys.stderr)
        sys.exit(1)

    client_config = {
        "installed": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": ["http://localhost"],
        }
    }
    flow = InstalledAppFlow.from_client_config(client_config, scopes=SCOPES)

    print("Open this URL yourself in any browser, log in, and approve access:", file=sys.stderr)
    creds = flow.run_local_server(port=8765, open_browser=False, prompt="consent", access_type="offline")

    if not creds.refresh_token:
        print("No refresh_token returned -- Google only issues one on first consent "
              "(or when access_type=offline + prompt=consent is forced, which this script already does). "
              "If this keeps happening, revoke the app's access at https://myaccount.google.com/permissions "
              "and run this script again.", file=sys.stderr)
        sys.exit(1)

    print(f"\nrefresh_token obtained: {creds.refresh_token[:8]}...{creds.refresh_token[-4:]}")

    lines = []
    if os.path.exists(ENV_PATH):
        with open(ENV_PATH, "r", encoding="utf-8") as f:
            lines = f.readlines()

    existing_idx = next((i for i, line in enumerate(lines) if line.startswith("YOUTUBE_OAUTH_REFRESH_TOKEN=")), None)
    if existing_idx is not None:
        lines[existing_idx] = f"YOUTUBE_OAUTH_REFRESH_TOKEN={creds.refresh_token}\n"
        with open(ENV_PATH, "w", encoding="utf-8") as f:
            f.writelines(lines)
        print(f"Replaced existing YOUTUBE_OAUTH_REFRESH_TOKEN in {ENV_PATH}")
    else:
        with open(ENV_PATH, "a", encoding="utf-8") as f:
            f.write(f"\nYOUTUBE_OAUTH_REFRESH_TOKEN={creds.refresh_token}\n")
        print(f"Appended YOUTUBE_OAUTH_REFRESH_TOKEN to {ENV_PATH}")


if __name__ == "__main__":
    main()
