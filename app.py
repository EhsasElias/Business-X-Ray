import contextlib
import hashlib
import hmac
import io
import json
import os
import secrets
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pyotp
from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Request,
    Response,
    UploadFile,
)
from fastapi.staticfiles import StaticFiles
from openpyxl import Workbook

import review
import guided
import sources

DB = os.getenv("XR_DB", "data/xray.sqlite")
pool = ThreadPoolExecutor(2)
gate = threading.BoundedSemaphore(6)


@contextlib.contextmanager
def db():
    conn = sqlite3.connect(DB, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init():
    os.makedirs(os.path.dirname(os.path.abspath(DB)), exist_ok=True)
    with db() as c:
        c.executescript("""
        create table if not exists members(name text primary key, salt text, password text, org text, role text, otp text, recovery text);
        create table if not exists sessions(token text primary key,name text,expires int);
        create table if not exists invites(token text primary key,org text,role text,expires int);
        create table if not exists jobs(id integer primary key,org text,kind text,label text,created int,status text,stage int,coverage text,model text);
        create table if not exists issues(id integer primary key,org text,job int,detail text,state text default 'open',owner text default '',due text default '',version int default 0);
        create table if not exists evidence(id integer primary key,org text,issue int,filename text,content blob);
        create table if not exists events(id integer primary key,org text,actor text,created int,action text,job int,issue int,note text);
        update jobs set status='failed' where status='running';
        """)


init()
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


def require(cond, msg="Invalid input", code=400):
    if not cond:
        raise HTTPException(code, msg)


def now():
    return int(time.time())


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def password(s, salt):
    return hashlib.scrypt(
        s.encode(), salt=salt.encode(), n=16384, r=8, p=2, maxmem=67108864
    ).hex()


def log(c, u, action, job=0, issue=0, note=""):
    c.execute(
        "insert into events(org,actor,created,action,job,issue,note) values(?,?,?,?,?,?,?)",
        (u["org"], u["name"], now(), action, job, issue, note),
    )


@app.middleware("http")
async def guard(req: Request, call_next):
    if req.method != "GET" and req.headers.get("x-xray") != "1":
        return Response(status_code=403)
    if req.method == "POST" and not req.headers.get("content-length", "").isdigit():
        return Response(status_code=411)
    if int(req.headers.get("content-length", "0") or 0) > 12000000:
        return Response(status_code=413)
    r = await call_next(req)
    r.headers["Cache-Control"] = "no-store"
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"
    )
    return r


def user(req: Request):
    with db() as c:
        u = c.execute(
            "select m.name,org,role,otp from sessions s join members m on s.name=m.name where token=? and expires>?",
            (digest(req.cookies.get("xr", "")), now()),
        ).fetchone()
        require(u, "Login required", 401)
        return dict(u)


def editor(u=Depends(user)):
    require(u["role"] != "viewer", "Read only", 403)
    return u


attempts = {}
lock = threading.Lock()


def limit(key, n, period):
    with lock:
        recent = [t for t in attempts.get(key, []) if t > now() - period]
        require(len(recent) < n, "Try later", 429)
        attempts[key] = recent + [now()]


