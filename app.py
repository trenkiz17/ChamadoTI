"""ChamadoTI — central local de atendimento."""

import csv
import io
import os
import secrets
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unicodedata import normalize

from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    send_file,
    session,
)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

ROOT = Path(__file__).resolve().parent
SLA = {"Crítica": 4, "Alta": 8, "Normal": 24, "Baixa": 48}
STATES = ("Aberto", "Em atendimento", "Aguardando", "Resolvido")
CATEGORIES = ("Hardware", "Redes", "Software", "Acesso", "Impressão", "Outros")
ROLES = ("Administrador", "Técnico", "Solicitante")
BRAZIL = timezone(timedelta(hours=-3))


def now():
    return int(time.time())


def db():
    if "conn" not in g:
        g.conn = sqlite3.connect(g.path, timeout=5)
        g.conn.row_factory = sqlite3.Row
        g.conn.execute("PRAGMA foreign_keys=ON")
    return g.conn


def query(sql, params=()):
    return db().execute(sql, params).fetchall()


def one(sql, params=()):
    return db().execute(sql, params).fetchone()


def field(key, limit=100, optional=False):
    value = request.form.get(key, "").strip()
    if (not optional and not value) or len(value) > limit:
        abort(400)
    return value


def choice(key, choices):
    value = field(key)
    if value not in choices:
        abort(400)
    return value


def folded(text):
    return normalize("NFKD", text.casefold()).encode("ascii", "ignore").decode()


def stamp(value):
    return datetime.fromtimestamp(value, BRAZIL).strftime("%d/%m/%Y %H:%M")


def hours(seconds):
    minutes = abs(seconds) // 60
    return f"{minutes // 60}h {minutes % 60:02}min"


def decorate(row):
    t = dict(row)
    t["due"] = t["opened"] + SLA[t["priority"]] * 3600
    delta = t["due"] - (t["closed"] or now())
    t["late"] = delta < 0
    if t["closed"]:
        t["clock"] = "Fora do prazo" if t["late"] else "No prazo"
    else:
        t["clock"] = ("Atraso de " if t["late"] else "Restam ") + hours(delta)
    return t


BASE = """SELECT t.*, u.name requester, a.name technician, x.code, x.model
          FROM tickets t JOIN users u ON u.id=t.owner
          LEFT JOIN users a ON a.id=t.agent LEFT JOIN assets x ON x.id=t.asset"""


def visible():
    where = "" if g.staff else " WHERE t.owner=?"
    args = () if g.staff else (g.user["id"],)
    return [decorate(row) for row in query(BASE + where + " ORDER BY t.id DESC", args)]


def ticket_by_id(tid):
    row = one(BASE + " WHERE t.id=?", (tid,))
    if not row or (not g.staff and row["owner"] != g.user["id"]):
        abort(404)
    return decorate(row)


def record(tid, message, private=False, attach=False):
    filename = data = None
    upload = request.files.get("file") if attach else None
    if upload:
        filename = secure_filename(upload.filename)
        data = upload.read()
        if (
            not filename.lower().endswith((".png", ".jpg", ".jpeg", ".txt"))
            or not 0 < len(data) <= 2**20
        ):
            abort(400, "Envie um PNG, JPG ou TXT de até 1 MB.")
    db().execute(
        "INSERT INTO events(ticket,author,message,created,private,filename,data) VALUES(?,?,?,?,?,?,?)",
        (tid, g.user["id"], message, now(), private, filename, data),
    )


def seed(admin):
    from demo import populate

    populate(db(), admin, now())


