import shutil
import tempfile
from pathlib import Path
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import override_settings
from rest_framework.test import APITestCase

from . import analysis
from .models import Project

User = get_user_model()

PY_SAMPLE = '''# helper module
def simple(a):
    return a + 1


def tangled(x):
    # TODO: simplify this
    if x > 1 and x < 5:
        for i in range(x):
            if i % 2 == 0 or i == 3:
                x += i
    elif x == 0:
        while x < 10:
            x += 1
    return x


def authenticate_user(token):
    """Validate the session token."""
    return token == "secret"
'''
JS_SAMPLE = "function render(items) {\n  for (const i of items) { if (i) { draw(i); } }\n}\n"


def fake_clone(url, dest):
    dest = Path(dest)
    (dest / "pkg").mkdir(parents=True)
    (dest / "pkg" / "mod.py").write_text(PY_SAMPLE)
    (dest / "app.js").write_text(JS_SAMPLE)
    (dest / "node_modules").mkdir()
    (dest / "node_modules" / "skip.js").write_text("function nope() {}")


class AnalysisUnitTests(APITestCase):
    def test_python_metrics(self):
        m = analysis.analyze_file("mod.py", "Python", PY_SAMPLE)
        self.assertEqual(m["functions"], 3)
        self.assertEqual(m["todos"], 1)
        self.assertGreater(m["complexity"], 6)
        self.assertLess(m["score"], 100)
        self.assertEqual(m["comment_lines"], 2)

    def test_chunks_and_tokenize(self):
        self.assertIn("authenticate", analysis.tokenize("authenticateUser"))
        chunks = list(analysis.make_chunks("a.py", "\n".join(f"line{i}" for i in range(100))))
        self.assertGreater(len(chunks), 2)
        self.assertEqual(chunks[0]["start_line"], 1)


