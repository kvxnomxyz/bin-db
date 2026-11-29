import os, io, re, json, time, zlib, lzma, secrets, hmac, sqlite3, zipfile, shutil, mimetypes, hashlib
from urllib.parse import quote
from cryptography.exceptions import InvalidTag
from flask import Flask, request, jsonify, g, Response, send_from_directory, abort
from werkzeug.security import generate_password_hash as gph, check_password_hash as cph
from werkzeug.middleware.proxy_fix import ProxyFix
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives import hashes

DIR = os.environ.get("BINDB_DIR", "data"); os.makedirs(DIR + "/users", exist_ok=True)
ST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
KF = DIR + "/master.key"
if not os.path.exists(KF):
    open(KF, "wb").write(os.urandom(32)); os.chmod(KF, 0o600)
MASTER = open(KF, "rb").read()
DEF_QUOTA, MAXF, MAX_UPLOAD = 100 << 20, 64 << 20, (1 << 63) - 1
PAGES = {"dashboard", "messages", "communities", "projects", "search", "studio", "login", "register", "files", "edit", "friends", "profile", "dev", "settings", "admin", "tos", "privacy"}
RESERVED = PAGES | set("api raw img static app me u www index paste pastes studio dashboard messages communities projects search".split())
VIS = ("public", "protected", "private", "unlisted")
app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 40 << 20
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

def gdb():
    if "gd" not in g:
        g.gd = sqlite3.connect(DIR + "/global.sqlite", timeout=15); g.gd.row_factory = sqlite3.Row
    return g.gd

def udir(uid): return f"{DIR}/users/{uid}"

def udb(uid):
    os.makedirs(udir(uid) + "/blobs", exist_ok=True)
    c = sqlite3.connect(udir(uid) + "/user.sqlite", timeout=15); c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS items(id TEXT PRIMARY KEY, parent TEXT, name TEXT, kind TEXT, vis TEXT DEFAULT 'private',
      pw TEXT, hash TEXT, mime TEXT, size INT DEFAULT 0, stored INT DEFAULT 0, created INT)""")
    have = {r[1] for r in c.execute("pragma table_info(items)")}
    for col in ("crypt", "cdn", "site"):
        if col not in have: c.execute(f"ALTER TABLE items ADD COLUMN {col} INT DEFAULT 0")
    g.setdefault("dbs", []).append(c); return c

@app.teardown_appcontext
def _close(_):
    for c in g.pop("dbs", []): c.close()
    d = g.pop("gd", None)
    if d: d.close()

c0 = sqlite3.connect(DIR + "/global.sqlite")
c0.executescript("""CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT UNIQUE COLLATE NOCASE, pw TEXT, bio TEXT DEFAULT '',
  is_admin INT DEFAULT 0, banned INT DEFAULT 0, quota INT, used INT DEFAULT 0, av TEXT, bn TEXT, created INT);