def create_app(folder=None):
    data = Path(folder or os.getenv("CHAMADOTI_HOME") or ROOT / "instance").resolve()
    data.mkdir(parents=True, exist_ok=True)
    key = data / "secret"
    if not key.exists():
        key.write_bytes(secrets.token_bytes(32))
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=key.read_bytes(),
        MAX_CONTENT_LENGTH=1200000,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        TRUSTED_HOSTS=["127.0.0.1", "localhost", "[::1]"],
    )
    path = data / "helpdesk.sqlite"
    with sqlite3.connect(path) as conn:
        conn.executescript((ROOT / "schema.sql").read_text(encoding="utf8"))
    conn.close()
    app.jinja_env.globals.update(
        sla=SLA, states=STATES, cats=CATEGORIES, roles=ROLES, stamp=stamp, hours=hours
    )

    @app.teardown_appcontext
    def close(error):
        if "conn" in g:
            g.conn.close()

    @app.after_request
    def headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        )
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.before_request
    def identify():
        if request.endpoint == "static":
            return
        g.path = path
        if "token" not in session:
            session["token"] = secrets.token_hex(24)
        if request.method == "POST" and request.form.get("csrf") != session["token"]:
            abort(400, "Sessão expirada. Recarregue a página.")
        g.user = one(
            "SELECT id,name,login,role FROM users WHERE id=?", (session.get("uid"),)
        )
        g.staff = bool(g.user and g.user["role"] in ROLES[:2])
        g.admin = bool(g.user and g.user["role"] == ROLES[0])
        if not g.user and request.endpoint != "login":
            return redirect("/entrar")

    def error_page(e):
        return render_template("error.html", error=e), e.code

    for code in (400, 403, 404, 409, 413):
        app.register_error_handler(code, error_page)

    def add_user(role):
        password = request.form.get("password", "")
        if not 10 <= len(password) <= 128:
            abort(400, "Escolha uma senha com 10 a 128 caracteres.")
        try:
            return (
                db()
                .execute(
                    "INSERT INTO users(name,login,password,role) VALUES(?,?,?,?)",
                    (
                        field("name", 60),
                        field("login", 50).lower(),
                        generate_password_hash(password),
                        role,
                    ),
                )
                .lastrowid
            )
        except sqlite3.IntegrityError:
            abort(409, "Esse usuário já existe.")

    @app.route("/entrar", methods=["GET", "POST"])
    def login():
        if g.user:
            return redirect("/")
        first = not one("SELECT id FROM users LIMIT 1")
        if request.method == "POST":
            if first:
                db().execute("BEGIN IMMEDIATE")
                if one("SELECT id FROM users LIMIT 1"):
                    abort(409)
                uid = add_user(ROLES[0])
                if request.form.get("demo"):
                    seed(uid)
                db().commit()
            else:
                user = one(
                    "SELECT * FROM users WHERE login=?", (field("login", 50).lower(),)
                )
                if not user or not check_password_hash(
                    user["password"], request.form.get("password", "")[:129]
                ):
                    flash("Usuário ou senha inválidos.")
                    return redirect("/entrar")
                uid = user["id"]
            session.clear()
            session["uid"] = uid
            return redirect("/")
        return render_template("login.html", first=first)

    @app.post("/sair")
    def logout():
        session.clear()
        return redirect("/entrar")

    @app.route("/equipe", methods=["GET", "POST"])
    def team():
        if not g.admin:
            abort(403)
        if request.method == "POST":
            add_user(choice("role", ROLES))
            db().commit()
            flash("Usuário criado.")
            return redirect("/equipe")
        return render_template(
            "team.html", people=query("SELECT name,login,role FROM users ORDER BY name")
        )

    @app.route("/conta", methods=["GET", "POST"])
    def profile():
        if request.method == "POST":
            hashed = one("SELECT password FROM users WHERE id=?", (g.user["id"],))[0]
            if not check_password_hash(hashed, request.form.get("old", "")):
                abort(403, "Senha atual incorreta.")
            password = request.form.get("password", "")
            if not 10 <= len(password) <= 128:
                abort(400)
            db().execute(
                "UPDATE users SET password=? WHERE id=?",
                (generate_password_hash(password), g.user["id"]),
            )
            db().commit()
            flash("Senha alterada.")
            return redirect("/conta")
        return render_template("account.html")

    @app.route("/equipamentos", methods=["GET", "POST"])
    def assets():
        if not g.staff:
            abort(403)
        if request.method == "POST":
            try:
                db().execute(
                    "INSERT INTO assets(code,model,location) VALUES(?,?,?)",
                    (field("code", 30), field("model"), field("location")),
                )
                db().commit()
            except sqlite3.IntegrityError:
                abort(409, "Patrimônio já cadastrado.")
            return redirect("/equipamentos")
        return render_template(
            "assets.html",
            assets=query("""SELECT x.*, count(t.id) qty FROM assets x
            LEFT JOIN tickets t ON x.id=t.asset GROUP BY x.id ORDER BY x.code"""),
        )

    @app.route("/base", methods=["GET", "POST"])
    def knowledge():
        if request.method == "POST":
            if not g.staff:
                abort(403)
            db().execute(
                "INSERT INTO articles(title,body) VALUES(?,?)",
                (field("title"), field("body", 5000)),
            )
            db().commit()
            return redirect("/base")
        term = folded(request.args.get("q", ""))
        return render_template(
            "base_articles.html",
            articles=[
                r
                for r in query("SELECT * FROM articles ORDER BY id DESC")
                if term in folded(r["title"] + " " + r["body"])
            ],
        )

    @app.route("/novo", methods=["GET", "POST"])
    def new():
        if request.method == "POST":
            asset = field("asset", 30, True)
            item = (
                one("SELECT id FROM assets WHERE code=?", (asset,)) if asset else None
            )
            if asset and not item:
                abort(
                    400,
                    "Patrimônio não encontrado. Confira o código ou deixe em branco.",
                )
            tid = (
                db()
                .execute(
                    """INSERT INTO tickets(title,body,category,priority,status,owner,asset,opened)
                               VALUES(?,?,?,?,?,?,?,?)""",
                    (
                        field("title", 120),
                        field("body", 5000),
                        choice("category", CATEGORIES),
                        choice("priority", SLA),
                        STATES[0],
                        g.user["id"],
                        item[0] if item else None,
                        now(),
                    ),
                )
                .lastrowid
            )
            record(tid, "Chamado aberto", attach=True)
            db().commit()
            return redirect(f"/chamados/{tid}")
        return render_template(
            "new.html", assets=query("SELECT code FROM assets") if g.staff else []
        )

    @app.route("/chamados/<int:tid>", methods=["GET", "POST"])
    def detail(tid):
        if request.method == "POST":
            db().execute("BEGIN IMMEDIATE")
        t = ticket_by_id(tid)
        if request.method == "POST":
            action = field("action")
            if action == "reply":
                private = bool(request.form.get("private"))
                if private and not g.staff:
                    abort(403)
                record(tid, field("message", 5000), private, True)
            elif (
                action == "rate"
                and t["owner"] == g.user["id"]
                and t["closed"]
                and not t["rating"]
            ):
                score = choice("score", list("12345"))
                db().execute("UPDATE tickets SET rating=? WHERE id=?", (score, tid))
                record(tid, f"Avaliação de {score}/5")
            elif action in ("manage", "reopen"):
                if request.form.get("version") != str(t["version"]):
                    abort(409, "O chamado mudou. Recarregue antes de editar.")
                if action == "reopen" and t["closed"]:
                    status, priority, agent = STATES[0], t["priority"], t["agent"]
                    note = "Reabertura · " + field("reason", 500)
                elif action == "manage" and g.staff and not t["closed"]:
                    status, priority = choice("status", STATES), choice("priority", SLA)
                    agent = field("agent", 15, True) or None
                    person = one(
                        "SELECT name FROM users WHERE id=? AND role IN (?,?)",
                        (agent, *ROLES[:2]),
                    )
                    if agent and not person:
                        abort(400)
                    if status != STATES[0] and not agent:
                        abort(
                            400, "Selecione um responsável para iniciar o atendimento."
                        )
                    note = field("note", 3000, status != STATES[-1])
                else:
                    abort(403)
                db().execute(
                    """UPDATE tickets SET status=?,priority=?,agent=?,closed=?,rating=NULL,
                              version=version+1 WHERE id=?""",
                    (
                        status,
                        priority,
                        agent,
                        now() if status == STATES[-1] else None,
                        tid,
                    ),
                )
                technician = ticket_by_id(tid)["technician"] or "Sem responsável"
                record(tid, f"{status} · {priority} · {technician}\n{note}".strip())
            else:
                abort(403)
            db().commit()
            return redirect(request.path)
        events = query(
            """SELECT e.id,e.message,e.created,e.private,e.filename,u.name FROM events e
                       JOIN users u ON e.author=u.id WHERE ticket=? AND (private=0 OR ?) ORDER BY e.id""",
            (tid, g.staff),
        )
        agents = (
            query("SELECT id,name FROM users WHERE role IN (?,?)", ROLES[:2])
            if g.staff
            else []
        )
        return render_template("detail.html", t=t, events=events, agents=agents)

    @app.get("/anexos/<int:eid>")
    def download(eid):
        row = one("SELECT * FROM events WHERE id=? AND filename IS NOT NULL", (eid,))
        if not row or (row["private"] and not g.staff):
            abort(404)
        ticket_by_id(row["ticket"])
        return send_file(
            io.BytesIO(row["data"]),
            mimetype="application/octet-stream",
            as_attachment=True,
            download_name=row["filename"],
        )

    @app.get("/")
    @app.get("/fila")
    @app.get("/quadro")
    @app.get("/relatorios")
    @app.get("/exportar")
    def dashboard():
        rows = visible()
        args = request.args
        for key in ("priority", "category", "status", "code"):
            if args.get(key):
                rows = [t for t in rows if t[key] == args[key]]
        if args.get("mine"):
            rows = [t for t in rows if t["agent"] == g.user["id"]]
        if args.get("late"):
            rows = [t for t in rows if t["late"] and not t["closed"]]
        if args.get("q"):
            term = folded(args["q"].strip())
            rows = [
                t
                for t in rows
                if term
                in folded(
                    " ".join(
                        str(t[k])
                        for k in (
                            "id",
                            "title",
                            "body",
                            "requester",
                            "technician",
                            "code",
                        )
                    )
                )
            ]
        if args.get("sort") == "due":
            rows.sort(key=lambda t: (bool(t["closed"]), t["due"]))
        if request.path == "/exportar":
            return export(rows)
        done = [t for t in rows if t["closed"]]
        rated = [t["rating"] for t in done if t["rating"]]
        duration = (
            hours(sum(t["closed"] - t["opened"] for t in done) // len(done))
            if done
            else "—"
        )
        return render_template(
            "dashboard.html",
            rows=rows,
            done=done,
            duration=duration,
            average=round(sum(rated) / len(rated), 1) if rated else "—",
            late=sum(t["late"] and not t["closed"] for t in rows),
            within=round(100 * sum(not t["late"] for t in done) / len(done))
            if done
            else None,
        )

    return app


def export(rows):
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";")
    writer.writerow(
        [
            "ID",
            "Título",
            "Categoria",
            "Prioridade",
            "Estado",
            "Responsável",
            "Patrimônio",
            "Abertura",
            "Prazo",
            "Conclusão",
            "Nota",
        ]
    )
    for t in rows:
        values = [
            t["id"],
            t["title"],
            t["category"],
            t["priority"],
            t["status"],
            t["technician"],
            t["code"],
            stamp(t["opened"]),
            stamp(t["due"]),
            stamp(t["closed"]) if t["closed"] else "",
            t["rating"],
        ]
        writer.writerow(
            [
                "'" + v
                if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@"))
                else v
                for v in values
            ]
        )
    return send_file(
        io.BytesIO(out.getvalue().encode("utf-8-sig")),
        mimetype="text/csv",
        download_name="chamados.csv",
        as_attachment=True,
    )


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000)