@app.post("/api/auth/{mode}")
def auth(mode: str, p: dict, req: Request, res: Response):
    limit(("auth", req.client.host), 25, 300)
    name = str(p.get("name", "")).strip().lower()
    pwd = str(p.get("password", ""))
    require(2 <= len(name) <= 64 and 10 <= len(pwd) <= 200)
    recovery = ""
    with db() as c:
        c.execute("begin immediate")
        member = c.execute("select * from members where name=?", (name,)).fetchone()
        if mode == "register":
            require(not member, "Name taken", 409)
            org = str(p.get("company", "")).strip()
            role = "admin"
            if p.get("invite"):
                row = c.execute(
                    "delete from invites where token=? and expires>? returning *",
                    (digest(p["invite"]), now()),
                ).fetchone()
                require(row, "Invalid invitation")
                role, org = row["role"], row["org"]
            else:
                require(
                    1 <= len(org) <= 80
                    and not c.execute(
                        "select 1 from members where org=?", (org,)
                    ).fetchone(),
                    "Choose a unique workspace",
                )
                if os.getenv("XR_SIGNUP_KEY"):
                    require(
                        hmac.compare_digest(
                            str(p.get("key", "")).encode(),
                            os.environ["XR_SIGNUP_KEY"].encode(),
                        ),
                        "Registration closed",
                        403,
                    )
            salt = secrets.token_hex(16)
            recovery = secrets.token_urlsafe(24)
            c.execute(
                "insert into members values(?,?,?,?,?,?,?)",
                (name, salt, password(pwd, salt), org, role, "", digest(recovery)),
            )
        elif mode == "reset":
            require(
                member
                and hmac.compare_digest(member["recovery"], digest(p.get("code", ""))),
                "Invalid recovery code",
                403,
            )
            salt = secrets.token_hex(16)
            recovery = secrets.token_urlsafe(24)
            c.execute(
                "update members set salt=?,password=?,otp=?,recovery=? where name=?",
                (salt, password(pwd, salt), "", digest(recovery), name),
            )
            c.execute("delete from sessions where name=?", (name,))
        else:
            require(
                mode == "login"
                and member
                and hmac.compare_digest(
                    member["password"], password(pwd, member["salt"])
                )
                and (
                    not member["otp"]
                    or pyotp.TOTP(member["otp"]).verify(p.get("code", ""))
                ),
                "Check login and OTP",
                403,
            )
        token = secrets.token_urlsafe(36)
        c.execute("delete from sessions where expires<=?", (now(),))
        c.execute(
            "insert into sessions values(?,?,?)", (digest(token), name, now() + 43200)
        )
        res.set_cookie(
            "xr",
            token,
            httponly=True,
            samesite="strict",
            secure=req.url.scheme == "https",
            max_age=43200,
        )
    return {"recovery": recovery}


@app.post("/api/logout")
def logout(req: Request, res: Response):
    guided.command(digest(req.cookies.get("xr", "")), "close")
    with db() as c:
        c.execute(
            "delete from sessions where token=?", (digest(req.cookies.get("xr", "")),)
        )
    res.delete_cookie("xr")


@app.post("/api/otp")
def otp(p: dict, u=Depends(user)):
    require(not u["otp"])
    if not p.get("secret"):
        return {"secret": pyotp.random_base32()}
    secret = p["secret"]
    require(
        sources.re.fullmatch("[A-Z2-7]{32}", secret)
        and pyotp.TOTP(secret).verify(p.get("code", ""))
    )
    with db() as c:
        c.execute(
            'update members set otp=? where name=? and otp=""', (secret, u["name"])
        )


@app.post("/api/invite")
def invite(p: dict, u=Depends(user)):
    require(u["role"] == "admin", "Admin required", 403)
    require(p["role"] in ["editor", "viewer"])
    token = secrets.token_urlsafe(18)
    with db() as c:
        c.execute(
            "insert into invites values(?,?,?,?)",
            (digest(token), u["org"], p["role"], now() + 86400),
        )
        log(c, u, "invite", note=p["role"])
    return {"token": token}


def findings(c, u):
    return [
        dict(**r, **json.loads(r["detail"]))
        for r in c.execute(
            "select * from issues where org=? order by job desc,id", (u["org"],)
        )
    ]


@app.get("/api/state")
def state(u=Depends(user)):
    with db() as c:

        def rows(q):
            return [dict(r) for r in c.execute(q, (u["org"],))]

        return dict(
            **{**u, "otp": bool(u["otp"])},
            guided=u["name"] == os.getenv("XR_GUIDED_USER"),
            ai=bool(os.getenv("OPENAI_API_KEY")),
            model=review.MODEL,
            members=rows("select name,role from members where org=?"),
            jobs=rows("select * from jobs where org=? order by id desc"),
            issues=findings(c, u),
            attachments=rows("select id,filename,issue from evidence where org=?"),
            events=rows("select * from events where org=? order by id desc"),
        )


