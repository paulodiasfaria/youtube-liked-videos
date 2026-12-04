"""
youtube-liked-videos (AI-related) -- Flask app.

Arquivo pessoal e consultavel dos Liked Videos do YouTube classificados como
AI-related por LLM, com resumo, resumo de transcricao, tags e URLs relevantes.

Ver GLOSSARY.md e docs/adr/ na raiz do repo para o vocabulario e as decisoes
de design (ambito, retencao, alojamento).

Env vars (definidas no WSGI de producao, ver docs/deploy.md):
    YT_DB_PATH   - caminho para o ficheiro SQLite (default: ./youtube_videos.db)
    YT_API_KEY   - chave exigida (header X-API-Key) nos endpoints de escrita
"""
import os
import sqlite3
from datetime import datetime, timezone

from flask import Flask, g, jsonify, redirect, render_template, request, url_for

DB_PATH = os.environ.get("YT_DB_PATH", os.path.join(os.path.dirname(__file__), "youtube_videos.db"))
API_KEY = os.environ.get("YT_API_KEY", "")

app = Flask(__name__)


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    schema_path = os.path.join(os.path.dirname(__file__), "schema.sql")
    conn = sqlite3.connect(DB_PATH)
    with open(schema_path, "r", encoding="utf-8") as f:
        conn.executescript(f.read())
    migrate_schema(conn)
    conn.commit()
    conn.close()


def migrate_schema(conn):
    """Add columns that CREATE TABLE IF NOT EXISTS can't retrofit onto an
    existing deployed DB. Safe to call on every startup -- ignores the
    'duplicate column' error when the column already exists."""
    for ddl in ("ALTER TABLE videos ADD COLUMN comments TEXT",):
        try:
            conn.execute(ddl)
        except sqlite3.OperationalError:
            pass  # column already exists


init_db()


def require_api_key():
    key = request.headers.get("X-API-Key", "")
    if not API_KEY or key != API_KEY:
        return jsonify({"error": "unauthorized"}), 401
    return None


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def row_to_dict(row):
    d = dict(row)
    d["relevant_urls"] = [u for u in (d.get("relevant_urls") or "").split("\n") if u.strip()]
    d["tags"] = [t.strip() for t in (d.get("tags") or "").split(",") if t.strip()]
    return d


VIDEO_WRITABLE_FIELDS = (
    "video_id", "title", "channel", "published_at", "liked_at",
    "description", "summary", "transcript_summary", "tags",
    "relevant_urls", "thumbnail_url", "source", "pending_enrichment",
    "comments",
)


def extract_youtube_id(url_or_id: str) -> str:
    """Best-effort extraction of a YouTube video id from a URL or bare id."""
    s = url_or_id.strip()
    if "watch?v=" in s:
        return s.split("watch?v=")[1].split("&")[0]
    if "youtu.be/" in s:
        return s.split("youtu.be/")[1].split("?")[0]
    return s


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

@app.route("/")
def dashboard():
    q = request.args.get("q", "").strip()
    tag = request.args.get("tag", "").strip()
    sort = request.args.get("sort", "liked_desc")

    sql = "SELECT * FROM videos WHERE pending_enrichment = 0"
    params = []
    if q:
        sql += " AND (title LIKE ? OR summary LIKE ? OR transcript_summary LIKE ? OR tags LIKE ? OR comments LIKE ? OR channel LIKE ?)"
        like = f"%{q}%"
        params += [like, like, like, like, like, like]
    if tag:
        sql += " AND (',' || tags || ',') LIKE ?"
        params.append(f"%,{tag},%")

    order = {
        "liked_desc": "liked_at DESC",
        "liked_asc": "liked_at ASC",
        "published_desc": "published_at DESC",
        "title_asc": "title ASC",
    }.get(sort, "liked_at DESC")
    sql += f" ORDER BY {order}"

    db = get_db()
    rows = [row_to_dict(r) for r in db.execute(sql, params).fetchall()]

    total_count = db.execute(
        "SELECT COUNT(*) AS c FROM videos WHERE pending_enrichment = 0"
    ).fetchone()["c"]

    all_tags = set()
    for r in db.execute("SELECT tags FROM videos WHERE pending_enrichment = 0").fetchall():
        all_tags.update(t.strip() for t in (r["tags"] or "").split(",") if t.strip())

    return render_template(
        "index.html", videos=rows, q=q, tag=tag, sort=sort, all_tags=sorted(all_tags),
        total_count=total_count,
    )


@app.route("/videos/<int:video_row_id>/comment", methods=["POST"])
def save_comment(video_row_id):
    """Personal comment field -- always user-written, never touched by the
    LLM/cron. No API key: this is a public-facing form on the dashboard
    itself (same no-auth convention as the rest of this read/write page)."""
    comments = request.form.get("comments", "")[:1000]
    db = get_db()
    db.execute(
        "UPDATE videos SET comments = ?, updated_at = ? WHERE id = ?",
        (comments, now_iso(), video_row_id),
    )
    db.commit()
    return redirect(request.referrer or url_for("dashboard"))


@app.route("/videos/by-link", methods=["POST"])
def add_by_link():
    """Manual add: user pastes a YouTube URL for a video the LLM missed.
    Inserts a placeholder row; the enrichment cron fills it in later."""
    url = request.form.get("url", "").strip()
    video_id = extract_youtube_id(url)
    if not video_id:
        return redirect(url_for("dashboard"))

    db = get_db()
    existing = db.execute("SELECT id FROM videos WHERE video_id = ?", (video_id,)).fetchone()
    if not existing:
        db.execute(
            """INSERT INTO videos (video_id, title, source, pending_enrichment, created_at, updated_at)
               VALUES (?, ?, 'manual_link', 1, ?, ?)""",
            (video_id, "(a preencher)", now_iso(), now_iso()),
        )
        db.commit()
    return redirect(url_for("dashboard"))