@override_settings(ANALYSIS_SYNC=True)
class ApiTests(APITestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        p = mock.patch("core.tasks.clone_repo", side_effect=fake_clone)
        p.start()
        self.addCleanup(p.stop)
        self.alice = self.login("alice")
        self.client.credentials()

    def login(self, name):
        User.objects.create_user(name, password="Str0ng-pass-123")
        r = self.client.post("/api/auth/login/", {"username": name, "password": "Str0ng-pass-123"})
        self.assertEqual(r.status_code, 200)
        return r.data["access"]

    def as_user(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}" if token else "")

    def make_project(self):
        self.as_user(self.alice)
        r = self.client.post("/api/projects/", {"name": "demo", "repo_url": "https://github.com/x/y.git"})
        self.assertEqual(r.status_code, 201, r.data)
        return r.data["id"]

    def test_register_and_auth_required(self):
        r = self.client.post("/api/auth/register/", {"username": "bob", "password": "Str0ng-pass-123"})
        self.assertEqual(r.status_code, 201)
        self.assertNotIn("password", r.data)
        self.assertEqual(self.client.post("/api/auth/register/", {"username": "c", "password": "123"}).status_code, 400)
        self.assertEqual(self.client.get("/api/projects/").status_code, 401)

    def test_bad_urls_rejected(self):
        self.as_user(self.alice)
        for url in ["--upload-pack=evil", "file:///etc/passwd", "ext::sh -c id", "git@github.com:x/y.git", "https://a b"]:
            r = self.client.post("/api/projects/", {"name": "n", "repo_url": url})
            self.assertEqual(r.status_code, 400, url)

    def test_pipeline_and_files(self):
        pid = self.make_project()
        r = self.client.get(f"/api/projects/{pid}/")
        self.assertEqual(r.data["status"], "ready")
        self.assertEqual(r.data["summary"]["files"], 2)  # node_modules skipped
        self.assertIsNotNone(r.data["health_score"])
        files = self.client.get(f"/api/projects/{pid}/files/").data
        self.assertEqual({f["path"] for f in files}, {"pkg/mod.py", "app.js"})

    def test_failed_clone_reports_error(self):
        with mock.patch("core.tasks.clone_repo", side_effect=RuntimeError("Clone failed: nope")):
            pid = self.make_project()
        r = self.client.get(f"/api/projects/{pid}/")
        self.assertEqual(r.data["status"], "failed")
        self.assertIn("nope", r.data["error"])

    def test_isolation_and_roles(self):
        pid = self.make_project()
        eve = self.login("eve")
        bob_token = self.login("bob")
        # stranger: hidden entirely
        self.as_user(eve)
        self.assertEqual(len(self.client.get("/api/projects/").data), 0)
        for url in [f"/api/projects/{pid}/", f"/api/projects/{pid}/files/", f"/api/projects/{pid}/chat/"]:
            self.assertEqual(self.client.get(url).status_code, 404, url)
        self.assertEqual(self.client.post(f"/api/projects/{pid}/chat/", {"question": "hi"}).status_code, 404)
        self.assertEqual(self.client.delete(f"/api/projects/{pid}/").status_code, 404)
        # owner adds bob as viewer
        self.as_user(self.alice)
        r = self.client.post(f"/api/projects/{pid}/members/", {"username": "bob", "role": "viewer"})
        self.assertEqual(r.status_code, 201)
        member_id = r.data["id"]
        self.as_user(bob_token)
        self.assertEqual(self.client.get(f"/api/projects/{pid}/").status_code, 200)
        self.assertEqual(self.client.get(f"/api/projects/{pid}/").data["role"], "viewer")
        self.assertEqual(self.client.post(f"/api/projects/{pid}/analyze/").status_code, 403)
        self.assertEqual(self.client.delete(f"/api/projects/{pid}/").status_code, 403)
        self.assertEqual(self.client.get(f"/api/projects/{pid}/members/").status_code, 403)
        self.assertEqual(self.client.post(f"/api/projects/{pid}/members/", {"username": "eve"}).status_code, 403)
        self.assertEqual(self.client.post(f"/api/projects/{pid}/chat/", {"question": "authenticate"}).status_code, 201)
        # promote to editor -> can analyze, still cannot delete
        self.as_user(self.alice)
        self.client.post(f"/api/projects/{pid}/members/", {"username": "bob", "role": "editor"})
        self.as_user(bob_token)
        self.assertEqual(self.client.post(f"/api/projects/{pid}/analyze/").status_code, 202)
        self.assertEqual(self.client.delete(f"/api/projects/{pid}/").status_code, 403)
        # removal revokes access
        self.as_user(self.alice)
        self.assertEqual(self.client.delete(f"/api/projects/{pid}/members/{member_id}/").status_code, 204)
        self.as_user(bob_token)
        self.assertEqual(self.client.get(f"/api/projects/{pid}/").status_code, 404)

    def test_chat_returns_sources(self):
        pid = self.make_project()
        r = self.client.post(f"/api/projects/{pid}/chat/", {"question": "where is the session token validated?"})
        self.assertEqual(r.status_code, 201, r.data)
        self.assertTrue(r.data["sources"])
        top = r.data["sources"][0]
        self.assertEqual(top["path"], "pkg/mod.py")
        self.assertIn("authenticate_user", top["snippet"])
        self.assertEqual(len(self.client.get(f"/api/projects/{pid}/chat/").data), 1)
        self.assertEqual(self.client.post(f"/api/projects/{pid}/chat/", {"question": " "}).status_code, 400)

    def test_chat_uses_llm_when_configured(self):
        pid = self.make_project()
        with override_settings(ANTHROPIC_BASE_URL="https://gw.test", ANTHROPIC_AUTH_TOKEN="k"), mock.patch("core.chat.call_llm", return_value="It is in [1].") as m:
            r = self.client.post(f"/api/projects/{pid}/chat/", {"question": "authenticate token"})
        self.assertEqual(r.data["answer"], "It is in [1].")
        self.assertTrue(m.called)
        with override_settings(ANTHROPIC_BASE_URL="https://gw.test", ANTHROPIC_AUTH_TOKEN="k"), mock.patch("core.chat.call_llm", side_effect=TimeoutError()):
            r = self.client.post(f"/api/projects/{pid}/chat/", {"question": "authenticate token"})
        self.assertEqual(r.status_code, 201)
        self.assertTrue(r.data["sources"])