CREATE TABLE IF NOT EXISTS sessions(tok TEXT PRIMARY KEY, uid INT, created INT);
CREATE TABLE IF NOT EXISTS apikeys(id INTEGER PRIMARY KEY, uid INT, tok TEXT UNIQUE, label TEXT, created INT, scopes TEXT DEFAULT 'read,write,upload,download,encrypt,decrypt,messages,share');
CREATE TABLE IF NOT EXISTS friends(a INT, b INT, status TEXT, since INT, a_close INT DEFAULT 0, b_close INT DEFAULT 0, PRIMARY KEY(a,b));
CREATE TABLE IF NOT EXISTS convs(id INTEGER PRIMARY KEY, kind TEXT, name TEXT, owner INT, created INT);
CREATE TABLE IF NOT EXISTS cmem(conv INT, uid INT, PRIMARY KEY(conv,uid));
CREATE TABLE IF NOT EXISTS msgs(id INTEGER PRIMARY KEY, conv INT, uid INT, body BLOB, created INT);
CREATE TABLE IF NOT EXISTS msg_receipts(msg INT, uid INT, delivered INT, seen INT, PRIMARY KEY(msg,uid));
CREATE TABLE IF NOT EXISTS uploads(id TEXT PRIMARY KEY, uid INT, name TEXT, parent TEXT, mime TEXT, size INT, path TEXT, created INT);
CREATE TABLE IF NOT EXISTS shares(id TEXT PRIMARY KEY, token TEXT UNIQUE, owner INT, recipient INT, item TEXT, mode TEXT, status TEXT, created INT);
CREATE TABLE IF NOT EXISTS comms(id INTEGER PRIMARY KEY, slug TEXT UNIQUE COLLATE NOCASE, name TEXT, about TEXT, vis TEXT, owner INT, created INT);
CREATE TABLE IF NOT EXISTS cmm(comm INT, uid INT, role TEXT, PRIMARY KEY(comm,uid));
CREATE TABLE IF NOT EXISTS cposts(id INTEGER PRIMARY KEY, comm INT, uid INT, title TEXT, body BLOB, created INT);
CREATE TABLE IF NOT EXISTS projs(id INTEGER PRIMARY KEY, name TEXT, about TEXT, vis TEXT, owner INT, created INT);
CREATE TABLE IF NOT EXISTS pmem(proj INT, uid INT, role TEXT, PRIMARY KEY(proj,uid));
CREATE TABLE IF NOT EXISTS pdocs(id INTEGER PRIMARY KEY, proj INT, name TEXT, body BLOB, updated INT, by INT);
CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, uid INT, ts INT, kind TEXT, text TEXT);
CREATE TABLE IF NOT EXISTS favs(uid INT, owner TEXT, item TEXT, name TEXT, PRIMARY KEY(uid,owner,item));""")
try: c0.execute("ALTER TABLE users ADD COLUMN kver INT DEFAULT 0")
except sqlite3.OperationalError: pass
try: c0.execute("ALTER TABLE apikeys ADD COLUMN scopes TEXT DEFAULT 'read,write,upload,download,encrypt,decrypt,messages,share'")
except sqlite3.OperationalError: pass
c0.commit(); c0.close()

# ---- storage pipeline: bytes -> best-of(raw|zlib|lzma) -> AES-256-GCM under per-user derived key -> dedup by keyed hash ----
def kver(uid):
    r = gdb().execute("select kver from users where id=?", (uid,)).fetchone(); return (r[0] or 0) if r else 0
def ukey(uid, v=None):
    v = kver(uid) if v is None else v
    return HKDF(hashes.SHA256(), 32, None, b"bindb-v1-user-%d" % uid + (b"-k%d" % v if v else b"")).derive(MASTER)
def log(uid, kind, text):
    gdb().execute("insert into history(uid,ts,kind,text) values(?,?,?,?)", (uid, int(time.time()), kind, str(text)[:200])); gdb().commit()
def bpath(uid, h): return f"{udir(uid)}/blobs/{h[:2]}/{h}"

def pack(uid, data, used, quota, k=None):
    k = k or ukey(uid); h = hmac.new(k, data, "sha256").hexdigest(); p = bpath(uid, h)
    if os.path.exists(p): return h, os.path.getsize(p), 0
    cands = [(0, data)]
    if not (len(data) > 1 << 20 and len(zlib.compress(data[:1 << 20], 1)) > .97 * (1 << 20)):
        cands.append((1, zlib.compress(data, 9)))
        if len(data) < 32 << 20: cands.append((2, lzma.compress(data, preset=9 | lzma.PRESET_EXTREME)))
    a, c = min(cands, key=lambda x: len(x[1])); n = os.urandom(12)
    ct = n + AESGCM(k).encrypt(n, bytes([a]) + c, h.encode())
    if used + len(ct) > quota: raise OverflowError
    os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "wb").write(ct)
    return h, len(ct), len(ct)

def unpack(uid, h, k=None):
    raw = open(bpath(uid, h), "rb").read(); pt = AESGCM(k or ukey(uid)).decrypt(raw[:12], raw[12:], h.encode())
    a, c = pt[0], pt[1:]
    return c if a == 0 else zlib.decompress(c) if a == 1 else lzma.decompress(c)

def release(uid, d, h):
    if not h or d.execute("select 1 from items where hash=?", (h,)).fetchone(): return
    u = gdb().execute("select av,bn from users where id=?", (uid,)).fetchone()
    if u and any(x and x.startswith(h) for x in (u["av"], u["bn"])): return
    p = bpath(uid, h)
    if os.path.exists(p):
        s = os.path.getsize(p); os.remove(p)
        gdb().execute("update users set used=max(0,used-?) where id=?", (s, uid)); gdb().commit()

# ---- auth ----
def cur():
    if "u" in g: return g.u
    t = request.cookies.get("bt") or request.headers.get("Authorization", "")[7:]; u = None
    if t:
        q = "select u.* from apikeys k join users u on u.id=k.uid where k.tok=?" if t.startswith("bdk_") else \
            "select u.* from sessions s join users u on u.id=s.uid where s.tok=?"
        u = gdb().execute(q, (t,)).fetchone()
        if u and t.startswith("bdk_"):
            u = dict(u); kr = gdb().execute("select scopes from apikeys where tok=?", (t,)).fetchone(); u["api_scopes"] = kr["scopes"] if kr else ""
        elif u:
            u = dict(u); u["api_scopes"] = None
        if u and u["banned"]: u = None
    g.u = u; return u

def req(admin=False):
    def deco(f):
        def w(*a, **k):
            if not cur(): return err("login required", 401)
            if admin and not g.u["is_admin"]: return err("admin only", 403)
            scopes = g.u.get("api_scopes") if isinstance(g.u, dict) else None
            if scopes is not None:
                p=request.path; m=request.method
                need="read" if m=="GET" else "write"
                if p.startswith("/api/upload") or p.startswith("/api/pastes"): need="upload"
                elif p.startswith("/raw/"): need="download"
                elif p.startswith("/api/cryptor"): need="encrypt" if J().get("action")=="encrypt" else "decrypt"
                elif p.startswith("/api/convs"): need="messages.read" if m=="GET" else "messages.write"
                elif p.startswith("/api/shares"): need="share"
                granted=scopes.split(",")
                if need not in granted and not (need.startswith("messages.") and "messages" in granted): return err("API key lacks scope: "+need,403)
            return f(*a, **k)
        w.__name__ = f.__name__; return w
    return deco

def err(m, c=400): return jsonify(error=m), c
def J(): return request.get_json(silent=True) or {}
def login_resp(uid, extra=None):
    t = secrets.token_urlsafe(32); gdb().execute("insert into sessions values(?,?,?)", (t, uid, int(time.time()))); gdb().commit()
    r = jsonify(ok=True, **(extra or {})); r.set_cookie("bt", t, httponly=True, samesite="Lax", secure=request.is_secure, max_age=30 * 86400); return r

@app.post("/api/register")
def register():
    j = J(); n, p = str(j.get("username", "")), str(j.get("password", ""))
    if not re.fullmatch(r"[A-Za-z0-9_]{3,24}", n) or n.lower() in RESERVED: return err("username: 3-24 letters/digits/_ (some names reserved)")
    if len(p) < 8: return err("password min 8 chars")
    if not j.get("tos"): return err("you must accept the Terms of Service and Privacy Policy")
    d = gdb(); first = d.execute("select count(*) from users").fetchone()[0] == 0
    try: cur_ = d.execute("insert into users(name,pw,is_admin,quota,created) values(?,?,?,?,?)", (n, gph(p), int(first), DEF_QUOTA, int(time.time())))
    except sqlite3.IntegrityError: return err("username taken", 409)
    d.commit(); udb(cur_.lastrowid); return login_resp(cur_.lastrowid)

@app.post("/api/login")
def login():
    j = J(); u = gdb().execute("select * from users where name=?", (str(j.get("username", "")),)).fetchone()
    if not u or not cph(u["pw"], str(j.get("password", ""))): return err("bad credentials", 401)
    if u["banned"]: return err("account banned", 403)
    return login_resp(u["id"])

@app.post("/api/logout")
def logout():
    t = request.cookies.get("bt")
    if t: gdb().execute("delete from sessions where tok=?", (t,)); gdb().commit()
    r = jsonify(ok=True); r.delete_cookie("bt"); return r

def mine(u): return dict(id=u["id"], username=u["name"], bio=u["bio"], is_admin=bool(u["is_admin"]), quota=u["quota"], used=u["used"], created=u["created"], kver=u["kver"] or 0)

@app.get("/api/me")
@req()
def me(): return jsonify(mine(g.u))

@app.patch("/api/me")
@req()
def me_patch():
    gdb().execute("update users set bio=? where id=?", (str(J().get("bio", ""))[:500], g.u["id"])); gdb().commit(); return jsonify(ok=True)

IMG = ("image/png", "image/jpeg", "image/webp", "image/gif")
@app.put("/api/me/<kind>")
@req()
def me_img(kind):
    if kind not in ("avatar", "banner"): abort(404)
    m = request.content_type or ""; data = request.get_data()
    if m not in IMG or not data or len(data) > 8 << 20: return err("png/jpeg/webp/gif up to 8MB")
    u = gdb().execute("select * from users where id=?", (g.u["id"],)).fetchone(); col = "av" if kind == "avatar" else "bn"
    try: h, _, new = pack(u["id"], data, u["used"], u["quota"])
    except OverflowError: return err("quota exceeded", 413)
    old = (u[col] or "|").split("|")[0]
    gdb().execute(f"update users set {col}=?, used=used+? where id=?", (h + "|" + m, new, u["id"])); gdb().commit()
    release(u["id"], udb(u["id"]), old); return jsonify(ok=True)

@app.get("/img/<un>/<kind>")
def img(un, kind):
    u = gdb().execute("select * from users where name=?", (un,)).fetchone(); v = u and u["av" if kind == "avatar" else "bn"]
    if not v: abort(404)
    h, m = v.split("|"); et = f'"{h}"'
    if request.headers.get("If-None-Match") == et: return Response(status=304, headers={"ETag": et})
    r = Response(unpack(u["id"], h), mimetype=m); r.headers["ETag"] = et; r.headers["Cache-Control"] = "public,max-age=3600,stale-while-revalidate=86400"; return r


@app.post("/api/upload/init")
@req()
def upload_init():
    j=J(); size=int(j.get("size",0)); parent=j.get("parent") or None
    if size<1 or size>MAX_UPLOAD:return err("invalid file size",413)
    usage=q1("select used,quota from users where id=?",g.u["id"])
    if size>max(0,usage["quota"]-usage["used"]):return err("quota exceeded: not enough free storage for this file",413)
    d=udb(g.u["id"])
    if parent and not d.execute("select 1 from items where id=? and kind='folder'",(parent,)).fetchone():return err("bad parent",404)
    upid=nid(); path=os.path.join(udir(g.u["id"]),"uploads",upid)
    os.makedirs(os.path.dirname(path),exist_ok=True)
    open(path,"wb").close();os.chmod(path,0o600)
    gdb().execute("insert into uploads(id,uid,name,parent,mime,size,path,created) values(?,?,?,?,?,?,?,?)",(upid,g.u["id"],clean(j.get("name")),parent,str(j.get("mime") or "application/octet-stream"),size,path,now()));gdb().commit()
    return jsonify(id=upid,chunk=8<<20),201

@app.put("/api/upload/<upid>")
@req()
def upload_chunk(upid):
    r=q1("select * from uploads where id=? and uid=?",upid,g.u["id"])
    if not r:return err("upload not found",404)
    off=int(request.args.get("off",-1));data=request.get_data()
    if off<0 or off+len(data)>r["size"] or len(data)>8<<20:return err("invalid chunk")
    if os.path.getsize(r["path"])!=off:return err("chunk offset mismatch",409)
    with open(r["path"],"ab") as f:f.write(data)
    return jsonify(offset=off+len(data))

@app.post("/api/upload/<upid>/finish")
@req()
def upload_finish(upid):
    r=q1("select * from uploads where id=? and uid=?",upid,g.u["id"])
    if not r:return err("upload not found",404)
    if not os.path.exists(r["path"]) or os.path.getsize(r["path"])!=r["size"]:return err("upload is incomplete",409)
    data=open(r["path"],"rb").read();d=udb(g.u["id"])
    try:i=put_file(g.u,d,data,r["name"],r["parent"],r["mime"])
    except OverflowError:return err("quota exceeded: not enough free storage",413)
    os.remove(r["path"]);gdb().execute("delete from uploads where id=?",(upid,));gdb().commit()
    log(g.u["id"],"upload",r["name"]);return jsonify(id=i),201


# ---- items ----
def clean(n): return re.sub(r"[/\\]", "_", str(n or "").strip())[:120] or "untitled"
def nid(): return secrets.token_urlsafe(6)
def idict(i): return {k: i[k] for k in ("id", "parent", "name", "kind", "vis", "mime", "size", "stored", "created", "crypt", "cdn", "site")}
def trail(d, iid):
    out = []
    while iid:
        r = d.execute("select id,name,parent from items where id=?", (iid,)).fetchone()
        if not r: break
        out.append(dict(id=r["id"], name=r["name"])); iid = r["parent"]
    return out[::-1]
def find(d, key): return d.execute("select * from items where id=?", (key,)).fetchone() or d.execute("select * from items where name=? order by parent is null desc limit 1", (key,)).fetchone()

@app.get("/api/items")
@req()
def items():
    d = udb(g.u["id"]); p = request.args.get("parent") or None
    rows = d.execute("select * from items where parent is ? order by kind desc, name", (p,)).fetchall()
    return jsonify(items=[idict(i) for i in rows], path=trail(d, p))

@app.post("/api/items")
@req()
def mkdir():
    j = J(); d = udb(g.u["id"]); p = j.get("parent") or None
    if p and not d.execute("select 1 from items where id=? and kind='folder'", (p,)).fetchone(): return err("bad parent", 404)
    i = nid(); d.execute("insert into items(id,parent,name,kind,created) values(?,?,?,'folder',?)", (i, p, clean(j.get("name")), int(time.time()))); d.commit()
    return jsonify(id=i), 201

def put_file(u, d, data, name, parent, mime, vis="private", crypt=0):
    row = gdb().execute("select used,quota from users where id=?", (u["id"],)).fetchone()
    h, disk, new = pack(u["id"], data, row["used"], row["quota"])
    i = nid(); d.execute("insert into items(id,parent,name,kind,vis,pw,hash,mime,size,stored,created,crypt) values(?,?,?,?,?,?,?,?,?,?,?,?)", (i, parent, clean(name), "file", vis, None, h, mime, len(data), disk, int(time.time()), crypt)); d.commit()
    gdb().execute("update users set used=used+? where id=?", (new, u["id"])); gdb().commit(); return i

@app.post("/api/upload")
@req()
def upload():
    data = request.get_data(); name = clean(request.args.get("name")); p = request.args.get("parent") or None
    if not data: return err("empty file")
    if len(data) > MAX_UPLOAD: return err("file too large", 413)
    d = udb(g.u["id"])
    if p and not d.execute("select 1 from items where id=? and kind='folder'", (p,)).fetchone(): return err("bad parent", 404)
    mime = "text/x-paste" if name.endswith(".paste") else "application/x-bindb-page" if name.endswith(".page") else mimetypes.guess_type(name)[0] or (request.content_type or "application/octet-stream").split(";")[0]
    try: i = put_file(g.u, d, data, name, p, mime); log(g.u["id"], "upload", name); return jsonify(id=i), 201
    except OverflowError: return err("quota exceeded", 413)

@app.patch("/api/items/<iid>")
@req()
def item_patch(iid):
    j = J(); d = udb(g.u["id"]); it = d.execute("select * from items where id=?", (iid,)).fetchone()
    if not it: return err("not found", 404)
    if "name" in j: d.execute("update items set name=? where id=?", (clean(j["name"]), iid))
    if "vis" in j:
        if j["vis"] not in VIS: return err("bad visibility")
        pw = it["pw"]
        if j["vis"] == "protected":
            if j.get("password"): pw = gph(str(j["password"]))
            if not pw: return err("password required for protected items")
        d.execute("update items set vis=?, pw=? where id=?", (j["vis"], pw, iid))
    if "cdn" in j or "site" in j:
        if it["kind"] != "folder": return err("folders only")
        if "cdn" in j:
            if it["parent"]: return err("CDN works on top-level folders")
            d.execute("update items set cdn=? where id=?", (int(bool(j["cdn"])), iid))
        if "site" in j:
            if j["site"]: d.execute("update items set site=0")
            d.execute("update items set site=? where id=?", (int(bool(j["site"])), iid))
    d.commit(); return jsonify(ok=True)

def rm_tree(uid, d, iid):
    rows = d.execute("with recursive t(id) as (select ? union all select i.id from items i join t on i.parent=t.id) select id,hash from items where id in t", (iid,)).fetchall()
    d.executemany("delete from items where id=?", [(r["id"],) for r in rows]); d.commit()
    for h in {r["hash"] for r in rows if r["hash"]}: release(uid, d, h)

@app.delete("/api/items/<iid>")
@req()
def item_del(iid): rm_tree(g.u["id"], udb(g.u["id"]), iid); log(g.u["id"], "delete", "Deleted an item"); return "", 204

# ---- pastes: .paste text files that are regular items (mime text/x-paste) ----
TEXTY = ("text/x-paste", "application/x-bindb-page")
@app.post("/api/pastes")
@req()
def paste_new():
    j = J(); c = j.get("content", "")
    if not isinstance(c, str) or len(c.encode()) > MAXF: return err("content must be text up to 64MB")
    d = udb(g.u["id"]); p = j.get("parent") or None
    if p and not d.execute("select 1 from items where id=? and kind='folder'", (p,)).fetchone(): return err("bad parent", 404)
    ext, mime = (".page", "application/x-bindb-page") if j.get("kind") == "page" else (".paste", "text/x-paste")
    name = re.sub(r"(\.paste|\.page)?$", ext, clean(j.get("name") or "untitled"))
    vis, pw = j.get("vis", "private"), j.get("password")
    if vis not in VIS or (vis == "protected" and not pw): return err("protected items need a password")
    try: iid = put_file(g.u, d, c.encode(), name, p, mime)
    except OverflowError: return err("quota exceeded", 413)
    if vis != "private": d.execute("update items set vis=?, pw=? where id=?", (vis, gph(str(pw)) if vis == "protected" else None, iid)); d.commit()
    return jsonify(id=iid), 201

def own_paste(iid):
    d = udb(g.u["id"]); it = d.execute("select * from items where id=? and kind='file'", (iid,)).fetchone()
    return d, it

@app.get("/api/items/<iid>/content")
@req()
def paste_read(iid):
    d, it = own_paste(iid)
    if not it or it["mime"] not in TEXTY: return err("not a paste", 404)
    return jsonify(id=iid, name=it["name"], vis=it["vis"], content=unpack(g.u["id"], it["hash"]).decode("utf-8", "replace"))

@app.put("/api/items/<iid>/content")
@req()
def paste_write(iid):
    d, it = own_paste(iid); c = J().get("content")
    if not it or it["mime"] not in TEXTY: return err("not a paste", 404)
    if not isinstance(c, str) or len(c.encode()) > MAXF: return err("content must be text up to 64MB")
    data = c.encode(); row = gdb().execute("select used,quota from users where id=?", (g.u["id"],)).fetchone()
    try: h, disk, new = pack(g.u["id"], data, row["used"], row["quota"])
    except OverflowError: return err("quota exceeded", 413)
    d.execute("update items set hash=?, size=?, stored=? where id=?", (h, len(data), disk, iid)); d.commit()
    gdb().execute("update users set used=used+? where id=?", (new, g.u["id"])); gdb().commit()
    if h != it["hash"]: release(g.u["id"], d, it["hash"])
    log(g.u["id"], "edit", "Edited " + it["name"]); return jsonify(ok=True, size=len(data), stored=disk)

# ---- friends ----
def frow(x, y): return gdb().execute("select * from friends where (a=? and b=?) or (a=? and b=?)", (x, y, y, x)).fetchone()
def closef(owner, viewer):
    if not viewer: return False
    r = frow(owner, viewer["id"])
    return bool(r and r["status"] == "ok" and r["a_close" if r["a"] == owner else "b_close"])
def urow(n): return gdb().execute("select * from users where name=?", (n,)).fetchone()

@app.get("/api/friends")
@req()
def friends():
    me_ = g.u["id"]; out = []
    for r in gdb().execute("select * from friends where a=? or b=?", (me_, me_)):
        o = r["b"] if r["a"] == me_ else r["a"]; mine_ = r["a_close"] if r["a"] == me_ else r["b_close"]
        out.append(dict(username=gdb().execute("select name from users where id=?", (o,)).fetchone()[0], status=r["status"],
                        incoming=r["b"] == me_ and r["status"] == "pending", since=r["since"], close=bool(mine_)))
    return jsonify(out)

@app.post("/api/friends")
@req()
def friend_add():
    o = urow(str(J().get("username", "")))
    if not o or o["id"] == g.u["id"]: return err("user not found", 404)
    r = frow(g.u["id"], o["id"]); now = int(time.time())
    if r and r["status"] == "pending" and r["b"] == g.u["id"]: gdb().execute("update friends set status='ok', since=? where a=? and b=?", (now, r["a"], r["b"]))
    elif not r: gdb().execute("insert into friends(a,b,status,since) values(?,?,'pending',?)", (g.u["id"], o["id"], now))
    gdb().commit(); return jsonify(ok=True)

@app.post("/api/friends/<n>/accept")
@req()
def friend_accept(n):
    o = urow(n); r = o and frow(g.u["id"], o["id"])
    if not r or r["status"] != "pending" or r["b"] != g.u["id"]: return err("no request", 404)
    gdb().execute("update friends set status='ok', since=? where a=? and b=?", (int(time.time()), r["a"], r["b"])); gdb().commit(); return jsonify(ok=True)

@app.delete("/api/friends/<n>")
@req()
def friend_del(n):
    o = urow(n)
    if o: gdb().execute("delete from friends where (a=? and b=?) or (a=? and b=?)", (g.u["id"], o["id"], o["id"], g.u["id"])); gdb().commit()
    return "", 204

@app.post("/api/friends/<n>/close")
@req()
def friend_close(n):
    o = urow(n); r = o and frow(g.u["id"], o["id"])
    if not r or r["status"] != "ok": return err("not friends", 404)
    left = r["since"] + 48 * 3600 - time.time()
    if left > 0: return err(f"close friends unlock after 48h of friendship ({int(left // 3600) + 1}h left)", 403)
    col = "a_close" if r["a"] == g.u["id"] else "b_close"
    gdb().execute(f"update friends set {col}=? where a=? and b=?", (int(bool(J().get("on"))), r["a"], r["b"])); gdb().commit(); return jsonify(ok=True)

# ---- public access ----
def can(o, d, it, v, pw):
    if v and v["id"] == o["id"]: return "ok"
    res = "ok"
    while it:
        if it["vis"] == "private" and not closef(o["id"], v): return "denied"
        if it["vis"] == "protected" and not (pw and it["pw"] and cph(it["pw"], pw)): res = "locked"
        it = d.execute("select * from items where id=?", (it["parent"],)).fetchone() if it["parent"] else None
    return res

def listed(o, i, v):
    return bool(v and v["id"] == o["id"]) or i["vis"] in ("public", "protected") or (i["vis"] == "private" and closef(o["id"], v))

@app.get("/api/u/<un>")
@app.get("/api/u/<un>/<key>")
def pubget(un, key=None):
    o = urow(un)
    if not o: return err("user not found", 404)
    d = udb(o["id"]); v = cur(); pw = request.headers.get("X-Item-Pw") or None
    r = frow(o["id"], v["id"]) if v and v["id"] != o["id"] else None
    rel = "self" if v and v["id"] == o["id"] else "none" if not r else "friends" if r["status"] == "ok" else ("pending_in" if r["b"] == v["id"] else "pending_out")
    user = dict(username=o["name"], bio=o["bio"], created=o["created"], has_avatar=bool(o["av"]))
    if key is None:
        rows = [i for i in d.execute("select * from items where parent is null order by kind desc,name") if listed(o, i, v)]
        return jsonify(user=user, rel=rel, items=[idict(i) for i in rows])
    it = find(d, key); s = it and can(o, d, it, v, pw)
    if not it or s == "denied": return err("not found", 404)
    if s == "locked": return jsonify(user=user, rel=rel, locked=True, item=dict(id=it["id"], name=it["name"], kind=it["kind"]))
    ch = [idict(i) for i in d.execute("select * from items where parent=? order by kind desc,name", (it["id"],)) if listed(o, i, v)] if it["kind"] == "folder" else []
    return jsonify(user=user, rel=rel, item=idict(it), items=ch, path=trail(d, it["parent"]))

def serve(o, it, mode="view"):
    if it["crypt"]: abort(403)
    data = unpack(o["id"], it["hash"]); m = it["mime"] or mimetypes.guess_type(it["name"])[0] or "application/octet-stream"
    if m == "text/x-paste": m = "text/plain"
    elif m == "application/x-bindb-page": m = "application/json"
    risky = m.split("/")[0] not in ("image", "video", "audio", "text") or "svg" in m or "html" in m
    inline = mode == "site" or (mode == "view" and not risky)
    h = {"Accept-Ranges": "bytes", "X-Content-Type-Options": "nosniff", "Content-Disposition": ("inline" if inline else "attachment") + f"; filename*=UTF-8''{quote(it['name'])}",
         "Content-Security-Policy": "sandbox allow-scripts allow-forms allow-popups" if mode == "site" else "sandbox"}
    if mode == "cdn": h["Access-Control-Allow-Origin"] = "*"; h["Cache-Control"] = "public,max-age=3600"
    n = len(data); rg = re.fullmatch(r"bytes=(\d*)-(\d*)", request.headers.get("Range", ""))
    if rg and (rg[1] or rg[2]):
        a = int(rg[1]) if rg[1] else max(0, n - int(rg[2])); b = min(int(rg[2]), n - 1) if rg[1] and rg[2] else n - 1
        if a > b or a >= n: return Response(status=416, headers={"Content-Range": f"bytes */{n}"})
        h["Content-Range"] = f"bytes {a}-{b}/{n}"; return Response(data[a:b + 1], 206, h, mimetype=m)
    return Response(data, 200, h, mimetype=m)

@app.get("/raw/<un>/<key>")
def raw(un, key):
    o = urow(un)
    if not o: abort(404)
    d = udb(o["id"]); it = find(d, key); v = cur()
    if not it or it["kind"] != "file" or can(o, d, it, v, request.args.get("pw") or request.headers.get("X-Item-Pw")) != "ok": abort(404)
    if v and v.get("api_scopes") is not None and "download" not in v["api_scopes"].split(","): abort(403)
    dl = request.args.get("dl") == "1"
    if dl and v and v["id"] == o["id"]: log(o["id"], "download", it["name"])
    return serve(o, it, "dl" if dl else "view")

def walk(d, node, parts):
    for p in parts:
        node = node and d.execute("select * from items where parent=? and name=?", (node["id"], p)).fetchone()
    return node

@app.get("/<un>/cdn/<path:rest>")
def cdn(un, rest):
    o = urow(un)
    if not o: abort(404)
    d = udb(o["id"]); ps = rest.split("/")
    f = d.execute("select * from items where kind='folder' and cdn=1 and parent is null and name=?", (ps[0],)).fetchone()
    it = walk(d, f, ps[1:]) if f and len(ps) > 1 else None
    if not it or it["kind"] != "file": abort(404)
    return serve(o, it, "cdn")

@app.get("/<un>/site/", defaults={"rest": ""})
@app.get("/<un>/site/<path:rest>")
def site(un, rest):
    o = urow(un)
    if not o: abort(404)
    d = udb(o["id"]); f = d.execute("select * from items where kind='folder' and site=1 limit 1").fetchone()
    it = walk(d, f, [p for p in rest.split("/") if p] or ["index.html"])
    if it and it["kind"] == "folder": it = walk(d, it, ["index.html"])
    if not it or it["kind"] != "file": abort(404)
    return serve(o, it, "site")

# ---- export (zip1 compressed -> encrypted -> zip2 with decryptor + key) / import ----
DECRYPT_PY = """#!/usr/bin/env python3
# BinDB export decryptor.  pip install cryptography
# usage: python3 decrypt.py [data.zip.enc] [key.txt or HEXKEY]   -> writes data.zip
import sys
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
enc = open(sys.argv[1] if len(sys.argv) > 1 else "data.zip.enc", "rb").read()
k = sys.argv[2] if len(sys.argv) > 2 else "key.txt"
try: k = open(k).read()
except OSError: pass
open("data.zip", "wb").write(AESGCM(bytes.fromhex(k.strip())).decrypt(enc[:12], enc[12:], b"bindb-export-v1"))
print("wrote data.zip")
"""
README = """BinDB data export
data.zip.enc  your data (zip1: compressed, then AES-256-GCM encrypted)
key.txt       the decryption key
decrypt.py    decryptor: python3 decrypt.py

