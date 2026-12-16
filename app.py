
import json
import os
import re
import sqlite3
from markdown_report import build_markdown
from datetime import datetime, timezone
from flask import Flask, render_template, request, redirect, url_for, flash

from dotenv import load_dotenv
from flask import (
    Flask, abort, g, jsonify, redirect, render_template, request,
    send_file, url_for
)

load_dotenv()

from analyzer import AnalysisError, analyze_brief  # noqa: E402
from pdf_report import build_pdf  # noqa: E402


app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret")

DB_PATH = os.getenv(
    "DATABASE_PATH",
    os.path.join(app.instance_path, "briefready.db")
)

MIN_CHARS = 20
MAX_CHARS = 8000

SAMPLES = [
    {
        "label": "Food delivery site",
        "text": "I need a food delivery website. Customers should order food, restaurants should manage orders, and delivery people should deliver the food."
    },
    {
        "label": "Gym app",
        "text": "We run three gyms and want an app so members can book classes and see their progress. It should look modern and work on phones. We want it soon."
    },
    {
        "label": "Portfolio site",
        "text": "Build me a portfolio website for my photography business. It needs a gallery and a way for people to contact me."
    },
]


# ---------- database ----------

def ensure_db_directory():
    directory = os.path.dirname(DB_PATH)
    os.makedirs(directory or ".", exist_ok=True)


def get_db():
    if "db" not in g:
        ensure_db_directory()
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row

    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)

    if db is not None:
        db.close()



