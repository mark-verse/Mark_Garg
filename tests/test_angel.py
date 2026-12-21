"""Angel client: no network. Failure paths must be explicit, never a guessed value or a leaked secret."""
from src.data import angel


def test_missing_credentials_are_named_not_guessed():
    r = angel.login({"ANGEL_API_KEY": "k"})
    assert r.ok is False and "ANGEL_CLIENT_CODE" in r.reason and "ANGEL_TOTP_SECRET" in r.reason


def test_load_env_ignores_comments_and_missing_file(tmp_path):
    p = tmp_path / ".env"; p.write_text("# c\nA=1\n\nB = two\nBAD\n")
    assert angel.load_env(str(p)) == {"A": "1", "B": "two"} and angel.load_env(str(tmp_path / "none")) == {}


def test_failure_reason_never_contains_credentials(monkeypatch):
    def boom(*a, **k): raise ConnectionError("secret-in-url?")
    monkeypatch.setattr(angel.requests, "post", boom); monkeypatch.setattr(angel.time, "sleep", lambda s: None)
    r = angel._post("/x", {"password": "SECRETPIN"}, {"X-PrivateKey": "SECRETKEY"})
    assert r.ok is False and "SECRET" not in r.reason and "UNKNOWN" in r.reason


def test_api_refusal_is_reported_as_refusal_not_retried(monkeypatch):
    calls = []
    class R:
        status_code = 200
        def json(self): return {"status": False, "message": "Invalid Token", "errorcode": "AG8001"}
    monkeypatch.setattr(angel.requests, "post", lambda *a, **k: calls.append(1) or R()); monkeypatch.setattr(angel.time, "sleep", lambda s: None)
    r = angel._post("/x", {}, {}); assert r.ok is False and "Invalid Token" in r.reason and len(calls) == 1