WARNING: key.txt is the same key that protects your data still stored on BinDB.
Anyone holding it could decrypt that data. Keep this zip private, or delete key.txt
and store the key elsewhere. You can refresh your key in Settings (this invalidates the key above).
To import this export later you need the whole zip, or the key given separately.
"""
class NeedKey(Exception): pass

@app.get("/api/export")
@req()
def export():
    uid = g.u["id"]; d = udb(uid); rows = d.execute("select * from items").fetchall(); b1 = io.BytesIO()
    with zipfile.ZipFile(b1, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("tree.json", json.dumps(dict(v=2, username=g.u["name"], bio=g.u["bio"], items=[{k: i[k] for k in ("id", "parent", "name", "kind", "vis", "mime", "crypt")} for i in rows])))
        for i in rows:
            if i["kind"] == "file": z.writestr("files/" + i["id"], unpack(uid, i["hash"]))
    k = ukey(uid); n = os.urandom(12); enc = n + AESGCM(k).encrypt(n, b1.getvalue(), b"bindb-export-v1"); b2 = io.BytesIO()
    with zipfile.ZipFile(b2, "w", zipfile.ZIP_STORED) as z:
        z.writestr("data.zip.enc", enc); z.writestr("decrypt.py", DECRYPT_PY); z.writestr("key.txt", k.hex()); z.writestr("README.txt", README)
    log(uid, "export", "Exported data")
    return Response(b2.getvalue(), mimetype="application/zip", headers={"Content-Disposition": f"attachment; filename=bindb-{g.u['name']}.zip"})

def open_export(body, key):
    if zipfile.is_zipfile(io.BytesIO(body)):
        z = zipfile.ZipFile(io.BytesIO(body)); nm = z.namelist()
        if "tree.json" in nm: return z
        enc = z.read("data.zip.enc"); key = key or (z.read("key.txt").decode() if "key.txt" in nm else "")
    else: enc = body
    if not key: raise NeedKey()
    return zipfile.ZipFile(io.BytesIO(AESGCM(bytes.fromhex(key.strip())).decrypt(enc[:12], enc[12:], b"bindb-export-v1")))

@app.post("/api/import")
@req()
def imp():
    try: z = open_export(request.get_data(), request.headers.get("X-Key") or request.args.get("key")); t = json.loads(z.read("tree.json"))
    except NeedKey: return jsonify(error="This export needs its decryption key.", needs_key=True), 400
    except Exception: return err("not a BinDB export, or wrong key")
    d = udb(g.u["id"]); root = nid(); d.execute("insert into items(id,name,kind,created) values(?,?,'folder',?)", (root, "Imported " + time.strftime("%Y-%m-%d"), int(time.time())))
    mp = {None: root}; todo = list(t.get("items", [])); n = 0
    for _ in range(len(todo) + 1):
        rest = []
        for i in todo:
            if i.get("parent") not in mp: rest.append(i); continue
            vis = i.get("vis") if i.get("vis") in ("public", "private", "unlisted") else "private"
            if i.get("kind") == "folder":
                new = nid(); d.execute("insert into items(id,parent,name,kind,vis,created) values(?,?,?,'folder',?,?)", (new, mp[i["parent"]], clean(i.get("name")), vis, int(time.time()))); mp[i["id"]] = new
            else:
                try: put_file(g.u, d, z.read("files/" + i["id"]), i.get("name"), mp[i["parent"]], i.get("mime"), vis, int(bool(i.get("crypt")))); n += 1
                except OverflowError: d.commit(); return err("quota exceeded during import", 413)
                except KeyError: pass
        todo = rest
    d.commit(); log(g.u["id"], "import", f"Imported {n} files"); return jsonify(imported=n)

def purge_user(uid):
    for q in ("delete from sessions where uid=?", "delete from apikeys where uid=?", "delete from users where id=?"): gdb().execute(q, (uid,))
    gdb().execute("delete from friends where a=? or b=?", (uid, uid)); gdb().commit(); shutil.rmtree(udir(uid), ignore_errors=True)

@app.delete("/api/me")
@req()
def me_del():
    if not cph(g.u["pw"], str(J().get("password", ""))): return err("wrong password", 403)
    purge_user(g.u["id"]); r = jsonify(ok=True); r.delete_cookie("bt"); return r

# ---- dev keys + admin ----
@app.get("/api/keys")
@req()
def keys(): return jsonify([dict(id=k["id"], label=k["label"], created=k["created"], tail=k["tok"][-4:], scopes=k["scopes"].split(",")) for k in gdb().execute("select * from apikeys where uid=?", (g.u["id"],))])

@app.post("/api/keys")
@req()
def key_new():
    if gdb().execute("select count(*) from apikeys where uid=?", (g.u["id"],)).fetchone()[0] >= 10: return err("max 10 keys")
    j=J(); allowed={"read","write","upload","download","encrypt","decrypt","messages","messages.read","messages.write","share"}; scopes=sorted(set(j.get("scopes") or allowed)&allowed)
    if not scopes:return err("select at least one API scope")
    t="bdk_"+secrets.token_urlsafe(30);gdb().execute("insert into apikeys(uid,tok,label,created,scopes) values(?,?,?,?,?)",(g.u["id"],t,str(j.get("label","key"))[:40],int(time.time()),",".join(scopes)));gdb().commit();return jsonify(key=t,scopes=scopes),201

@app.delete("/api/keys/<int:kid>")
@req()
def key_del(kid): gdb().execute("delete from apikeys where id=? and uid=?", (kid, g.u["id"])); gdb().commit(); return "", 204

@app.get("/api/admin/users")
@req(admin=True)
def a_users(): return jsonify([dict(id=u["id"], username=u["name"], admin=bool(u["is_admin"]), banned=bool(u["banned"]), quota=u["quota"], used=u["used"], created=u["created"]) for u in gdb().execute("select * from users order by id")])

@app.patch("/api/admin/users/<int:uid>")
@req(admin=True)
def a_patch(uid):
    j = J()
    for f, fn in (("quota", int), ("banned", lambda x: int(bool(x))), ("is_admin", lambda x: int(bool(x)))):
        if f in j: gdb().execute(f"update users set {f}=? where id=?", (fn(j[f]), uid))
    gdb().commit(); return jsonify(ok=True)

@app.delete("/api/admin/users/<int:uid>")
@req(admin=True)
def a_del(uid):
    if uid == g.u["id"]: return err("cannot delete yourself")
    purge_user(uid); return "", 204

# ---- sealed text (messages, posts, project docs): zlib + AES-GCM, key derived per scope ----
def skey(scope): return HKDF(hashes.SHA256(), 32, None, b"bindb-v1-" + scope.encode()).derive(MASTER)
def seal(scope, t): n = os.urandom(12); return n + AESGCM(skey(scope)).encrypt(n, zlib.compress(t.encode()), scope.encode())
def unseal(scope, b): return zlib.decompress(AESGCM(skey(scope)).decrypt(b[:12], b[12:], scope.encode())).decode()
def isfriend(a, b): r = frow(a, b); return bool(r and r["status"] == "ok")
def q1(sql, *a): return gdb().execute(sql, a).fetchone()
def now(): return int(time.time())

# ---- DMs + groups ----
@app.get("/api/convs")
@req()
def convs():
    out = []; me_ = g.u["id"]
    conversations=gdb().execute("select c.* from convs c join cmem m on m.conv=c.id where m.uid=?", (me_,)).fetchall()
    for c in conversations:
        gdb().execute("update msg_receipts set delivered=coalesce(delivered,?) where uid=? and msg in (select id from msgs where conv=?)",(now(),me_,c["id"]))
        nm = c["name"] if c["kind"] == "group" else (q1("select u.name from cmem m join users u on u.id=m.uid where m.conv=? and m.uid!=?", c["id"], me_) or ["?"])[0]
        l = q1("select * from msgs where conv=? order by id desc limit 1", c["id"])
        unread=q1("select count(*) from msgs m where m.conv=? and m.uid!=? and not exists(select 1 from msg_receipts r where r.msg=m.id and r.uid=? and r.seen is not null)",c["id"],me_,me_)[0]
        out.append(dict(id=c["id"], kind=c["kind"], name=nm, last=unseal(f"conv-{c['id']}", l["body"])[:60] if l else "", at=l["created"] if l else c["created"], unread=unread))
    gdb().commit();return jsonify(sorted(out, key=lambda x: -x["at"]))

@app.post("/api/convs")
@req()
def conv_new():
    j = J(); me_ = g.u["id"]; d = gdb()
    if j.get("kind") == "dm":
        o = urow(str(j.get("username", "")))
        if not o or o["id"] == me_ or not isfriend(me_, o["id"]): return err("you can only message friends")
        ex = q1("select c.id from convs c where c.kind='dm' and exists(select 1 from cmem where conv=c.id and uid=?) and exists(select 1 from cmem where conv=c.id and uid=?)", me_, o["id"])
        if ex: return jsonify(id=ex[0])
        cid = d.execute("insert into convs(kind,owner,created) values('dm',?,?)", (me_, now())).lastrowid; ids = [me_, o["id"]]
    else:
        nm = str(j.get("name", "")).strip()[:50]; ids = [me_]
        if not nm: return err("group name required")
        for n in list(j.get("members", []))[:30]:
            o = urow(str(n))
            if o and o["id"] != me_ and isfriend(me_, o["id"]): ids.append(o["id"])
        if len(ids) < 2: return err("add at least one friend")
        cid = d.execute("insert into convs(kind,name,owner,created) values('group',?,?,?)", (nm, me_, now())).lastrowid
    d.executemany("insert into cmem values(?,?)", [(cid, u) for u in ids]); d.commit(); return jsonify(id=cid), 201

def in_conv(cid): return q1("select c.* from convs c join cmem m on m.conv=c.id where c.id=? and m.uid=?", cid, g.u["id"])


def mark_seen(cid,uid):
    gdb().execute("insert into msg_receipts(msg,uid,delivered,seen) select id,?,?,? from msgs where conv=? and uid!=? on conflict(msg,uid) do update set delivered=coalesce(msg_receipts.delivered,excluded.delivered),seen=excluded.seen",(uid,now(),now(),cid,uid))

@app.get("/api/convs/<int:cid>/msgs")
@req()
def msgs_get(cid):
    if not in_conv(cid): return err("not found", 404)
    mark_seen(cid,g.u["id"]);gdb().commit()
    r = gdb().execute("select m.*,u.name un from msgs m join users u on u.id=m.uid where conv=? and m.id>? order by m.id limit 200", (cid, int(request.args.get("after", 0)))).fetchall()
    mem = [x["name"] for x in gdb().execute("select u.name from cmem m join users u on u.id=m.uid where conv=?", (cid,))]
    receipts=gdb().execute("select m.id,max(r.delivered) delivered,max(r.seen) seen from msgs m left join msg_receipts r on r.msg=m.id where m.conv=? and m.uid=? group by m.id order by m.id desc limit 200",(cid,g.u["id"])).fetchall()
    return jsonify(members=mem, receipts=[dict(id=x["id"],delivered=bool(x["delivered"]),seen=bool(x["seen"])) for x in receipts], msgs=[dict(id=m["id"], user=m["un"], body=unseal(f"conv-{cid}", m["body"]), at=m["created"], delivered=bool(q1("select 1 from msg_receipts where msg=? and delivered is not null",m["id"])), seen=bool(q1("select 1 from msg_receipts where msg=? and seen is not null",m["id"]))) for m in r])

@app.post("/api/convs/<int:cid>/msgs")
@req()
def msg_send(cid):
    b = str(J().get("body", "")).strip()
    if not in_conv(cid) or not b or len(b) > 4000: return err("bad message")
    i = gdb().execute("insert into msgs(conv,uid,body,created) values(?,?,?,?)", (cid, g.u["id"], seal(f"conv-{cid}", b), now())).lastrowid
    recipients=[x[0] for x in gdb().execute("select uid from cmem where conv=? and uid!=?",(cid,g.u["id"]))]
    gdb().executemany("insert into msg_receipts(msg,uid,delivered,seen) values(?,?,NULL,NULL)",[(i,u) for u in recipients])
    gdb().commit(); return jsonify(id=i), 201

@app.post("/api/convs/<int:cid>/members")
@req()
def conv_add(cid):
    c = in_conv(cid); o = urow(str(J().get("username", "")))
    if not c or c["kind"] != "group" or c["owner"] != g.u["id"] or not o or not isfriend(g.u["id"], o["id"]): return err("cannot add that user")
    gdb().execute("insert or ignore into cmem values(?,?)", (cid, o["id"])); gdb().commit(); return jsonify(ok=True)

@app.delete("/api/convs/<int:cid>")
@req()
def conv_leave(cid): gdb().execute("delete from cmem where conv=? and uid=?", (cid, g.u["id"])); gdb().commit(); return "", 204


# ---- cloud shares: access references owner storage; send copies on acceptance ----
@app.post("/api/shares")
@req()
def share_create():
    j=J(); recipient=urow(str(j.get("username",""))); mode=j.get("mode"); iid=str(j.get("item",""))
    if not recipient or recipient["id"]==g.u["id"] or mode not in ("access","send"):return err("choose a valid recipient and share mode")
    d=udb(g.u["id"]);it=d.execute("select * from items where id=? and kind='file'",(iid,)).fetchone()
    if not it:return err("file not found",404)
    if not isfriend(g.u["id"],recipient["id"]):return err("cloud sharing is limited to friends",403)
    sid=nid();token=secrets.token_urlsafe(24)
    gdb().execute("insert into shares(id,token,owner,recipient,item,mode,status,created) values(?,?,?,?,?,?,?,?)",(sid,token,g.u["id"],recipient["id"],iid,mode,"pending",now()));gdb().commit()
    return jsonify(id=sid,token=token),201

@app.get("/api/shares")
@req()
def shares_list():
    rows=gdb().execute("select s.*,u.name owner_name from shares s join users u on u.id=s.owner where s.recipient=? and s.status='pending' order by s.created desc",(g.u["id"],)).fetchall()
    return jsonify([dict(id=x["id"],owner=x["owner_name"],mode=x["mode"],created=x["created"],item=(udb(x["owner"]).execute("select name,size,mime from items where id=?",(x["item"],)).fetchone() or {"name":"Unavailable","size":0,"mime":""})["name"]) for x in rows])

@app.post("/api/shares/<sid>/respond")
@req()
def share_respond(sid):
    j=J();r=q1("select * from shares where id=? and recipient=? and status='pending'",sid,g.u["id"])
    if not r:return err("share request not found",404)
    if j.get("accept") is not True:
        gdb().execute("update shares set status='declined' where id=?",(sid,));gdb().commit();return jsonify(ok=True)
    owner=q1("select * from users where id=?",r["owner"]);od=udb(r["owner"]);it=od.execute("select * from items where id=? and kind='file'",(r["item"],)).fetchone()
    if not owner or not it:return err("shared file is no longer available",404)
    if r["mode"]=="send":
        data=unpack(r["owner"],it["hash"])
        if it["crypt"] and data.startswith(b"BCR2"):
            data=AESGCM(ukey(r["owner"])).decrypt(data[4:16],data[16:],b"bindb-cryptor-v2")
        elif it["crypt"]:return err("decrypt this legacy Cryptor file with its old passphrase before sharing",409)
        rd=udb(g.u["id"])
        try:put_file(g.u,rd,data,it["name"],None,it["mime"] or "application/octet-stream")
        except OverflowError:return err("not enough free storage to accept this file",413)
        gdb().execute("update shares set status='accepted' where id=?",(sid,))
    else:gdb().execute("update shares set status='accepted' where id=?",(sid,))
    gdb().commit();return jsonify(ok=True,mode=r["mode"],url="/api/shares/"+sid+"/content")

@app.get("/api/shares/<sid>/content")
@req()
def share_content(sid):
    r=q1("select * from shares where id=? and recipient=? and status='accepted'",sid,g.u["id"])
    if not r:return err("shared file not found",404)
    owner=q1("select * from users where id=?",r["owner"]);it=udb(r["owner"]).execute("select * from items where id=?",(r["item"],)).fetchone()
    if not owner or not it:return err("shared file unavailable",404)
    data=unpack(r["owner"],it["hash"])
    if it["crypt"] and data.startswith(b"BCR2"):data=AESGCM(ukey(r["owner"])).decrypt(data[4:16],data[16:],b"bindb-cryptor-v2")
    elif it["crypt"]:return err("decrypt this legacy Cryptor file with its old passphrase before sharing",409)
    response=Response(data,mimetype=it["mime"] or "application/octet-stream")
    response.headers["Content-Disposition"]="attachment; filename*=UTF-8''"+quote(it["name"])
    return response


# ---- communities ----
def crole(cid): r = q1("select role from cmm where comm=? and uid=?", cid, g.u["id"]); return r and r[0]
def comm_get(slug):
    c = q1("select * from comms where slug=?", slug)
    return c if c and (c["vis"] == "public" or (cur() and q1("select 1 from cmm where comm=? and uid=?", c["id"], cur()["id"]))) else None

@app.get("/api/comms")
@req()
def comms_list():
    r = gdb().execute("""select c.*, (select count(*) from cmm where comm=c.id) n, (select role from cmm where comm=c.id and uid=?) role from comms c
      where c.vis='public' or exists(select 1 from cmm where comm=c.id and uid=?) order by n desc limit 100""", (g.u["id"], g.u["id"])).fetchall()
    return jsonify([dict(slug=c["slug"], name=c["name"], about=c["about"], vis=c["vis"], n=c["n"], role=c["role"]) for c in r])

@app.post("/api/comms")
@req()
def comm_new():
    j = J(); sl = str(j.get("slug", "")).lower()
    if not re.fullmatch(r"[a-z0-9-]{3,32}", sl) or not str(j.get("name", "")).strip(): return err("slug 3-32 [a-z0-9-] and a name are required")
    try: cid = gdb().execute("insert into comms(slug,name,about,vis,owner,created) values(?,?,?,?,?,?)", (sl, str(j["name"])[:60], str(j.get("about", ""))[:400], "private" if j.get("vis") == "private" else "public", g.u["id"], now())).lastrowid
    except sqlite3.IntegrityError: return err("that slug is taken", 409)
    gdb().execute("insert into cmm values(?,?,'owner')", (cid, g.u["id"])); gdb().commit(); return jsonify(slug=sl), 201

@app.get("/api/comms/<slug>")
@req()
def comm_view(slug):
    c = comm_get(slug)
    if not c: return err("not found", 404)
    ps = gdb().execute("select p.*,u.name un from cposts p join users u on u.id=p.uid where comm=? order by p.id desc limit 50", (c["id"],)).fetchall()
    mem = [dict(user=x["name"], role=x["role"]) for x in gdb().execute("select u.name,m.role from cmm m join users u on u.id=m.uid where comm=? limit 100", (c["id"],))]
    return jsonify(slug=slug, name=c["name"], about=c["about"], vis=c["vis"], role=crole(c["id"]), members=mem,
                   posts=[dict(id=p["id"], user=p["un"], title=p["title"], body=unseal(f"comm-{c['id']}", p["body"]), at=p["created"]) for p in ps])

@app.post("/api/comms/<slug>/join")
@req()
def comm_join(slug):
    c = comm_get(slug)
    if not c or c["vis"] != "public": return err("this community is invite-only", 403)
    gdb().execute("insert or ignore into cmm values(?,?,'member')", (c["id"], g.u["id"])); gdb().commit(); return jsonify(ok=True)

@app.post("/api/comms/<slug>/leave")
@req()
def comm_leave(slug):
    c = comm_get(slug)
    if c and c["owner"] != g.u["id"]: gdb().execute("delete from cmm where comm=? and uid=?", (c["id"], g.u["id"])); gdb().commit()
    return jsonify(ok=True)

@app.post("/api/comms/<slug>/invite")
@req()
def comm_invite(slug):
    c = comm_get(slug); o = urow(str(J().get("username", "")))
    if not c or not o or crole(c["id"]) not in ("owner", "mod"): return err("not allowed", 403)
    gdb().execute("insert or ignore into cmm values(?,?,'member')", (c["id"], o["id"])); gdb().commit(); return jsonify(ok=True)

@app.post("/api/comms/<slug>/posts")
@req()
def comm_post(slug):
    c = comm_get(slug); j = J(); t = str(j.get("title", "")).strip()[:120]; b = str(j.get("body", "")).strip()[:8000]
    if not c or not crole(c["id"]) or not t: return err("join the community and add a title", 403)
    gdb().execute("insert into cposts(comm,uid,title,body,created) values(?,?,?,?,?)", (c["id"], g.u["id"], t, seal(f"comm-{c['id']}", b), now())); gdb().commit(); return jsonify(ok=True), 201

@app.delete("/api/comms/<slug>/posts/<int:pid>")
@req()
def comm_post_del(slug, pid):
    c = comm_get(slug); p = c and q1("select * from cposts where id=? and comm=?", pid, c["id"])
    if p and (p["uid"] == g.u["id"] or crole(c["id"]) in ("owner", "mod")): gdb().execute("delete from cposts where id=?", (pid,)); gdb().commit()
    return "", 204

# ---- projects: shared workspaces, roles owner/editor/viewer, sealed docs ----
def prole(pid): r = q1("select role from pmem where proj=? and uid=?", pid, g.u["id"]); return r and r[0]
def proj_get(pid): p = q1("select * from projs where id=?", pid); return p if p and (p["vis"] == "public" or prole(pid)) else None

@app.get("/api/projects")
@req()
def proj_list():
    r = gdb().execute("""select p.*, (select role from pmem where proj=p.id and uid=?) role, (select count(*) from pmem where proj=p.id) n from projs p
      where p.vis='public' or exists(select 1 from pmem where proj=p.id and uid=?) order by role is null, p.id desc limit 100""", (g.u["id"], g.u["id"])).fetchall()
    return jsonify([dict(id=p["id"], name=p["name"], about=p["about"], vis=p["vis"], role=p["role"], n=p["n"]) for p in r])

@app.post("/api/projects")
@req()
def proj_new():
    j = J(); n = str(j.get("name", "")).strip()[:60]
    if not n: return err("name required")
    pid = gdb().execute("insert into projs(name,about,vis,owner,created) values(?,?,?,?,?)", (n, str(j.get("about", ""))[:400], "public" if j.get("vis") == "public" else "private", g.u["id"], now())).lastrowid
    gdb().execute("insert into pmem values(?,?,'owner')", (pid, g.u["id"])); gdb().commit(); return jsonify(id=pid), 201

@app.get("/api/projects/<int:pid>")
@req()
def proj_view(pid):
    p = proj_get(pid)
    if not p: return err("not found", 404)
    mem = [dict(user=x["name"], role=x["role"]) for x in gdb().execute("select u.name,m.role from pmem m join users u on u.id=m.uid where proj=?", (pid,))]
    docs = [dict(id=x["id"], name=x["name"], updated=x["updated"]) for x in gdb().execute("select id,name,updated from pdocs where proj=? order by name", (pid,))]
    return jsonify(id=pid, name=p["name"], about=p["about"], vis=p["vis"], role=prole(pid), members=mem, docs=docs)

@app.post("/api/projects/<int:pid>/members")
@req()
def proj_member(pid):
    j = J(); o = urow(str(j.get("username", "")))
    if prole(pid) != "owner" or not o or j.get("role") not in ("editor", "viewer"): return err("owner only; role editor|viewer", 403)
    if o["id"] == q1("select owner from projs where id=?", pid)[0]: return err("cannot change the owner")
    gdb().execute("insert or replace into pmem values(?,?,?)", (pid, o["id"], j["role"])); gdb().commit(); return jsonify(ok=True)

@app.delete("/api/projects/<int:pid>/members/<n>")
@req()
def proj_unmember(pid, n):
    o = urow(n)
    if o and (prole(pid) == "owner" or o["id"] == g.u["id"]) and o["id"] != q1("select owner from projs where id=?", pid)[0]:
        gdb().execute("delete from pmem where proj=? and uid=?", (pid, o["id"])); gdb().commit()
    return "", 204

@app.delete("/api/projects/<int:pid>")
@req()
def proj_del(pid):
    if prole(pid) != "owner": return err("owner only", 403)
    for t, c in (("pdocs", "proj"), ("pmem", "proj"), ("projs", "id")): gdb().execute(f"delete from {t} where {c}=?", (pid,))
    gdb().commit(); return "", 204

@app.post("/api/projects/<int:pid>/docs")
@req()
def doc_new(pid):
    if prole(pid) not in ("owner", "editor"): return err("editors only", 403)
    i = gdb().execute("insert into pdocs(proj,name,body,updated,by) values(?,?,?,?,?)", (pid, clean(J().get("name") or "untitled"), seal(f"proj-{pid}", ""), now(), g.u["id"])).lastrowid; gdb().commit(); return jsonify(id=i), 201

@app.get("/api/projects/<int:pid>/docs/<int:did>")
@req()
def doc_get(pid, did):
    d = proj_get(pid) and q1("select * from pdocs where id=? and proj=?", did, pid)
    if not d: return err("not found", 404)
    return jsonify(id=did, name=d["name"], content=unseal(f"proj-{pid}", d["body"]), updated=d["updated"], by=(q1("select name from users where id=?", d["by"]) or ["?"])[0])

@app.put("/api/projects/<int:pid>/docs/<int:did>")
@req()
def doc_put(pid, did):
    j = J(); d = q1("select * from pdocs where id=? and proj=?", did, pid)
    if not d or prole(pid) not in ("owner", "editor"): return err("editors only", 403)
    if j.get("base") is not None and d["updated"] > int(j["base"]) and d["by"] != g.u["id"]: return err("someone else saved first. Reload to see their changes", 409)
    t = str(j.get("content", ""))[:500000]; ts = max(now(), d["updated"] + 1)
    gdb().execute("update pdocs set body=?, updated=?, by=? where id=?", (seal(f"proj-{pid}", t), ts, g.u["id"], did)); gdb().commit(); return jsonify(updated=ts)

@app.delete("/api/projects/<int:pid>/docs/<int:did>")
@req()
def doc_del(pid, did):
    if prole(pid) in ("owner", "editor"): gdb().execute("delete from pdocs where id=? and proj=?", (did, pid)); gdb().commit()
    return "", 204

# ---- search + dashboard ----
@app.get("/api/search")
def search():
    q = request.args.get("q", "").strip()[:60]; t = request.args.get("t", "all"); like = "%" + q.replace("%", "").replace("_", "") + "%"
    if len(q) < 2: return jsonify(users=[], comms=[], projects=[], items=[])
    r = dict(users=[], comms=[], projects=[], items=[]); d = gdb()
    if t in ("all", "users"): r["users"] = [dict(username=u["name"], bio=u["bio"][:90]) for u in d.execute("select name,bio from users where banned=0 and (name like ? or bio like ?) limit 15", (like, like))]
    if t in ("all", "comms"): r["comms"] = [dict(slug=c["slug"], name=c["name"], about=c["about"][:90]) for c in d.execute("select * from comms where vis='public' and (name like ? or slug like ? or about like ?) limit 15", (like, like, like))]
    if t in ("all", "projects"): r["projects"] = [dict(id=p["id"], name=p["name"], about=p["about"][:90]) for p in d.execute("select * from projs where vis='public' and (name like ? or about like ?) limit 15", (like, like))]
    if t in ("all", "items"):
        for u in d.execute("select id,name from users where banned=0 order by id limit 300").fetchall():
            f = udir(u["id"]) + "/user.sqlite"
            if not os.path.exists(f): continue
            c = sqlite3.connect(f); c.row_factory = sqlite3.Row
            try: r["items"] += [dict(user=u["name"], id=i["id"], name=i["name"], kind=i["kind"], mime=i["mime"]) for i in c.execute("select id,name,kind,mime from items where vis='public' and name like ? limit 5", (like,))]
            except sqlite3.Error: pass
            c.close()
            if len(r["items"]) >= 30: break
    return jsonify(r)

def dash_extra(d, uid):
    by = [dict(r) for r in d.execute("""select case when mime like 'video/%' then 'video' when mime like 'audio/%' then 'audio' when mime like 'image/%' then 'image'
      when mime in ('text/x-paste','application/x-bindb-page') then 'paste' else 'other' end t, count(*) n, coalesce(sum(size),0) b from items where kind='file' group by t""")]
    return dict(by=by, keys=q1("select count(*) from apikeys where uid=?", uid)[0],
                history=[dict(r) for r in gdb().execute("select kind,text,ts from history where uid=? order by id desc limit 8", (uid,))])

@app.get("/api/dashboard")
@req()
def dashboard():
    d = udb(g.u["id"]); u = g.u["id"]; cnt = lambda w: d.execute("select count(*) from items where " + w).fetchone()[0]
    rec = d.execute("select * from items where kind='file' order by created desc limit 8").fetchall()
    return jsonify(me=mine(g.u), files=cnt("kind='file' and mime not in ('text/x-paste','application/x-bindb-page')"), pastes=cnt("mime='text/x-paste'"), pages=cnt("mime='application/x-bindb-page'"), folders=cnt("kind='folder'"),
        friends=q1("select count(*) from friends where (a=? or b=?) and status='ok'", u, u)[0], requests=q1("select count(*) from friends where b=? and status='pending'", u)[0],
        projects=q1("select count(*) from pmem where uid=?", u)[0], comms=q1("select count(*) from cmm where uid=?", u)[0], convs=q1("select count(*) from cmem where uid=?", u)[0], recent=[idict(i) for i in rec], **dash_extra(d, u))

# ---- history, favourites, bulk zip, cryptor, key refresh ----
@app.get("/api/history")
@req()
def history(): return jsonify([dict(r) for r in gdb().execute("select kind,text,ts from history where uid=? order by id desc limit 100", (g.u["id"],))])

@app.get("/api/favs")
@req()
def favs(): return jsonify([dict(r) for r in gdb().execute("select owner,item,name from favs where uid=?", (g.u["id"],))])

@app.post("/api/favs")
@req()
def fav_add():
    j = J(); gdb().execute("insert or replace into favs values(?,?,?,?)", (g.u["id"], str(j.get("owner")), str(j.get("item")), str(j.get("name"))[:120])); gdb().commit(); return jsonify(ok=True)

@app.delete("/api/favs/<owner>/<item>")
@req()
def fav_del(owner, item): gdb().execute("delete from favs where uid=? and owner=? and item=?", (g.u["id"], owner, item)); gdb().commit(); return "", 204

@app.post("/api/zip")
@req()
def zipdl():
    uid = g.u["id"]; d = udb(uid); b = io.BytesIO()
    def add(z, it, base):
        path = base + it["name"]
        if it["kind"] == "folder":
            for c in d.execute("select * from items where parent=?", (it["id"],)).fetchall(): add(z, c, path + "/")
        elif not it["crypt"]: z.writestr(path, unpack(uid, it["hash"]))
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for i in (J().get("ids") or [])[:500]:
            it = d.execute("select * from items where id=?", (str(i),)).fetchone()
            if it: add(z, it, "")
    log(uid, "download", "Bulk zip download")
    return Response(b.getvalue(), mimetype="application/zip", headers={"Content-Disposition": "attachment; filename=bindb-files.zip"})

def cr_key(pw, salt): return hashlib.scrypt(pw.encode(), salt=salt, n=1 << 14, r=8, p=1, dklen=32)

@app.post("/api/cryptor")
@req()
def cryptor():
    j=J();enc=j.get("action")=="encrypt";pw=str(j.get("passphrase",""));uid=g.u["id"];d=udb(uid);key=ukey(uid);done=skipped=failed=0
    for iid in (j.get("ids") or [])[:500]:
        roots=d.execute("with recursive t(id) as (select ? union all select i.id from items i join t on i.parent=t.id) select * from items where id in t and kind='file'",(str(iid),)).fetchall()
        for it in roots:
            folder=d.execute("with recursive a(id,parent) as (select id,parent from items where id=? union all select i.id,i.parent from items i join a on a.parent=i.id) select 1 from a join items x on x.id=a.id where x.cdn=1",(it["id"],)).fetchone()
            if folder:skipped+=1;continue
            if bool(it["crypt"])==enc:skipped+=1;continue
            raw=unpack(uid,it["hash"])
            try:
                if enc:
                    n=os.urandom(12);out=b"BCR2"+n+AESGCM(key).encrypt(n,raw,b"bindb-cryptor-v2")
                else:
                    if raw.startswith(b"BCR2"):out=AESGCM(key).decrypt(raw[4:16],raw[16:],b"bindb-cryptor-v2")
                    elif raw.startswith(b"BCR1") and len(pw)>=6:out=AESGCM(cr_key(pw,raw[4:20])).decrypt(raw[20:32],raw[32:],b"cryptor")
                    else:failed+=1;continue
            except (InvalidTag,ValueError):failed+=1;continue
            row=q1("select used,quota from users where id=?",uid)
            try:h,disk,new=pack(uid,out,row["used"],row["quota"])
            except OverflowError:return err("quota exceeded",413)
            d.execute("update items set hash=?,stored=?,crypt=? where id=?",(h,disk,int(enc),it["id"]));d.commit()
            gdb().execute("update users set used=used+? where id=?",(new,uid));gdb().commit()
            if h!=it["hash"]:release(uid,d,it["hash"])
            done+=1
    if done:log(uid,"encrypt" if enc else "decrypt",f"{'Encrypted' if enc else 'Decrypted'} {done} file(s) with account key")
    return jsonify(done=done,skipped=skipped,failed=failed)

@app.post("/api/rekey")
@req()
def rekey():
    if not cph(g.u["pw"], str(J().get("password", ""))): return err("wrong password", 403)
    uid = g.u["id"]; d = udb(uid); old = ukey(uid); v = kver(uid) + 1; new = ukey(uid, v)
    u = gdb().execute("select av,bn from users where id=?", (uid,)).fetchone()
    hs = {r[0] for r in d.execute("select hash from items where hash is not null")} | {x.split("|")[0] for x in (u["av"], u["bn"]) if x}
    mp, made = {}, []
    try:
        for h in hs:
            h2, _, _ = pack(uid, unpack(uid, h, old), 0, 1 << 60, new); made.append(h2); mp[h] = (h2, os.path.getsize(bpath(uid, h2)))
    except Exception:
        for h2 in made:
            if os.path.exists(bpath(uid, h2)): os.remove(bpath(uid, h2))
        return err("rekey failed, nothing changed", 500)
    for h, (h2, sz) in mp.items(): d.execute("update items set hash=?, stored=? where hash=?", (h2, sz, h))
    d.commit()
    av, bn = [(mp[x.split("|")[0]][0] + "|" + x.split("|")[1]) if x else None for x in (u["av"], u["bn"])]
    gdb().execute("update users set kver=?, used=?, av=?, bn=? where id=?", (v, sum(sz for _, sz in mp.values()), av, bn, uid)); gdb().commit()
    for h in mp:
        if os.path.exists(bpath(uid, h)): os.remove(bpath(uid, h))
    log(uid, "rekey", "Encryption key refreshed"); return jsonify(ok=True, kver=v, blobs=len(mp))

# ---- static / SPA ----
@app.get("/static/<path:p>")
def static_(p): return send_from_directory(ST, p)
def page(n): return send_from_directory(ST + "/pages", n + ".html")
@app.get("/", defaults={"p": ""})
@app.get("/<path:p>")
def spa(p):
    if p.startswith(("api/", "raw/", "img/")): abort(404)
    return page("index" if not p else p if p in PAGES else "view")

if __name__ == "__main__": app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 8080)))