@app.post("/api/guided/{action}")
def guided_action(action: str, req: Request, p: dict, u=Depends(editor)):
    require(
        req.client.host in ("127.0.0.1", "::1")
        and req.url.hostname in ("localhost", "127.0.0.1", "::1")
        and u["name"] == os.getenv("XR_GUIDED_USER"),
        "Local operator only",
        403,
    )
    require(action in ("open", "capture", "close"))
    target = str(p.get("target", "")).strip()
    if action == "open":
        require(0 < len(target) <= 500)
        limit(("browser", u["name"]), 8, 300)
    return guided.command(digest(req.cookies["xr"]), action, target)


@app.post("/api/preview")
def preview(
    kind: str = Form(),
    target: str = Form(""),
    focus: str = Form(""),
    files: list[UploadFile] = File(default=[]),
    u=Depends(editor),
):
    limit(("preview", u["org"]), 20, 300)
    require(
        len(files) <= 40
        and sum(f.size or 0 for f in files) <= 10000000
        and len(target) <= 500
    )
    try:
        return sources.snapshot(
            kind,
            target.strip(),
            [(f.filename, f.file.read()) for f in files],
            focus[:120],
        )
    except Exception:
        raise HTTPException(422, "Unable to read source")


def run(j, u, docs, goal, lang):
    def tick():
        with db() as c:
            c.execute("update jobs set stage=stage+1 where id=?", (j,))

    try:
        issues = review.review(docs, goal, lang, tick)
        with db() as c:
            for i in issues:
                c.execute(
                    "insert into issues(org,job,detail) values(?,?,?)",
                    (u["org"], j, json.dumps(i)),
                )
            c.execute('update jobs set status="done" where id=?', (j,))
            log(c, u, "done", j, note=str(len(issues)))
    except Exception as e:
        with db() as c:
            c.execute('update jobs set status="failed" where id=?', (j,))
            log(c, u, "failed", j, note=review.failure_code(e))
    finally:
        gate.release()


@app.post("/api/scan")
def scan(p: dict, u=Depends(editor)):
    require(os.getenv("OPENAI_API_KEY"), "AI unavailable", 503)
    docs = p.get("docs", [])
    require(
        p.get("consent") is True
        and p["kind"] in ("web", "repo", "project", "mixed")
        and 0 < len(docs) <= 16
    )
    docs = [
        dict(path=str(d["path"])[:500], text=sources.redact(d["text"]))
        for d in docs
        if d["text"].strip()
    ]
    require(
        docs
        and sum(len(d["text"]) for d in docs) <= sources.MAX
        and 0 < len(p["label"].strip()) <= 200
    )
    limit(("scan", u["org"]), 12, 3600)
    require(gate.acquire(False), "Queue full", 429)
    try:
        with db() as c:
            coverage = json.dumps(
                dict(
                    files=[d["path"] for d in docs],
                    chars=sum(len(d["text"]) for d in docs),
                    ref=str(p.get("revision", ""))[:700],
                    eligible=int(p.get("eligible", len(docs))),
                    partial=bool(p.get("partial")),
                )
            )
            j = c.execute(
                'insert into jobs(org,kind,label,created,status,stage,coverage,model) values(?,?,?,?,"running",0,?,?)',
                (u["org"], p["kind"], p["label"], now(), coverage, review.MODEL),
            ).lastrowid
            log(c, u, "started", j)
        pool.submit(run, j, u, docs, str(p.get("goal", ""))[:1500], p.get("lang"))
        return {"id": j}
    except Exception:
        gate.release()
        raise