def init_db():
    ensure_db_directory()

    with sqlite3.connect(DB_PATH) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                request TEXT NOT NULL,
                result TEXT NOT NULL,
                checked TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL,
                signoff_status TEXT NOT NULL DEFAULT 'Pending',
                client_name TEXT DEFAULT '',
                client_comment TEXT DEFAULT ''
            )
        """)

        # Safely add columns to existing databases.
        columns = {
            row[1]
            for row in db.execute("PRAGMA table_info(analyses)")
        }

        if "signoff_status" not in columns:
            db.execute("""
                ALTER TABLE analyses
                ADD COLUMN signoff_status TEXT NOT NULL DEFAULT 'Pending'
            """)

        if "client_name" not in columns:
            db.execute("""
                ALTER TABLE analyses
                ADD COLUMN client_name TEXT DEFAULT ''
            """)

        if "client_comment" not in columns:
            db.execute("""
                ALTER TABLE analyses
                ADD COLUMN client_comment TEXT DEFAULT ''
            """)



def load_analysis(analysis_id):
    row = get_db().execute(
        "SELECT * FROM analyses WHERE id = ?",
        (analysis_id,)
    ).fetchone()

    if row is None:
        abort(404)

    return {
        "id": row["id"],
        "title": row["title"],
        "request": row["request"],
        "result": json.loads(row["result"]),
        "checked": json.loads(row["checked"]),
        "created_at": row["created_at"],
        "signoff_status": row["signoff_status"],
        "client_name": row["client_name"] or "",
        "client_comment": row["client_comment"] or ""
    }


@app.template_filter("pretty_date")
def pretty_date(iso):
    try:
        return datetime.fromisoformat(iso).strftime("%d %b %Y, %H:%M")
    except (ValueError, TypeError):
        return iso


# ---------- pages ----------

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/dashboard")
def dashboard():
    recent = get_db().execute(
        """
        SELECT id, title, created_at, result
        FROM analyses
        ORDER BY id DESC
        LIMIT 5
        """
    ).fetchall()

    recent = [
        {
            "id": r["id"],
            "title": r["title"],
            "created_at": r["created_at"],
            "score": json.loads(r["result"]).get("clarity_score", 0)
        }
        for r in recent
    ]

    return render_template(
        "dashboard.html",
        samples=SAMPLES,
        recent=recent,
        min_chars=MIN_CHARS,
        max_chars=MAX_CHARS
    )


@app.route("/history")
def history():
    rows = get_db().execute(
        """
        SELECT id, title, created_at, result
        FROM analyses
        ORDER BY id DESC
        """
    ).fetchall()

    items = [
        {
            "id": r["id"],
            "title": r["title"],
            "created_at": r["created_at"],
            "score": json.loads(r["result"]).get("clarity_score", 0)
        }
        for r in rows
    ]

    return render_template("history.html", items=items)


@app.route("/analysis/<int:analysis_id>")
def analysis_page(analysis_id):
    return render_template(
        "analysis.html",
        a=load_analysis(analysis_id)
    )

@app.route("/compare", methods=["GET", "POST"])
def compare_analyses():
    db = get_db()

    if request.method == "POST":
        first_id = request.form.get("first_id", type=int)
        second_id = request.form.get("second_id", type=int)

        if not first_id or not second_id or first_id == second_id:
            flash("Please select two different analyses.", "error")
            return redirect(url_for("compare_analyses"))

        first = db.execute(
            "SELECT id FROM analyses WHERE id = ?", (first_id,)
        ).fetchone()

        second = db.execute(
            "SELECT id FROM analyses WHERE id = ?", (second_id,)
        ).fetchone()

        if first is None or second is None:
            flash("One of the selected analyses was not found.", "error")
            return redirect(url_for("compare_analyses"))

        return redirect(url_for(
            "compare_analyses",
            first=first_id,
            second=second_id
        ))

    rows = db.execute(
        """
        SELECT id, title, created_at, result
        FROM analyses
        ORDER BY id DESC
        """
    ).fetchall()

    items = [
        {
            "id": row["id"],
            "title": row["title"],
            "created_at": row["created_at"],
            "score": json.loads(row["result"]).get("clarity_score", 0)
        }
        for row in rows
    ]

    first_id = request.args.get("first", type=int)
    second_id = request.args.get("second", type=int)

    first = load_analysis(first_id) if first_id else None
    second = load_analysis(second_id) if second_id else None

    return render_template(
        "compare.html",
        items=items,
        first=first,
        second=second
    )



@app.route("/analysis/<int:analysis_id>/pdf")
def analysis_pdf(analysis_id):
    a = load_analysis(analysis_id)

    slug = (
        re.sub(r"[^a-z0-9]+", "-", a["title"].lower()).strip("-")
        or "project"
    )

    return send_file(
        build_pdf(a),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"{slug}-brief.pdf"
    )
@app.route("/analysis/<int:analysis_id>/signoff", methods=["POST"])
def analysis_signoff(analysis_id):
    a = load_analysis(analysis_id)

    client_name = request.form.get("client_name", "").strip()
    client_comment = request.form.get("client_comment", "").strip()
    status = request.form.get("status", "").strip()

    if status not in ("Approved", "Changes requested"):
        abort(400)

    if not client_name or len(client_name) > 100:
        flash("Please enter a valid client name.", "error")
        return redirect(url_for("analysis_page", analysis_id=analysis_id))

    if len(client_comment) > 2000:
        flash("Comment is too long. Maximum 2000 characters.", "error")
        return redirect(url_for("analysis_page", analysis_id=analysis_id))

    db = get_db()
    db.execute(
        """
        UPDATE analyses
        SET signoff_status = ?, client_name = ?, client_comment = ?
        WHERE id = ?
        """,
        (status, client_name, client_comment, analysis_id)
    )
    db.commit()

    if status == "Approved":
        flash("Client approval recorded successfully!", "success")
    else:
        flash("Client change request recorded successfully!", "success")

    return redirect(url_for("analysis_page", analysis_id=analysis_id))


@app.route("/analysis/<int:analysis_id>/delete", methods=["POST"])
def analysis_delete(analysis_id):
    db = get_db()

    existing = db.execute(
        "SELECT id FROM analyses WHERE id = ?",
        (analysis_id,)
    ).fetchone()

    if existing is None:
        flash("Analysis not found.", "error")
        return redirect(url_for("history"))

    db.execute(
        "DELETE FROM analyses WHERE id = ?",
        (analysis_id,)
    )

    db.commit()

    flash("Analysis deleted successfully!", "success")

    return redirect(url_for("history"))


# ---------- API ----------

@app.route("/api/analyze", methods=["POST"])
def api_analyze():
    payload = request.get_json(silent=True) or {}

    text = (payload.get("request") or "").strip()

    if not isinstance(text, str):
        return jsonify(error="Please enter a valid project description."), 400

    if len(text) < MIN_CHARS:
        return jsonify(
            error=f"Describe the project in at least {MIN_CHARS} characters."
        ), 400

    if len(text) > MAX_CHARS:
        return jsonify(
            error=f"That request is too long. Keep it under {MAX_CHARS} characters."
        ), 400

    # Run AI analysis
    try:
        result = analyze_brief(text)

        # Prevent invalid or empty AI responses from being saved.
        if not isinstance(result, dict):
            raise AnalysisError(
                "The AI returned an invalid response. Please try again.",
                503
            )

        project_title = result.get("project_title")

        if not isinstance(project_title, str) or not project_title.strip():
            raise AnalysisError(
                "The AI could not generate a project title. Please try again.",
                503
            )

    except AnalysisError as exc:
        app.logger.warning("AI analysis failed: %s", exc)

        return jsonify(error=str(exc)), exc.status_code

    except Exception:
        app.logger.exception("Unexpected error during AI analysis")

        return jsonify(
            error="Something went wrong while analyzing your project. Please try again."
        ), 500

    # Save only successful analyses.
    try:
        db = get_db()

        cur = db.execute(
            """
            INSERT INTO analyses
            (title, request, result, checked, created_at)
            VALUES (?, ?, ?, '[]', ?)
            """,
            (
                project_title.strip(),
                text,
                json.dumps(result),
                datetime.now(timezone.utc).astimezone().isoformat(
                    timespec="seconds"
                )
            )
        )

        db.commit()

        return jsonify(
            id=cur.lastrowid,
            url=url_for(
                "analysis_page",
                analysis_id=cur.lastrowid
            )
        )

    except Exception:
        get_db().rollback()
        app.logger.exception("Could not save analysis")

        return jsonify(
            error="Your analysis was completed, but could not be saved. Please try again."
        ), 500


@app.route(
    "/api/analysis/<int:analysis_id>/checklist",
    methods=["POST"]
)
def api_checklist(analysis_id):
    a = load_analysis(analysis_id)

    payload = request.get_json(silent=True) or {}

    index = payload.get("index")
    done = bool(payload.get("done"))

    deliverables = a["result"].get("deliverables", [])

    if (
        not isinstance(index, int)
        or isinstance(index, bool)
        or not 0 <= index < len(deliverables)
    ):
        return jsonify(error="Unknown deliverable."), 400

    checked = set(a["checked"])

    if done:
        checked.add(index)
    else:
        checked.discard(index)

    db = get_db()

    db.execute(
        "UPDATE analyses SET checked = ? WHERE id = ?",
        (json.dumps(sorted(checked)), analysis_id)
    )

    db.commit()

    return jsonify(
        done=len(checked),
        total=len(deliverables)
    )
@app.route("/analysis/<int:analysis_id>/markdown")
def analysis_markdown(analysis_id):
    a = load_analysis(analysis_id)

    markdown = build_markdown(a)

    slug = (
        re.sub(r"[^a-z0-9]+", "-", a["title"].lower()).strip("-")
        or "project"
    )

    from io import BytesIO

    return send_file(
        BytesIO(markdown.encode("utf-8")),
        mimetype="text/markdown",
        as_attachment=True,
        download_name=f"{slug}-brief.md"
    )

# ---------- error handling ----------

@app.errorhandler(404)
def not_found(_e):
    return render_template("404.html"), 404


# ---------- application startup ----------

init_db()


if __name__ == "__main__":
    app.run(debug=True, port=5000)
