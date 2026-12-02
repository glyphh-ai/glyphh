"""The `glyphh` command: an API key and Ada's address kept 0600 in ~/.glyphh/credentials.json by `glyphh login --url`
(the key checked against that Ada first), GLYPHH_API_KEY and GLYPHH_ADA_URL winning over them, no address built in,
and each command printing the API's own answer."""

from __future__ import annotations

import io
import json
import stat
from typing import Any, List

import pytest

import glyphh.client
from glyphh import cli
from glyphh.credentials import credentials_path, read_key, read_url, save_key

ADA = "https://ada.example"  # where this test's Ada runs: an address only ever comes from configuration

USAGE = {"plan": "Free", "month": "2026-10", "resets_at": "2026-11-01", "models": 1, "precedents": {"used": 0, "max": 1000}, "requests": {"used": 3, "max": 5000, "over": 0, "overage": False}, "requests_per_second": 5}


class Api:
    """The Ada API, answered in turn, behind the real client."""

    def __init__(self, *answers: Any) -> None:
        self.answers, self.calls = list(answers), []

    def __call__(self, method, url, headers, raw):
        self.calls.append((method, url, headers, None if raw is None else json.loads(raw)))
        status, body = self.answers.pop(0)
        return status, json.dumps(body).encode()


@pytest.fixture
def home(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    for name in ("GLYPHH_API_KEY", "GLYPHH_ADA_URL"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


@pytest.fixture
def api(monkeypatch, home):
    holder: List[Api] = []

    def use(*answers):
        holder.append(Api(*answers))
        return holder[-1]

    real = glyphh.client.Ada.__init__

    def init(self, url=None, key=None, **kw):
        real(self, url, key, transport=holder[-1], retry_deadline=0)

    monkeypatch.setattr(glyphh.client.Ada, "__init__", init)
    return use


def test_login_checks_the_key_then_keeps_it_and_the_address_0600(api, monkeypatch, capsys):
    fake = api((200, USAGE))
    monkeypatch.setattr("getpass.getpass", lambda prompt: "glyphh_ak_secret1234\n")
    assert cli.main(["login", "--url", ADA + "/"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out == {"logged_in": True, "key": "glyphh_ak_…1234", "url": ADA, "plan": "Free", "kept": str(credentials_path())}
    assert fake.calls[0][1] == f"{ADA}/v1/usage" and fake.calls[0][2]["authorization"] == "Bearer glyphh_ak_secret1234"
    assert read_key() == "glyphh_ak_secret1234" and stat.S_IMODE(credentials_path().stat().st_mode) == 0o600
    assert read_url() == ADA and json.loads(credentials_path().read_text()) == {"api_key": "glyphh_ak_secret1234", "url": ADA}
    fake = api((200, {"models": []}))  # later commands use the kept address
    assert cli.main(["models"]) == 0 and fake.calls[0][1] == f"{ADA}/v1/models"


def test_login_with_no_address_asks_for_it_and_a_pipe_is_told_how(api, monkeypatch, capsys):
    fake = api()
    monkeypatch.setattr("sys.stdin", io.StringIO("glyphh_ak_secret1234\n"))
    assert cli.main(["login", "--key-stdin"]) == 1  # stdin is the key's: nothing to ask on
    said = json.loads(capsys.readouterr().err)["error"]
    assert said["code"] == "E_CONFIG" and "glyphh login --url" in said["message"] and "GLYPHH_ADA_URL" in said["message"]
    assert fake.calls == [] and read_key() is None
    fake = api((200, USAGE))
    monkeypatch.setattr("sys.stdin", io.StringIO(f"{ADA}\n"))  # at a prompt, it asks
    monkeypatch.setattr("getpass.getpass", lambda prompt: "glyphh_ak_secret1234")
    assert cli.main(["login"]) == 0
    io_ = capsys.readouterr()
    assert json.loads(io_.out)["url"] == ADA and "Ada's address" in io_.err and "glyphh.ai" not in io_.err
    assert fake.calls[0][1] == f"{ADA}/v1/usage" and read_url() == ADA


def test_login_takes_the_address_from_the_environment_or_the_one_kept(api, monkeypatch, capsys):
    monkeypatch.setenv("GLYPHH_ADA_URL", "http://ada:8080")
    fake = api((200, USAGE))
    monkeypatch.setattr("sys.stdin", io.StringIO("glyphh_ak_first111\n"))
    assert cli.main(["login", "--key-stdin"]) == 0 and fake.calls[0][1] == "http://ada:8080/v1/usage"
    assert read_url() == "http://ada:8080"
    monkeypatch.delenv("GLYPHH_ADA_URL")
    fake = api((200, USAGE))  # a new key, the same place
    monkeypatch.setattr("sys.stdin", io.StringIO("glyphh_ak_second22\n"))
    assert cli.main(["login", "--key-stdin"]) == 0 and fake.calls[0][1] == "http://ada:8080/v1/usage"
    assert (read_key(), read_url()) == ("glyphh_ak_second22", "http://ada:8080")
    monkeypatch.setenv("GLYPHH_ADA_URL", "https://env.example")  # --url wins over the environment and the one kept
    fake = api((200, USAGE), (200, {"models": []}), (200, {"models": []}))
    monkeypatch.setattr("sys.stdin", io.StringIO("glyphh_ak_third333\n"))
    assert cli.main(["login", "--key-stdin", "--url", ADA]) == 0 and fake.calls[0][1] == f"{ADA}/v1/usage"
    assert read_url() == ADA
    assert cli.main(["models"]) == 0 and fake.calls[1][1] == "https://env.example/v1/models"  # the environment wins over the kept
    monkeypatch.delenv("GLYPHH_ADA_URL")
    assert cli.main(["models"]) == 0 and fake.calls[2][1] == f"{ADA}/v1/models"


def test_a_key_ada_refuses_is_never_kept(api, monkeypatch, capsys):
    api((401, {"error": {"code": "E_AUTH", "message": "That key is not valid."}}))
    monkeypatch.setattr("sys.stdin", io.StringIO("glyphh_ak_revoked\n"))
    assert cli.main(["login", "--key-stdin", "--url", ADA]) == 1
    assert json.loads(capsys.readouterr().err)["error"]["code"] == "E_AUTH" and read_key() is None and read_url() is None


def test_login_refuses_what_is_not_a_key(api, monkeypatch, capsys):
    fake = api()
    monkeypatch.setattr("sys.stdin", io.StringIO("sk-something\n"))
    assert cli.main(["login", "--key-stdin", "--url", ADA]) == 1
    assert "glyphh_ak_" in json.loads(capsys.readouterr().err)["error"]["message"] and fake.calls == []


def test_whoami_says_which_key_and_from_where_and_logout_forgets_it(api, monkeypatch, capsys):
    api()
    assert cli.main(["whoami"]) == 0 and json.loads(capsys.readouterr().out) == {"logged_in": False}
    save_key("glyphh_ak_keptabcd", url=ADA)
    api((200, USAGE))
    assert cli.main(["whoami"]) == 0
    assert json.loads(capsys.readouterr().out) == {"logged_in": True, "key": "glyphh_ak_…abcd", "from": str(credentials_path()), "url": ADA, "plan": "Free"}
    monkeypatch.setenv("GLYPHH_API_KEY", "glyphh_ak_fromenv9")  # the environment wins
    fake = api((200, USAGE), (200, {"models": []}))
    assert cli.main(["whoami"]) == 0 and json.loads(capsys.readouterr().out)["from"] == "GLYPHH_API_KEY"
    assert cli.main(["models"]) == 0 and fake.calls[1][2]["authorization"] == "Bearer glyphh_ak_fromenv9"
    capsys.readouterr()
    assert cli.main(["logout"]) == 0 and json.loads(capsys.readouterr().out)["logged_out"] is True and read_key() is None
    assert read_url() is None
    assert cli.main(["logout"]) == 0 and json.loads(capsys.readouterr().out)["logged_out"] is False


def test_a_command_with_no_address_says_how_to_set_it(api, capsys):
    fake = api()
    save_key("glyphh_ak_kept")  # kept by an older login, with no address beside it
    for command in (["models"], ["decide", "tickets", "{}"], ["whoami"], ["usage"]):
        assert cli.main(command) == 1
        said = json.loads(capsys.readouterr().err)["error"]
        assert said["code"] == "E_CONFIG" and "GLYPHH_ADA_URL" in said["message"] and "glyphh login --url" in said["message"]
    assert fake.calls == []


def test_help_names_no_glyphh_host(capsys):
    for argv in (["--help"], ["login", "--help"], ["whoami", "--help"]):
        with pytest.raises(SystemExit):
            cli.main(argv)
        text = capsys.readouterr().out
        assert "glyphh.ai" not in text and "Ada Cloud" not in text
        assert "GLYPHH_ADA_URL" in text or "address" in text
    with pytest.raises(SystemExit):
        cli.main(["login", "--help"])
    assert "--url" in capsys.readouterr().out


DECISION = {"outcome": "refund", "probabilities": {"refund": 0.9}, "expected_cost": 1.2, "ask": False, "receipts": [], "model": "tickets", "version": 3}


def test_decide_prints_the_apis_answer_on_the_kept_key(api, capsys, tmp_path):
    save_key("glyphh_ak_kept", url=ADA)
    fake = api((200, DECISION))
    case = tmp_path / "case.json"
    case.write_text('{"ticket": {"text": "charged twice"}}')
    assert cli.main(["decide", "tickets", f"@{case}", "--outputs", "kind,refund", "--facts"]) == 0
    assert json.loads(capsys.readouterr().out) == DECISION
    method, url, headers, body = fake.calls[0]
    assert (method, url, headers["authorization"]) == ("POST", f"{ADA}/v1/decide", "Bearer glyphh_ak_kept")
    assert body == {"model": "tickets", "data": {"ticket": {"text": "charged twice"}}, "outputs": ["kind", "refund"], "include": ["facts"]}


def test_beam_chains_models_from_a_hops_file(api, capsys, tmp_path):
    save_key("glyphh_ak_kept", url=ADA)
    answer = {"outcome": "billing", "p": 0.78, "ends": {"billing": 0.78, "fraud": 0.22}, "paths": [{"value": "billing", "p": 0.78, "trail_p": 0.62, "steps": ["card lost", "refund", "billing"]}], "lost": 0.04, "hops": [{"model": "tickets", "version": 1}, {"model": "routing", "version": 2}], "ada": "ada-1-0"}
    fake = api((200, answer))
    hops = tmp_path / "hops.json"
    hops.write_text('[{"model": "tickets", "role": "t.s.text", "fixed": {"t.s.plan": "pro"}}, {"model": "routing", "role": "t.w.text"}]')
    assert cli.main(["beam", "card lost", "--hops", f"@{hops}", "--width", "5", "--values", "billing,fraud", "--miss", "0.1"]) == 0
    assert json.loads(capsys.readouterr().out) == answer
    method, url, headers, body = fake.calls[0]
    assert (method, url, headers["authorization"]) == ("POST", f"{ADA}/v1/beam", "Bearer glyphh_ak_kept")
    assert body == {"start": "card lost", "hops": json.loads(hops.read_text()), "width": 5, "values": ["billing", "fraud"], "miss": 0.1}


def test_record_and_record_many(api, capsys, tmp_path):
    save_key("glyphh_ak_kept", url=ADA)
    done = {"run_id": "", "model": "tickets", "version": 1, "function": "record", "status": "done", "data": {"id": "p1", "precedents": 4}, "step": None, "prompt": None, "seconds": 0}
    fake = api((200, done), (200, {"ids": ["a", "b"], "added": 2, "replaced": 0, "precedents": 6}))
    assert cli.main(["record", "tickets", '{"a": 1}', "--outcome", "refund"]) == 0
    assert json.loads(capsys.readouterr().out)["data"] == {"id": "p1", "precedents": 4}
    assert fake.calls[0][3]["inputs"] == {"data": {"a": 1}, "outcome": "refund"}
    cases = tmp_path / "cases.jsonl"
    cases.write_text('{"data": {"a": 1}, "outcome": "x"}\n\n{"data": {"a": 2}, "outcome": "y"}\n')
    assert cli.main(["record-many", "tickets", str(cases)]) == 0
    assert json.loads(capsys.readouterr().out)["added"] == 2 and len(fake.calls[1][3]["cases"]) == 2


def test_cancel_stops_a_job_and_a_waited_job_shows_its_stage(api, capsys, monkeypatch):
    save_key("glyphh_ak_kept", url=ADA)
    base = {"id": "j1", "model": "tickets", "kind": "learn", "percent": 72.0, "args": {}, "result": None, "error": None}
    stopping = {**base, "state": "running", "stage": "cancelling"}
    fake = api((200, stopping))
    assert cli.main(["cancel", "j1"]) == 0
    assert json.loads(capsys.readouterr().out)["stage"] == "cancelling"
    assert fake.calls[0][:2] == ("POST", f"{ADA}/v1/jobs/j1/cancel")
    restating = {**base, "state": "running", "stage": "restating 41,000 of 52,000 precedents"}
    monkeypatch.setattr(glyphh.client, "_sleep", lambda _: None)
    api((200, restating), (200, {**base, "state": "done", "percent": 100.0, "result": {"tau": 1.0}}))
    assert cli.main(["job", "j1", "--wait"]) == 0
    assert "learn running 72% (restating 41,000 of 52,000 precedents)" in capsys.readouterr().err


def test_a_refusal_is_json_on_stderr_and_exit_1(api, capsys):
    save_key("glyphh_ak_kept", url=ADA)
    api((404, {"error": {"code": "E_MODEL_MISSING", "message": "No model tickets.", "trace_id": "t"}}))
    assert cli.main(["model", "tickets"]) == 1
    err = json.loads(capsys.readouterr().err)["error"]
    assert err["code"] == "E_MODEL_MISSING" and err["message"] == "No model tickets."


def test_delete_asks_for_the_name_again(api, capsys):
    fake = api()
    assert cli.main(["delete", "tickets", "--confirm", "ticket"]) == 1
    assert "--confirm tickets" in json.loads(capsys.readouterr().err)["error"]["message"] and fake.calls == []


def test_no_key_says_how(home, capsys):
    assert cli.main(["models"]) == 1
    assert "glyphh login" in json.loads(capsys.readouterr().err)["error"]["message"]


def test_a_bad_json_argument_is_a_usage_mistake(home, capsys):
    with pytest.raises(SystemExit) as caught:
        cli.main(["decide", "tickets", "{not json"])
    assert caught.value.code == 2 and "not JSON" in capsys.readouterr().err