# ---------------------------------------------------------------------------
# API (cron + manual correction)
# ---------------------------------------------------------------------------

@app.route("/api/videos", methods=["GET"])
def api_list_videos():
    db = get_db()
    rows = [row_to_dict(r) for r in db.execute("SELECT * FROM videos ORDER BY liked_at DESC").fetchall()]
    return jsonify(rows)


@app.route("/api/videos", methods=["POST"])
def api_upsert_video():
    auth_err = require_api_key()
    if auth_err:
        return auth_err

    payload = request.get_json(force=True, silent=True) or {}
    video_id = payload.get("video_id")
    if not video_id:
        return jsonify({"error": "video_id is required"}), 400

    if not payload.get("title"):
        return jsonify({"error": "title is required"}), 400

    data = {k: payload.get(k) for k in VIDEO_WRITABLE_FIELDS}
    if isinstance(data.get("tags"), list):
        data["tags"] = ",".join(data["tags"])
    if isinstance(data.get("relevant_urls"), list):
        data["relevant_urls"] = "\n".join(data["relevant_urls"])
    data["pending_enrichment"] = int(data.get("pending_enrichment") or 0)
    data["source"] = data.get("source") or "sync"

    db = get_db()
    existing = db.execute("SELECT id FROM videos WHERE video_id = ?", (video_id,)).fetchone()
    if existing:
        sets = ", ".join(f"{k} = ?" for k in VIDEO_WRITABLE_FIELDS if k != "video_id")
        values = [data[k] for k in VIDEO_WRITABLE_FIELDS if k != "video_id"]
        db.execute(
            f"UPDATE videos SET {sets}, updated_at = ? WHERE video_id = ?",
            values + [now_iso(), video_id],
        )
    else:
        cols = ", ".join(VIDEO_WRITABLE_FIELDS)
        placeholders = ", ".join(["?"] * len(VIDEO_WRITABLE_FIELDS))
        db.execute(
            f"INSERT INTO videos ({cols}, created_at, updated_at) VALUES ({placeholders}, ?, ?)",
            [data[k] for k in VIDEO_WRITABLE_FIELDS] + [now_iso(), now_iso()],
        )
    db.commit()
    return jsonify({"status": "ok", "video_id": video_id})


@app.route("/api/videos/pending_links", methods=["GET"])
def api_pending_links():
    """Videos added via 'add by link' still awaiting cron enrichment."""
    db = get_db()
    rows = db.execute(
        "SELECT id, video_id, created_at FROM videos WHERE pending_enrichment = 1"
    ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/videos/<int:video_row_id>", methods=["PATCH"])
def api_patch_video(video_row_id):
    auth_err = require_api_key()
    if auth_err:
        return auth_err

    payload = request.get_json(force=True, silent=True) or {}
    fields = [f for f in VIDEO_WRITABLE_FIELDS if f in payload and f != "video_id"]
    if not fields:
        return jsonify({"error": "no editable fields provided"}), 400

    values = []
    for f in fields:
        v = payload[f]
        if f == "tags" and isinstance(v, list):
            v = ",".join(v)
        if f == "relevant_urls" and isinstance(v, list):
            v = "\n".join(v)
        values.append(v)

    sets = ", ".join(f"{f} = ?" for f in fields)
    db = get_db()
    cur = db.execute(
        f"UPDATE videos SET {sets}, updated_at = ? WHERE id = ?",
        values + [now_iso(), video_row_id],
    )
    db.commit()
    if cur.rowcount == 0:
        return jsonify({"error": "not found"}), 404
    return jsonify({"status": "ok"})


@app.route("/api/videos/<int:video_row_id>", methods=["DELETE"])
def api_delete_video(video_row_id):
    """Remove a video the LLM classified as AI-related by mistake (false positive)."""
    auth_err = require_api_key()
    if auth_err:
        return auth_err

    db = get_db()
    cur = db.execute("DELETE FROM videos WHERE id = ?", (video_row_id,))
    db.commit()
    if cur.rowcount == 0:
        return jsonify({"error": "not found"}), 404
    return jsonify({"status": "ok"})


@app.route("/api/tags", methods=["GET"])
def api_tags():
    """Distinct tag vocabulary already in use, so the classifier cron can
    reuse existing tags for consistency instead of inventing new ones."""
    db = get_db()
    all_tags = set()
    for r in db.execute("SELECT tags FROM videos").fetchall():
        all_tags.update(t.strip() for t in (r["tags"] or "").split(",") if t.strip())
    return jsonify(sorted(all_tags))


@app.route("/api/sync/state", methods=["GET"])
def api_get_sync_state():
    db = get_db()
    row = db.execute("SELECT value FROM settings WHERE key = 'last_sync_at'").fetchone()
    return jsonify({"last_sync_at": row["value"] if row else None})


@app.route("/api/sync/state", methods=["POST"])
def api_set_sync_state():
    auth_err = require_api_key()
    if auth_err:
        return auth_err
    payload = request.get_json(force=True, silent=True) or {}
    last_sync_at = payload.get("last_sync_at")
    if not last_sync_at:
        return jsonify({"error": "last_sync_at is required"}), 400
    db = get_db()
    db.execute(
        "INSERT INTO settings (key, value) VALUES ('last_sync_at', ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (last_sync_at,),
    )
    db.commit()
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5050))
    app.run(host="127.0.0.1", port=port, debug=True)
