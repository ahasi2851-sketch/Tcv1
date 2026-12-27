import os, json, time, hmac, sqlite3, subprocess, signal, threading, secrets
from pathlib import Path
# Load simple KEY=VALUE settings from local .env if present (environment wins).
_env_file = Path(__file__).resolve().parent / ".env"
if _env_file.exists():
    for _line in _env_file.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _v = _line.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip().strip("\"'"))
from functools import wraps
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, abort
from werkzeug.security import generate_password_hash, check_password_hash

BASE = Path(__file__).resolve().parent
DB_PATH = BASE / "dashboard.sqlite3"
CONTROL_PATH = BASE / "bot_control.json"
LOG_PATH = BASE / "bot.log"
PID_PATH = BASE / "bot.pid"
DEFAULTS = {"bot_enabled": True, "messages_enabled": True, "emote_enabled": False, "emote_commands_enabled": True, "music_enabled": True, "voice_enabled": True, "welcome_enabled": True}
COMMANDS = ['/5', '/add', '/ai', '/alltitles', '/animation', '/asif', '/b', '/ban', '/c', '/check', '/dare', '/e', '/evo', '/evos', '/exit', '/fast', '/gali', '/gh', '/hi', '/info', '/join', '/joke', '/later', '/leave', '/love', '/luck', '/menu', '/mg', '/mimic', '/mimic_off', '/mimic_on', '/msg', '/p', '/play', '/praisa', '/quiz', '/record', '/reject', '/reject_stop', '/remove', '/roll', '/rt', '/s1', '/s2', '/s3', '/s4', '/s5', '/sadlater', '/say', '/sc', '/sevos', '/spm', '/status', '/sticker', '/stop', '/stop_voice', '/stopsong', '/stopvoice', '/stp', '/title', '/truth', '/voice_off', '/voice_on', '/vol', '/weather', '/wyr', '/zodiac']
for _command in COMMANDS:
    DEFAULTS["command_" + _command.lstrip("/")] = True
app = Flask(__name__)
app.secret_key = os.environ.get("APP_SECRET", "")
if len(app.secret_key) < 32:
    raise RuntimeError("APP_SECRET must be set to a random value of at least 32 characters. See .env.example")
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1", PERMANENT_SESSION_LIFETIME=60*60*12)
ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
ADMIN_QUICK_KEY = os.environ.get("ADMIN_QUICK_KEY", "")
ADMIN_PANEL_PATH = os.environ.get("ADMIN_PANEL_PATH", "owner-console-change-this-path").strip("/")
if len(ADMIN_PASSWORD) < 12:
    raise RuntimeError("Set ADMIN_PASSWORD in environment (minimum 12 characters).")
if ADMIN_QUICK_KEY and len(ADMIN_QUICK_KEY) < 16:
    raise RuntimeError("ADMIN_QUICK_KEY must be at least 16 characters, or leave it blank.")
if not ADMIN_PANEL_PATH or len(ADMIN_PANEL_PATH) < 20 or "/" in ADMIN_PANEL_PATH:
    raise RuntimeError("Set ADMIN_PANEL_PATH to a private path of at least 20 characters without slashes.")

bot_process = None
process_lock = threading.Lock()


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as c:
        c.execute('''CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL)''')
    if not CONTROL_PATH.exists():
        CONTROL_PATH.write_text(json.dumps(DEFAULTS, indent=2), encoding="utf-8")


def controls():
    try:
        data = json.loads(CONTROL_PATH.read_text(encoding="utf-8"))
        return {**DEFAULTS, **{k: bool(data.get(k, v)) for k, v in DEFAULTS.items()}}
    except Exception:
        return DEFAULTS.copy()


def save_controls(data):
    clean = {k: bool(data.get(k, v)) for k, v in DEFAULTS.items()}
    tmp = CONTROL_PATH.with_suffix('.tmp')
    tmp.write_text(json.dumps(clean, indent=2), encoding="utf-8")
    tmp.replace(CONTROL_PATH)
    return clean


def is_bot_running():
    global bot_process
    with process_lock:
        if bot_process and bot_process.poll() is None:
            return True
        try:
            pid = int(PID_PATH.read_text().strip())
            os.kill(pid, 0)
            # Ensure the PID is still our Python bot process, not a recycled PID.
            cmdline = Path(f"/proc/{pid}/cmdline").read_bytes().decode(errors="ignore")
            return "main.py" in cmdline
        except Exception:
            return False


def login_required(fn):
    @wraps(fn)
    def wrapped(*a, **kw):
        if not session.get("user"):
            return redirect(url_for("login"))
        return fn(*a, **kw)
    return wrapped


def admin_required(fn):
    @wraps(fn)
    def wrapped(*a, **kw):
        if session.get("role") != "admin":
            abort(403)
        return fn(*a, **kw)
    return wrapped


def csrf_required(fn):
    @wraps(fn)
    def wrapped(*a, **kw):
        token = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token")
        if not token or not hmac.compare_digest(str(token), str(session.get("csrf", ""))):
            abort(400, "Invalid request token")
        return fn(*a, **kw)
    return wrapped


@app.context_processor
def inject_globals():
    return {"csrf_token": session.get("csrf", "")}

