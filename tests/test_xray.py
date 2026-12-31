import io
import os
import tempfile
import time
import unittest
import zipfile
from unittest.mock import patch

from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook

tmp = tempfile.TemporaryDirectory()
os.environ["XR_DB"] = tmp.name + "/demo.sqlite"
os.environ.pop("XR_SIGNUP_KEY", None)
import app
import review
import sources

sample = "Invoice,amount\nA127,100\nA127,100"
finding = dict(
    title="Repeated invoice row",
    category="data",
    severity="high",
    confidence=85,
    source=0,
    quote="A127,100\nA127,100",
    cause="Repeated input",
    impact="Possible double count",
    fix="Reconcile source",
    test="Compare the two invoice references",
)


def fake(*args):
    return {"keep": [0, 1], "issues": [finding], "answer": "Check source rows"}


def make(name, invite=""):
    c = TestClient(app.app, headers={"x-xray": "1"})
    r = c.post(
        "/api/auth/register",
        json=dict(name=name, password="long-password", company=name, invite=invite),
    )
    assert r.status_code == 200, r.text
    return c


class Tests(unittest.TestCase):
    def test_evidence(self):
        docs = [dict(text=sample, path="invoice.csv")]
        self.assertEqual(len(review.grounded([finding, finding], docs)), 1)
        for changes in (
            dict(quote="invented example"),
            dict(source=-1),
            dict(confidence=200),
        ):
            with self.assertRaises(ValueError):
                review.grounded([{**finding, **changes}], docs)

    def test_local(self):
        for url in [
            "https://127.0.0.1",
            "https://[::1]",
            "http://example.org",
            "https://example.org:8443",
            "https://foo@example.org",
        ]:
            with self.assertRaises(ValueError):
                sources.get(url)

    def test_zip(self):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            for name in ["../bad.py", "vendor/f.py", ".env.py", "good.py"]:
                z.writestr(name, "password=123\nprint(12)")
        v = sources.snapshot("project", "", [("a.zip", b.getvalue())])
        self.assertEqual(v["eligible"], 1)
        self.assertNotIn("123", v["docs"][0]["text"])

    def test_excel(self):
        b = io.BytesIO()
        w = Workbook()
        w.active.append(["invoice", 23])
        w.save(b)
        self.assertIn(
            "invoice,23",
            sources.snapshot("project", "", [("a.xlsx", b.getvalue())])["docs"][0][
                "text"
            ],
        )

    def test_web(self):
        with patch.object(
            sources,
            "get",
            return_value=(
                b"<h1>Home</h1><script>alert()</script>",
                "text/html",
                "https://example.org",
            ),
        ):
            self.assertEqual(
                sources.snapshot("web", "https://example.org", [])["docs"][0]["text"],
                "<h1>Home</h1>",
            )

    def test_repo(self):
        with patch.object(
            sources,
            "get",
            side_effect=[
                (b'{"sha":"abc"}',),
                (b'{"tree":[{"path":"index.js","type":"blob","sha":"b"}]}',),
                (b'{"content":"YWJj"}',),
            ],
        ):
            self.assertEqual(
                sources.snapshot("repo", "https://github.com/user/repo.git", [])[
                    "docs"
                ][0]["text"],
                "abc",
            )

    def test_no_fallback(self):
        with patch.dict(os.environ, OPENAI_API_KEY=""):
            self.assertEqual(make("none").post("/api/scan", json={}).status_code, 503)

    @patch.dict(os.environ, OPENAI_API_KEY="test")
    @patch.object(review, "ask", side_effect=fake)
    def test_full(self, m):
        c = make("owner")
        other = make("other")
        viewer = make(
            "reader", c.post("/api/invite", json={"role": "viewer"}).json()["token"]
        )
        preview = c.post(
            "/api/preview",
            data={"kind": "project"},
            files={"files": ("invoice.csv", sample)},
        ).json()
        req = dict(**preview, kind="project", label="invoice", consent=True)
        self.assertEqual(viewer.post("/api/scan", json=req).status_code, 403)
        job = c.post("/api/scan", json=req).json()["id"]
        for _ in range(50):
            s = c.get("/api/state").json()
            if s["issues"]:
                break
            time.sleep(0.05)
        self.assertEqual(m.call_count, 3)
        self.assertEqual(s["jobs"][0]["status"], "done")
        self.assertFalse(other.get("/api/state").json()["issues"])
        i = s["issues"][0]
        path = "/api/issues/" + str(i["id"])
        p = dict(state="verified", version=0, note="checked", owner="owner")
        self.assertEqual(other.post(path, json=p).status_code, 404)
        self.assertEqual(viewer.post(path, json=p).status_code, 403)
        self.assertEqual(c.post(path, json=p).status_code, 400)
        self.assertEqual(c.post(path, json={**p, "state": "testing"}).status_code, 200)
        self.assertEqual(c.post(path, json=p).status_code, 409)
        self.assertEqual(c.post(path, json={**p, "version": 1}).status_code, 200)
        b = c.get("/api/report/" + str(job)).content
        self.assertEqual(load_workbook(io.BytesIO(b)).active["F2"].value, "verified")
        self.assertEqual(
            c.post("/api/ask", json={"question": "what?", "job": job}).json()["answer"],
            "Check source rows",
        )

    def test_attachment_scope(self):
        c = make("files")
        other = make("another")
        with app.db() as conn:
            i = conn.execute(
                "insert into issues(org,job,detail) values('files',1,'{}')"
            ).lastrowid
        self.assertEqual(
            c.post(
                "/api/attach/" + str(i), files={"file": ("note.txt", b"evidence")}
            ).status_code,
            200,
        )
        a = c.get("/api/state").json()["attachments"][0]
        path = "/api/evidence/" + str(a["id"])
        self.assertEqual(c.get(path).content, b"evidence")
        self.assertEqual(other.get(path).status_code, 404)

    def test_empty(self):
        with patch.object(review, "ask", return_value={"issues": [], "keep": []}):
            self.assertEqual(review.review([], "", "ar", lambda: None), [])

    def test_reviewer(self):
        with patch.object(
            review, "ask", return_value={"issues": [finding], "keep": []}
        ):
            self.assertEqual(
                review.review([dict(path="a", text=sample)], "", "ar", lambda: None), []
            )

    def test_provider_errors_hide_private_details(self):
        import httpx
        request = httpx.Request("POST", "https://example.org")
        for status, expected in [(401, "key"), (403, "permission"), (404, "model"), (429, "quota"), (503, "provider")]:
            response = httpx.Response(status, request=request, text="private content")
            error = httpx.HTTPStatusError("private content", request=request, response=response)
            self.assertEqual(review.failure_code(error), expected)
        self.assertEqual(review.failure_code(httpx.ReadTimeout("private")), "network")
        self.assertEqual(review.failure_code(ValueError("private")), "evidence")
