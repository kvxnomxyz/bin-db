import os, sys, tempfile

sys.path.insert(0, os.getcwd())
os.environ["BINDB_DIR"] = tempfile.mkdtemp(prefix="bindb-smoke-")
import app as bindb

app = bindb.app
a = app.test_client()
b = app.test_client()

def register(client, username):
    response = client.post("/api/register", json={"username": username, "password": "testing-pass-123", "tos": True})
    assert response.status_code == 200, response.get_data(as_text=True)

register(a, "smokealice")
register(b, "smokebob")

assert a.post("/api/friends", json={"username": "smokebob"}).status_code == 200
assert b.post("/api/friends", json={"username": "smokealice"}).status_code == 200
conversation = a.post("/api/convs", json={"kind": "dm", "username": "smokebob"})
assert conversation.status_code in (200, 201), conversation.get_data(as_text=True)
cid = conversation.json["id"]
assert a.post(f"/api/convs/{cid}/msgs", json={"body": "receipt test"}).status_code == 201
conversation_list=b.get("/api/convs")
assert conversation_list.status_code == 200 and conversation_list.json[0]["unread"] == 1
messages = b.get(f"/api/convs/{cid}/msgs").json["msgs"]
assert messages and messages[0]["body"] == "receipt test"
receipts = a.get(f"/api/convs/{cid}/msgs").json["receipts"]
assert receipts and receipts[0]["seen"]

init = a.post("/api/upload/init", json={"name": "hello.txt", "size": 5, "mime": "text/plain"})
assert init.status_code == 201, init.get_data(as_text=True)
uid = init.json["id"]
assert a.put(f"/api/upload/{uid}?off=0", data=b"hello").status_code == 200
uploaded = a.post(f"/api/upload/{uid}/finish")
assert uploaded.status_code == 201, uploaded.get_data(as_text=True)
item_id = uploaded.json["id"]

encrypted = a.post("/api/cryptor", json={"action": "encrypt", "ids": [item_id]})
assert encrypted.status_code == 200 and encrypted.json["done"] == 1, encrypted.get_data(as_text=True)
decrypted = a.post("/api/cryptor", json={"action": "decrypt", "ids": [item_id]})
assert decrypted.status_code == 200 and decrypted.json["done"] == 1, decrypted.get_data(as_text=True)

key = a.post("/api/keys", json={"label": "read-only", "scopes": ["read"]})
assert key.status_code == 201
limited = app.test_client()
limited.environ_base["HTTP_AUTHORIZATION"] = "Bearer " + key.json["key"]
assert limited.get("/api/me").status_code == 200
assert limited.post("/api/upload/init", json={"name": "blocked", "size": 1}).status_code == 403
read_key=a.post("/api/keys",json={"label":"message-reader","scopes":["messages.read"]})
reader=app.test_client();reader.environ_base["HTTP_AUTHORIZATION"]="Bearer "+read_key.json["key"]
assert reader.get("/api/convs").status_code==200
assert reader.post("/api/convs",json={"kind":"dm","username":"smokebob"}).status_code==403

before = b.get("/api/me").json["used"]
share = a.post("/api/shares", json={"item": item_id, "username": "smokebob", "mode": "send"})
assert share.status_code == 201, share.get_data(as_text=True)
pending = b.get("/api/shares").json
assert pending and pending[0]["mode"] == "send"
accepted = b.post("/api/shares/" + share.json["id"] + "/respond", json={"accept": True})
assert accepted.status_code == 200, accepted.get_data(as_text=True)
after = b.get("/api/me").json["used"]
assert after > before

access = a.post("/api/shares", json={"item": item_id, "username": "smokebob", "mode": "access"})
assert access.status_code == 201
assert b.post("/api/shares/" + access.json["id"] + "/respond", json={"accept": True}).status_code == 200
content = b.get("/api/shares/" + access.json["id"] + "/content")
assert content.status_code == 200 and content.data == b"hello"

print("BinDB smoke tests passed")