@app.get("/")
def home():
    if session.get("role") == "admin":
        return redirect(url_for("admin_panel"))
    if session.get("user"):
        return render_template("user.html", username=session["user"], running=is_bot_running())
    return render_template("landing.html")

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if not (3 <= len(username) <= 24) or not username.replace('_','').isalnum():
            flash("Username ৩–২৪ অক্ষরের হতে হবে (ইংরেজি অক্ষর, সংখ্যা, underscore)।", "error")
        elif len(password) < 10:
            flash("Password কমপক্ষে ১০ অক্ষরের দিন।", "error")
        else:
            try:
                with db() as c:
                    c.execute("INSERT INTO users(username,password_hash,created_at) VALUES(?,?,?)", (username, generate_password_hash(password), datetime.utcnow().isoformat()))
                flash("Account তৈরি হয়েছে। এখন Login করুন।", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("এই Username আগে থেকেই আছে।", "error")
    return render_template("auth.html", mode="signup")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        # Admin sign-in is separate; public signup can never create an admin.
        # Optional private quick key permits password-only admin entry; it is read
        # from the server's .env and must never be shipped in a public ZIP.
        quick_key_ok = bool(ADMIN_QUICK_KEY) and hmac.compare_digest(password, ADMIN_QUICK_KEY)
        regular_admin_ok = hmac.compare_digest(username, ADMIN_USERNAME) and hmac.compare_digest(password, ADMIN_PASSWORD)
        if quick_key_ok or regular_admin_ok:
            session.clear(); session["user"] = ADMIN_USERNAME; session["role"] = "admin"; session["csrf"] = secrets.token_urlsafe(32); session.permanent = True
            return redirect(url_for("admin_panel"))
        with db() as c:
            user = c.execute("SELECT * FROM users WHERE username=? AND active=1", (username,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear(); session["user"] = user["username"]; session["role"] = "user"; session["csrf"] = secrets.token_urlsafe(32); session.permanent = True
            return redirect(url_for("home"))
        flash("Login তথ্য সঠিক নয় অথবা অ্যাকাউন্ট বন্ধ।", "error")
    return render_template("auth.html", mode="login")

@app.post("/logout")
@csrf_required
def logout():
    session.clear()
    return redirect(url_for("home"))

@login_required
@admin_required
def admin_panel():
    with db() as c:
        users = c.execute("SELECT id,username,active,created_at FROM users ORDER BY id DESC LIMIT 100").fetchall()
    return render_template("admin.html", controls=controls(), running=is_bot_running(), users=users)

app.add_url_rule("/" + ADMIN_PANEL_PATH, endpoint="admin_panel", view_func=admin_panel, methods=["GET"])

@app.get("/api/status")
@login_required
def api_status():
    return jsonify({"running": is_bot_running(), "controls": controls(), "role": session.get("role")})

@app.post("/api/controls")
@login_required
@admin_required
@csrf_required
def api_controls():
    data = request.get_json(silent=True) or {}
    current = controls()
    if "key" not in data or data["key"] not in DEFAULTS or not isinstance(data.get("value"), bool):
        return jsonify(error="Invalid setting"), 400
    current[data["key"]] = data["value"]
    return jsonify(controls=save_controls(current))

@app.post("/api/bot/<action>")
@login_required
@admin_required
@csrf_required
def api_bot(action):
    global bot_process
    if action not in ("start", "stop", "restart"):
        return jsonify(error="Unknown action"), 404
    with process_lock:
        if action in ("stop", "restart"):
            pid = None
            try: pid = int(PID_PATH.read_text().strip())
            except Exception: pass
            if bot_process and bot_process.poll() is None:
                bot_process.terminate()
                try: bot_process.wait(timeout=8)
                except subprocess.TimeoutExpired: bot_process.kill()
            elif pid:
                try:
                    cmdline = Path(f"/proc/{pid}/cmdline").read_bytes().decode(errors="ignore")
                    if "main.py" in cmdline:
                        os.kill(pid, signal.SIGTERM)
                except Exception: pass
            bot_process = None
            try: PID_PATH.unlink()
            except FileNotFoundError: pass
        if action in ("start", "restart"):
            if not (BASE / "main.py").exists():
                return jsonify(error="main.py not found"), 500
            log = open(LOG_PATH, "a", encoding="utf-8", buffering=1)
            bot_process = subprocess.Popen([os.environ.get("PYTHON", "python"), "-u", "main.py"], cwd=BASE, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            PID_PATH.write_text(str(bot_process.pid), encoding="utf-8")
    return jsonify(ok=True, running=is_bot_running())

@app.get("/api/logs")
@login_required
@admin_required
def api_logs():
    try: lines = LOG_PATH.read_text(encoding="utf-8", errors="replace").splitlines()[-120:]
    except Exception: lines = []
    return jsonify(lines=lines)

@app.post("/admin/users/<int:user_id>/toggle")
@login_required
@admin_required
@csrf_required
def toggle_user(user_id):
    with db() as c:
        row = c.execute("SELECT active FROM users WHERE id=?", (user_id,)).fetchone()
        if row is None: abort(404)
        c.execute("UPDATE users SET active=? WHERE id=?", (0 if row["active"] else 1, user_id))
    return redirect(url_for("admin_panel"))

@app.errorhandler(403)
def forbidden(_):
    return render_template("error.html", code=403, message="এই প্যানেল শুধু Admin-এর জন্য।"), 403

init_db()

if __name__ == "__main__":
    # Local testing only. For public deployment use a production WSGI server + HTTPS.
    app.run(host=os.environ.get("HOST", "0.0.0.0"), port=int(os.environ.get("PORT", "5000")), debug=False)
