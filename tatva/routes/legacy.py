"""Compatibility routes for the existing Tatva prototype.

These routes intentionally keep the old URLs working while the content is
migrated into the canonical database and rebuilt as connected experiences.
"""
import json
import sqlite3

from flask import Blueprint, current_app, g, jsonify, render_template, request

from auth import get_csrf_token, login_required

legacy_bp = Blueprint("legacy", __name__)


def _connect(path):
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA busy_timeout = 10000")
    return connection


def get_heritage_db():
    if "_legacy_heritage_db" not in g:
        g._legacy_heritage_db = _connect(
            current_app.config["LEGACY_HERITAGE_DATABASE"]
        )
    return g._legacy_heritage_db


def close_legacy_connections(exception=None):
    for key in ("_legacy_heritage_db",):
        connection = g.pop(key, None)
        if connection is not None:
            connection.close()


@legacy_bp.get("/index")
def index():
    return render_template("homepage.html")


@legacy_bp.get("/knowledge")
def knowledge():
    return render_template("knowledge.html")


@legacy_bp.get("/map")
def historical_map():
    return render_template("newmap.html")


@legacy_bp.get("/timeline")
def timeline():
    return render_template("timeline.html")


@legacy_bp.get("/game")
@login_required
def game():
    return render_template("game.html", csrf_token=get_csrf_token())


@legacy_bp.get("/tourism")
def tourism():
    return render_template("tourism.html")


@legacy_bp.get("/ludogame")
def ludogame():
    return render_template("ludogame.html")


@legacy_bp.get("/dynasty")
def dynasty():
    return render_template("dynasty.html")


@legacy_bp.get("/ani")
def ani():
    return render_template("ani.html")


@legacy_bp.get("/api/text-json")
def get_text_json():
    json_path = current_app.root_path + "/data/texts.json"
    try:
        with open(json_path, "r", encoding="utf-8") as handle:
            return jsonify(json.load(handle))
    except FileNotFoundError:
        return jsonify({"error": "Text data is not available"}), 404


@legacy_bp.get("/api/sages")
def get_sages():
    search = request.args.get("search", "").strip()
    era = request.args.get("era", "").strip()
    contribution = request.args.get("contribution", "").strip()
    cursor = get_heritage_db().cursor()
    query = "SELECT * FROM sages WHERE 1=1"
    params = []

    if search:
        query += " AND (name LIKE ? OR biography LIKE ?)"
        like = f"%{search}%"
        params.extend([like, like])
    if era:
        query += " AND era = ?"
        params.append(era)
    if contribution:
        query += " AND contribution LIKE ?"
        params.append(f"%{contribution}%")

    rows = cursor.execute(query, params).fetchall()
    sages = []
    for row in rows:
        sage = dict(row)
        works = cursor.execute(
            "SELECT * FROM sage_works WHERE sage_id = ?", (row["id"],)
        ).fetchall()
        sage["works"] = [dict(work) for work in works]
        sages.append(sage)
    return jsonify(sages)


@legacy_bp.get("/api/sages/<int:sage_id>")
def get_sage_detail(sage_id):
    cursor = get_heritage_db().cursor()
    row = cursor.execute(
        "SELECT * FROM sages WHERE id = ?", (sage_id,)
    ).fetchone()
    if row is None:
        return jsonify({"error": "Sage not found"}), 404
    sage = dict(row)
    sage["works"] = [
        dict(work) for work in cursor.execute(
            "SELECT * FROM sage_works WHERE sage_id = ?", (sage_id,)
        ).fetchall()
    ]
    return jsonify(sage)


@legacy_bp.get("/api/timeline")
def get_timeline_data():
    cursor = get_heritage_db().cursor()
    periods = cursor.execute(
        "SELECT * FROM timeline_periods ORDER BY start_date"
    ).fetchall()
    result = []
    for row in periods:
        period = dict(row)
        events = cursor.execute(
            "SELECT * FROM timeline_events WHERE period_id = ?", (row["id"],)
        ).fetchall()
        period["key_events"] = [dict(event) for event in events]
        result.append(period)
    return jsonify(result)


@legacy_bp.get("/api/sanskrit-words")
def get_sanskrit_words():
    category = request.args.get("category", "").strip()
    cursor = get_heritage_db().cursor()
    if category:
        rows = cursor.execute(
            "SELECT * FROM sanskrit_words WHERE category = ?", (category,)
        ).fetchall()
    else:
        rows = cursor.execute("SELECT * FROM sanskrit_words").fetchall()
    return jsonify([dict(row) for row in rows])


@legacy_bp.get("/api/quiz")
def get_quiz_questions():
    category = request.args.get("category", "").strip()
    difficulty = request.args.get("difficulty", "").strip()
    try:
        limit = min(max(int(request.args.get("limit", 10)), 1), 50)
    except (TypeError, ValueError):
        return jsonify({"error": "limit must be an integer between 1 and 50"}), 400

    cursor = get_heritage_db().cursor()
    query = "SELECT * FROM quiz_questions WHERE 1=1"
    params = []
    if category:
        query += " AND category = ?"
        params.append(category)
    if difficulty:
        query += " AND difficulty = ?"
        params.append(difficulty)
    query += " ORDER BY RANDOM() LIMIT ?"
    params.append(limit)

    questions = []
    for row in cursor.execute(query, params).fetchall():
        question = dict(row)
        answers = cursor.execute(
            "SELECT * FROM quiz_answers WHERE question_id = ?", (row["id"],)
        ).fetchall()
        question["answers"] = [dict(answer) for answer in answers]
        questions.append(question)
    return jsonify(questions)