@app.post("/api/issues/{i}")
def update(i: int, p: dict, u=Depends(editor)):
    state, owner, due, note = (
        str(p.get(k, "")).strip() for k in ("state", "owner", "due", "note")
    )
    require(state in ("open", "progress", "testing", "verified") and len(note) <= 3000)
    if due:
        try:
            date.fromisoformat(due)
        except ValueError:
            raise HTTPException(400)
    with db() as c:
        c.execute("begin immediate")
        r = c.execute(
            "select * from issues where id=? and org=?", (i, u["org"])
        ).fetchone()
        require(r, "Not found", 404)
        require(
            not owner
            or c.execute(
                "select 1 from members where name=? and org=?", (owner, u["org"])
            ).fetchone()
        )
        require(r["version"] == p["version"], "Refresh first", 409)
        if state == "verified" and r["state"] != "verified":
            require(r["state"] == "testing" and note, "Record verification first")
        c.execute(
            "update issues set state=?,owner=?,due=?,version=version+1 where id=?",
            (state, owner, due, i),
        )
        log(c, u, state, r["job"], i, " · ".join(filter(None, [owner, due, note])))


@app.post("/api/attach/{i}")
def attach(i: int, file: UploadFile = File(), u=Depends(editor)):
    limit(("attach", u["org"]), 30, 3600)
    require(
        len(file.filename) <= 160
        and file.size
        and file.size <= 2000000
        and file.filename.lower().endswith((".txt", ".png", ".pdf", ".jpg"))
    )
    with db() as c:
        r = c.execute(
            "select job from issues where id=? and org=?", (i, u["org"])
        ).fetchone()
        require(r, "Not found", 404)
        c.execute(
            "insert into evidence(org,issue,filename,content) values(?,?,?,?)",
            (u["org"], i, file.filename[:160], file.file.read()),
        )
        log(c, u, "attachment", r["job"], i, file.filename[:160])


@app.get("/api/evidence/{i}")
def evidence(i: int, u=Depends(user)):
    with db() as c:
        r = c.execute(
            "select * from evidence where id=? and org=?", (i, u["org"])
        ).fetchone()
        require(r, "Not found", 404)
        return Response(
            r["content"],
            media_type="application/octet-stream",
            headers={
                "Content-Disposition": "attachment; filename=evidence-"
                + str(i)
                + "."
                + r["filename"].split(".")[-1].lower()
            },
        )


@app.post("/api/ask")
def ask(p: dict, u=Depends(editor)):
    limit(("ask", u["org"]), 20, 3600)
    with db() as c:
        data = [
            json.loads(r["detail"])
            for r in c.execute(
                "select detail from issues where org=? and job=?", (u["org"], p["job"])
            )
        ]
    require(data and p.get("question"))
    try:
        return {
            "answer": review.ask(
                'Answer the question using these findings only. Cite file paths and snapshot lines. If unsupported say so. Return JSON {"answer":"..."}',
                {"question": sources.redact(p["question"][:1500]), "issues": data},
                p.get("lang"),
            )["answer"]
        }
    except Exception:
        raise HTTPException(503)


@app.get("/api/report/{job}")
def report(job: int, u=Depends(user)):
    w = Workbook()
    s = w.active
    fields = "id job title severity category state owner due confidence path line quote cause impact fix test".split()
    s.append(fields)
    with db() as c:
        for i in findings(c, u):
            if i["job"] == job:
                s.append([i[k] for k in fields])
                for cell in s[s.max_row]:
                    if isinstance(cell.value, str):
                        cell.data_type = "s"
    s.freeze_panes = "C2"
    s.auto_filter.ref = s.dimensions
    for col in s.columns:
        s.column_dimensions[col[0].column_letter].width = 28
    out = io.BytesIO()
    w.save(out)
    return Response(
        out.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=xray.xlsx"},
    )


app.mount("/", StaticFiles(directory="dist", html=True, check_dir=False))
