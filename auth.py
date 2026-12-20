"""Secure, SQLite-backed authentication for Tatva.

Authentication uses opaque random session cookies. Only a SHA-256 digest of each
session token is stored in SQLite; passwords are stored using Werkzeug hashes.
A separate signed Flask session carries CSRF state for browser requests.
"""
from datetime import datetime, timedelta, timezone
from functools import wraps
import hashlib
import os
import re
import secrets
import sqlite3

from flask import (
    Blueprint, current_app, g, jsonify, redirect, render_template,
    request, session, url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

auth_bp = Blueprint("auth", __name__)

SESSION_LIFETIME_SECONDS = 12 * 60 * 60
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,30}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _utc_now():
    return datetime.now(timezone.utc)


def _get_db():
    db = getattr(g, "_auth_database", None)
    if db is None:
        db = sqlite3.connect(current_app.config["AUTH_DATABASE"], timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("PRAGMA busy_timeout = 10000")
        g._auth_database = db
    return db


def _token_digest(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def get_csrf_token():
    """Return the CSRF token for the current browser session."""
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_urlsafe(32)
    session.permanent = True
    return session["_csrf_token"]


def login_required(view):
    """Require a valid server-side login session for a page or API route."""
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if getattr(g, "current_user", None) is None:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required"}), 401
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped_view


def _render_auth(mode, error=None, status=200):
    return (
        render_template(
            "auth.html",
            mode=mode,
            error=error,
            csrf_token=get_csrf_token(),
            registered=request.args.get("registered") == "1",
        ),
        status,
    )


def _issue_auth_cookie(response, raw_token):
    response.set_cookie(
        current_app.config["AUTH_COOKIE_NAME"],
        raw_token,
        max_age=SESSION_LIFETIME_SECONDS,
        httponly=True,
        secure=current_app.config["AUTH_COOKIE_SECURE"],
        samesite="Lax",
        path="/",
    )
    return response


def _create_auth_session(user_id):
    raw_token = secrets.token_urlsafe(32)
    now = _utc_now()
    expires_at = now + timedelta(seconds=SESSION_LIFETIME_SECONDS)
    db = _get_db()
    db.execute(
        """
        INSERT INTO auth_sessions (token_hash, user_id, created_at, expires_at)
        VALUES (?, ?, ?, ?)
        """,
        (
            _token_digest(raw_token),
            user_id,
            now.isoformat(timespec="seconds"),
            expires_at.isoformat(timespec="seconds"),
        ),
    )
    db.execute(
        "DELETE FROM auth_sessions WHERE expires_at <= ?",
        (now.isoformat(timespec="seconds"),),
    )
    db.commit()
    return raw_token


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if getattr(g, "current_user", None) is not None:
        return redirect(url_for("game"))

    if request.method == "GET":
        return _render_auth("login")

    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    user = _get_db().execute(
        """
        SELECT id, username, password_hash
        FROM users
        WHERE username = ? COLLATE NOCASE
        """,
        (username,),
    ).fetchone()

    if user is None or not check_password_hash(user["password_hash"], password):
        return _render_auth("login", "The username or password is incorrect.", 401)

    # Rotate CSRF state after login to reduce session-fixation risk.
    session.clear()
    session["_csrf_token"] = secrets.token_urlsafe(32)
    session.permanent = True

    raw_token = _create_auth_session(user["id"])
    return _issue_auth_cookie(redirect(url_for("game")), raw_token)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if getattr(g, "current_user", None) is not None:
        return redirect(url_for("game"))

    if request.method == "GET":
        return _render_auth("register")

    username = request.form.get("username", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    if not USERNAME_RE.fullmatch(username):
        return _render_auth(
            "register",
            "Use 3–30 characters for the username: letters, numbers or underscores.",
            400,
        )

    if len(email) > 254 or not EMAIL_RE.fullmatch(email):
        return _render_auth("register", "Enter a valid email address.", 400)

    if len(password) < 8 or len(password) > 128:
        return _render_auth(
            "register",
            "Your password must be between 8 and 128 characters.",
            400,
        )

    db = _get_db()
    try:
        db.execute(
            """
            INSERT INTO users (username, email, password_hash, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                username,
                email,
                generate_password_hash(password),
                _utc_now().isoformat(timespec="seconds"),
            ),
        )
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        return _render_auth(
            "register",
            "That username or email address is already registered.",
            409,
        )

    return redirect(url_for("auth.login", registered="1"))


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    token_hash = getattr(g, "auth_token_hash", None)
    if token_hash:
        db = _get_db()
        db.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (token_hash,))
        db.commit()

    response = redirect(url_for("auth.login"))
    response.delete_cookie(
        current_app.config["AUTH_COOKIE_NAME"],
        path="/",
        secure=current_app.config["AUTH_COOKIE_SECURE"],
        httponly=True,
        samesite="Lax",
    )
    session.clear()
    return response


@auth_bp.route("/api/me", methods=["GET"])
@login_required
def current_user_api():
    return jsonify({
        "id": g.current_user["id"],
        "username": g.current_user["username"],
        "email": g.current_user["email"],
    })


@auth_bp.route("/api/me/badges", methods=["GET", "POST"])
@login_required
def user_badges_api():
    db = _get_db()

    if request.method == "GET":
        rows = db.execute(
            """
            SELECT badge_name, earned_at FROM user_badges
            WHERE user_id = ? ORDER BY earned_at ASC
            """,
            (g.current_user["id"],),
        ).fetchall()
        return jsonify({
            "badges": [
                {"name": row["badge_name"], "earned_at": row["earned_at"]}
                for row in rows
            ]
        })

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "A JSON object is required"}), 400
    badge_name = payload.get("badge")
    if not isinstance(badge_name, str):
        return jsonify({"error": "A badge name is required"}), 400

    badge_name = badge_name.strip()
    if not badge_name or len(badge_name) > 50:
        return jsonify({"error": "Badge names must be 1–50 characters"}), 400

    cursor = db.execute(
        """
        INSERT OR IGNORE INTO user_badges (user_id, badge_name, earned_at)
        VALUES (?, ?, ?)
        """,
        (
            g.current_user["id"],
            badge_name,
            _utc_now().isoformat(timespec="seconds"),
        ),
    )
    db.commit()
    return jsonify({
        "badge": badge_name,
        "created": cursor.rowcount == 1,
    }), (201 if cursor.rowcount == 1 else 200)


def _load_current_user():
    g.current_user = None
    g.auth_token_hash = None
    raw_token = request.cookies.get(current_app.config["AUTH_COOKIE_NAME"])
    if not raw_token:
        return

    token_hash = _token_digest(raw_token)
    now = _utc_now().isoformat(timespec="seconds")
    user = _get_db().execute(
        """
        SELECT u.id, u.username, u.email
        FROM auth_sessions AS s
        JOIN users AS u ON u.id = s.user_id
        WHERE s.token_hash = ? AND s.expires_at > ?
        """,
        (token_hash, now),
    ).fetchone()

    if user is not None:
        g.current_user = user
        g.auth_token_hash = token_hash


def _protect_unsafe_requests():
    if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
        return None

    expected = session.get("_csrf_token")
    supplied = request.form.get("csrf_token") or request.headers.get("X-CSRFToken")
    if not expected or not supplied or not secrets.compare_digest(expected, supplied):
        return jsonify({"error": "CSRF validation failed"}), 400
    return None


def _close_auth_db(exception=None):
    db = getattr(g, "_auth_database", None)
    if db is not None:
        db.close()


def _initialize_auth_db(database_path):
    os.makedirs(os.path.dirname(os.path.abspath(database_path)), exist_ok=True)
    db = sqlite3.connect(database_path)
    try:
        db.execute("PRAGMA foreign_keys = ON")
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS auth_sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_auth_sessions_user_id
                ON auth_sessions(user_id);
            CREATE INDEX IF NOT EXISTS idx_auth_sessions_expires_at
                ON auth_sessions(expires_at);

            CREATE TABLE IF NOT EXISTS user_badges (
                user_id INTEGER NOT NULL,
                badge_name TEXT NOT NULL,
                earned_at TEXT NOT NULL,
                PRIMARY KEY (user_id, badge_name),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );
            """
        )
        db.commit()
    finally:
        db.close()


def register_auth(app):
    """Configure authentication, initialize its database and register routes."""
    app.config.setdefault(
        "AUTH_DATABASE",
        os.environ.get("TATVA_AUTH_DATABASE")
        or os.path.join(app.instance_path, "tatva_auth.sqlite3"),
    )
    app.config.setdefault("AUTH_COOKIE_NAME", "tatva_session")

    secure_cookie = os.environ.get("TATVA_COOKIE_SECURE", "false").lower()
    app.config.setdefault(
        "AUTH_COOKIE_SECURE",
        secure_cookie in {"1", "true", "yes", "on"},
    )

    if not app.config.get("SECRET_KEY"):
        configured_secret = os.environ.get("TATVA_SECRET_KEY")
        if configured_secret:
            app.config["SECRET_KEY"] = configured_secret
        else:
            app.config["SECRET_KEY"] = secrets.token_hex(32)
            app.logger.warning(
                "TATVA_SECRET_KEY is not set; using a temporary secret. "
                "Configure TATVA_SECRET_KEY for stable deployments."
            )

    app.config.setdefault("SESSION_COOKIE_NAME", "tatva_csrf")
    app.config.setdefault("SESSION_COOKIE_HTTPONLY", True)
    app.config.setdefault("SESSION_COOKIE_SECURE", app.config["AUTH_COOKIE_SECURE"])
    app.config.setdefault("SESSION_COOKIE_SAMESITE", "Lax")
    app.config.setdefault("PERMANENT_SESSION_LIFETIME", timedelta(hours=2))

    _initialize_auth_db(app.config["AUTH_DATABASE"])
    app.before_request(_load_current_user)
    app.before_request(_protect_unsafe_requests)
    app.teardown_appcontext(_close_auth_db)
    app.register_blueprint(auth_bp)