@legacy_bp.get("/api/knowledge-map")
def get_knowledge_map():
    rows = get_heritage_db().execute(
        "SELECT * FROM knowledge_map_hotspots"
    ).fetchall()
    return jsonify([dict(row) for row in rows])


def get_dynasty_db():
    return _connect(current_app.config["LEGACY_DYNASTY_DATABASE"])


@legacy_bp.get("/api/dynasties")
def get_dynasties():
    category = request.args.get("category", "mauryan")
    connection = get_dynasty_db()
    try:
        rows = connection.execute(
            "SELECT * FROM dynasties WHERE category = ?", (category,)
        ).fetchall()
        return jsonify([dict(row) for row in rows])
    finally:
        connection.close()


@legacy_bp.get("/api/rulers")
def get_rulers():
    dynasty_id = request.args.get("dynasty_id")
    connection = get_dynasty_db()
    try:
        if dynasty_id:
            rows = connection.execute(
                "SELECT * FROM rulers WHERE dynasty_id = ?", (dynasty_id,)
            ).fetchall()
        else:
            rows = connection.execute("SELECT * FROM rulers").fetchall()
        return jsonify([dict(row) for row in rows])
    finally:
        connection.close()


@legacy_bp.get("/api/contributions")
def get_contributions():
    dynasty_id = request.args.get("dynasty_id")
    category = request.args.get("category")
    connection = get_dynasty_db()
    try:
        query = "SELECT * FROM contributions WHERE 1=1"
        params = []
        if dynasty_id:
            query += " AND dynasty_id = ?"
            params.append(dynasty_id)
        if category:
            query += " AND category = ?"
            params.append(category)
        rows = connection.execute(query, params).fetchall()
        return jsonify([dict(row) for row in rows])
    finally:
        connection.close()


@legacy_bp.get("/api/dynasty/timeline")
def get_dynasty_timeline():
    dynasty_id = request.args.get("dynasty_id")
    event_type = request.args.get("event_type")
    connection = get_dynasty_db()
    try:
        query = """
            SELECT e.*, d.name AS dynasty_name
            FROM timeline_events AS e
            LEFT JOIN dynasties AS d ON e.dynasty_id = d.id
            WHERE 1=1
        """
        params = []
        if dynasty_id:
            query += " AND e.dynasty_id = ?"
            params.append(dynasty_id)
        if event_type:
            query += " AND e.event_type = ?"
            params.append(event_type)
        rows = connection.execute(query, params).fetchall()
        return jsonify([dict(row) for row in rows])
    finally:
        connection.close()


@legacy_bp.get("/api/flashcards")
def get_flashcards():
    dynasty_id = request.args.get("dynasty_id")
    random_only = request.args.get("random", "").lower() in {"1", "true", "yes"}
    connection = get_dynasty_db()
    try:
        query = """
            SELECT f.id, f.title, f.period, f.description,
                   f.key_contribution, d.name AS dynasty_name
            FROM flashcards AS f
            LEFT JOIN dynasties AS d ON f.dynasty_id = d.id
        """
        params = []
        if dynasty_id:
            query += " WHERE f.dynasty_id = ?"
            params.append(dynasty_id)
        query += " ORDER BY RANDOM()" if random_only else " ORDER BY f.id"
        if random_only:
            query += " LIMIT 1"
        rows = connection.execute(query, params).fetchall()
        cards = [dict(row) for row in rows]
        return jsonify(cards[0] if random_only and cards else cards)
    finally:
        connection.close()


@legacy_bp.get("/api/genealogy")
def get_genealogy():
    # The legacy schema currently has rulers but no verified relationship model.
    # Return an honest empty state rather than inventing family relationships.
    return jsonify({"rulers": [], "relationships": []})


def get_research_db():
    return _connect(current_app.config["LEGACY_RESEARCH_DATABASE"])


@legacy_bp.get("/research")
def research():
    search_query = request.args.get("search", "").strip()
    connection = get_research_db()
    try:
        if search_query:
            like_query = f"%{search_query}%"
            papers = connection.execute(
                """
                SELECT * FROM papers
                WHERE title LIKE ? OR authors LIKE ?
                   OR category LIKE ? OR abstract LIKE ?
                ORDER BY publication_date DESC
                """,
                (like_query, like_query, like_query, like_query),
            ).fetchall()
        else:
            papers = connection.execute(
                "SELECT * FROM papers ORDER BY publication_date DESC"
            ).fetchall()
        return render_template("research.html", papers=papers)
    finally:
        connection.close()


@legacy_bp.get("/api/papers")
def get_papers():
    connection = get_research_db()
    try:
        rows = connection.execute(
            "SELECT id, title, abstract FROM papers ORDER BY publication_date DESC"
        ).fetchall()
        return jsonify([dict(row) for row in rows])
    finally:
        connection.close()


@legacy_bp.get("/api/papers/<int:paper_id>")
def get_paper_details(paper_id):
    connection = get_research_db()
    try:
        row = connection.execute(
            "SELECT * FROM papers WHERE id = ?", (paper_id,)
        ).fetchone()
        if row is None:
            return jsonify({"error": "Paper not found"}), 404
        return jsonify(dict(row))
    finally:
        connection.close()
