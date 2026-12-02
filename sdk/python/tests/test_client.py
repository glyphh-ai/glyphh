"""The client against the contract's fixtures (contract/fixtures.json, as a real Ada Cloud answered them): every
request as Ada expects it, every answer read right, every refusal its typed AdaError; jobs waited for with their
progress; what may be sent again, sent again, and nothing else."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import validate

import glyphh
import glyphh.client
from glyphh import (
    Ada,
    AdaError,
    AdaTimeoutError,
    AuthError,
    Beam,
    BusyError,
    Decision,
    FewRolesError,
    Job,
    JobFailedError,
    LimitError,
    ModelMissingError,
    RateError,
    Result,
    SpecError,
    SpecReadingError,
    UnavailableError,
    Usage,
)

ROOT = Path(__file__).parents[3]
CONTRACT = json.loads((ROOT / "contract" / "contract.json").read_text())
FIXTURES = json.loads((ROOT / "contract" / "fixtures.json").read_text())
URL = "https://ada.test"
#: The hosts of the service that is shut down, spelled in parts so that no file of the package (the sdist carries
#: these tests) holds one whole.
OLD_HOSTS = tuple(f"{name}.glyphh.ai" for name in ("ada", "api", "platform"))


class Fake:
    """Ada, answering from a script of (status, body) or (status, body, headers); an exception is raised. A body
    that is bytes is sent as it is."""

    def __init__(self, *answers):
        self.answers, self.calls = list(answers), []

    def __call__(self, method, url, headers, body):
        sent = body
        if body:
            try:
                sent = json.loads(body)
            except ValueError:
                sent = body
        self.calls.append((method, url, dict(headers), sent))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        status, content, *got = answer
        return (status, content if isinstance(content, bytes) else json.dumps(content).encode(), *got)


def case(name):
    return next(c for c in FIXTURES["cases"] if c["name"] == name)


def answered(name):
    c = case(name)
    return (c["response"]["status"], c["response"]["body"], c["response"].get("headers", {}))


def ada(*answers, **options):
    fake = Fake(*answers)
    return Ada(URL + "/", "glyphh_ak_test", transport=fake, **options), fake


def paths(fake):
    return [(c[0], c[1].removeprefix(URL)) for c in fake.calls]


@pytest.fixture
def clock(monkeypatch):
    """No real waiting: the client's sleeps recorded, its clock moved by them."""
    slept, now = [], [0.0]

    def sleep(seconds):
        slept.append(seconds)
        now[0] += seconds

    monkeypatch.setattr(glyphh.client, "_sleep", sleep)
    monkeypatch.setattr(glyphh.client, "_now", lambda: now[0])
    return slept


def job(state, kind="learn", percent=None, **more):
    body = {
        "id": "j1",
        "model": "tickets",
        "kind": kind,
        "state": state,
        "percent": percent if percent is not None else (100.0 if state == "done" else 0.0),
        "args": {},
        "result": None,
        "error": None,
        "created_at": "2026-10-22 04:18:43+00:00",
        "started_at": None,
        "finished_at": None,
        "made_by": "u1",
    }
    body.update(more)
    validate(body, CONTRACT["job"])
    return body


# the contract


def test_the_contract_is_5_the_sdks_and_every_fixture_is_its_schemas():
    assert CONTRACT["contract"] == FIXTURES["contract"] == glyphh.SUPPORTED_CONTRACT == 5
    assert {"decision", "beam", "usage", "job", "answer", "result", "error", "ada_versions", "model", "models", "versions", "upgrade", "backtest"} <= set(CONTRACT)
    assert {"Glyphh-Contract", "Glyphh-Ada", "Glyphh-Ada-Notice"} == set(CONTRACT["headers"])
    for c in FIXTURES["cases"]:
        if c["schema"]:
            validate(c["response"]["body"], CONTRACT[c["schema"]])
        if c.get("data_schema"):
            validate(c["response"]["body"]["data"], CONTRACT[c["data_schema"]])
        if c.get("result_schema"):
            validate(c["response"]["body"]["result"], CONTRACT[c["result_schema"]])
        if c["response"]["status"] >= 400:
            assert c["schema"] == "error" and c["response"]["body"]["error"]["code"] in CONTRACT["codes"]
        for header in c["response"].get("headers", {}):
            assert header == header.lower(), (c["name"], header)
    # every Ada refusal is typed, and names the latest stable as its fix
    for code in ("E_ADA_UNKNOWN", "E_ADA_RETIRED", "E_ADA_DEPRECATED", "E_ADA_BETA", "E_ADA_UNAVAILABLE"):
        assert code in CONTRACT["codes"] and issubclass(glyphh.errors.TYPED[code], glyphh.AdaVersionError)
    current = next(c for c in FIXTURES["cases"] if c["name"] == "the Ada versions")["response"]["body"]
    assert set(glyphh.SUPPORTED_ADA) == {v["name"] for v in current["versions"]} and current["latest_stable"] == "ada-1-0"


# models


def test_a_model_is_made_from_its_spec_and_written_once():
    c = case("a model made from its spec")
    client, fake = ada(answered(c["name"]))
    name = c["request"]["body"]["name"]
    m = client.create_model(name, c["request"]["body"]["spec"])
    assert m.name == name and m.created == c["response"]["body"] and m.created["version"] == 1
    method, url, headers, body = fake.calls[0]
    assert (method, url, body) == ("POST", f"{URL}/v1/models", c["request"]["body"])
    assert headers["authorization"] == "Bearer glyphh_ak_test" and len(headers["idempotency-key"]) == 32
    client, fake = ada((200, {"models": [{"name": "tickets"}]}), (200, {"name": "tickets", "deleted": True}), (200, {"version": 1, "spec": {"a": 1}}))
    assert client.models() == [{"name": "tickets"}]
    assert client.model("tickets").delete()["deleted"]
    assert client.model("tickets").spec() == {"a": 1}
    assert paths(fake) == [("GET", "/v1/models"), ("DELETE", "/v1/models/tickets?confirm=tickets"), ("GET", "/v1/models/tickets")]


# deciding


def test_a_decision_from_v1_decide_reads_as_3_0s_result_too():
    c = case("a decision")
    client, fake = ada(answered(c["name"]))
    sent = c["request"]["body"]
    d = client.decide("tickets", sent["data"], include=["facts"], clearance=0.5)
    assert isinstance(d, Decision) and fake.calls[0][3] == sent and fake.calls[0][1] == f"{URL}/v1/decide"
    body = c["response"]["body"]
    assert (d.outcome, d.probabilities, d.ask, d.model, d.version, d.ada) == (body["outcome"], body["probabilities"], False, "tickets", body["version"], "ada-1-0")
    assert d.receipts == body["receipts"] and d.facts == body["facts"] and d.outputs is None
    assert d.done and d.status == "done" and not d.waiting and d.data == body


def test_a_decision_that_asks_and_one_of_several_outputs():
    asks, several = case("a decision that asks a person"), case("a decision of several outputs")
    client, fake = ada(answered(asks["name"]), answered(several["name"]))
    d = client.model("tickets").decide(asks["request"]["body"]["data"])
    assert d.ask and d.outcome == asks["response"]["body"]["outcome"]
    both = client.decide("routing", several["request"]["body"]["data"], outputs=["team", "urgent"])
    assert set(both.outputs) == {"team", "urgent"} and both.outputs["team"].outcome == "billing"
    assert both.outputs["team"].model == "routing" and not both.ask and both.outcome is None
    assert both.ada == both.outputs["team"].ada == "ada-1-0"
    assert fake.calls[1][3] == several["request"]["body"]


def test_a_beam_chains_models_and_is_a_read():
    c = case("a beam")
    client, fake = ada(answered(c["name"]))
    sent = c["request"]["body"]
    b = client.beam(sent["start"], sent["hops"], width=5, values=["billing", "fraud", "support"], miss=0.1, clearance=0.5)
    assert isinstance(b, Beam) and fake.calls[0][3] == sent and fake.calls[0][1] == f"{URL}/v1/beam"
    body = c["response"]["body"]
    assert (b.outcome, b.p, b.ends, b.lost, b.ada) == ("billing", 0.78, body["ends"], 0.04, "ada-1-0")
    assert b.paths == body["paths"] and b.paths[0]["steps"][0] == sent["start"] and b.paths[0]["trail_p"] <= b.paths[0]["p"]
    assert [h["model"] for h in b.hops] == ["tickets", "routing"] and b.data == body
    # the options not given are not sent; a beam that arrives nowhere reads as None, 0.0
    client, fake = ada((200, {"outcome": None, "p": 0.0, "ends": {}, "paths": [], "lost": 1.0, "hops": [{"model": "tickets", "version": 1}], "ada": "ada-1-0"}))
    none = client.beam("card lost", [{"model": "tickets", "role": "t.s.text"}])
    assert fake.calls[0][3] == {"start": "card lost", "hops": [{"model": "tickets", "role": "t.s.text"}]}
    assert (none.outcome, none.p, none.ends, none.paths, none.lost) == (None, 0.0, {}, [], 1.0)
    # a hop naming a model the key does not own is refused as a decide is
    refused = case("a beam through a model the key does not own")
    client, _ = ada(answered(refused["name"]))
    with pytest.raises(ModelMissingError) as caught:
        client.beam("card lost", refused["request"]["body"]["hops"])
    assert (caught.value.code, caught.value.status) == ("E_MODEL_MISSING", 404)
    assert "beam" in glyphh.client.READS


def test_typed_outputs_read_in_their_own_terms():
    body = {
        "model": "tickets",
        "version": 2,
        "ada": "ada-1-2-beta",
        "outputs": {
            "urgent": {"outcome": "true", "probabilities": {"true": 0.9, "false": 0.1}, "ask": False, "p": 0.9},
            "refund": {"outcome": "45", "probabilities": {"45": 1.0}, "ask": False, "value": 41.5, "applies": True},
            "severity": {"outcome": None, "probabilities": {}, "ask": False, "applies": False},
            "tags": {"outcome": ["web", "gold"], "probabilities": {"web": 0.9, "gold": 0.8}, "ask": False},
        },
    }
    d = Decision.of(body).outputs
    assert d["urgent"].p == 0.9 and d["refund"].value == 41.5 and d["refund"].applies
    assert d["severity"].applies is False and d["severity"].outcome is None
    assert d["tags"].outcome == ["web", "gold"] and d["tags"].p is None and d["tags"].applies is None


# jobs


def test_an_import_goes_to_its_upload_link_then_is_waited_for_with_progress(tmp_path, clock):
    waiting, queued, done = (answered(n) for n in ("an import, waiting for its file", "the import's file, sent to its upload link", "an import, done"))
    running = (200, {**done[1], "state": "running", "percent": 40.0, "result": None})
    client, fake = ada(waiting, queued, running, done)
    history = tmp_path / "history.jsonl"
    history.write_bytes(b'{"data": {}, "outcome": "keep"}\n')
    seen = []
    j = client.model("tickets").import_file(history, on_progress=seen.append)
    assert isinstance(j, Job) and j.done and j.result == done[1]["result"]
    assert [(s.state, s.percent) for s in seen] == [("queued", 0.0), ("running", 40.0), ("done", 100.0)]
    upload = waiting[1]["upload"]["url"]
    assert [(c[0], c[1]) for c in fake.calls] == [("POST", f"{URL}/v1/models/tickets/imports"), ("PUT", upload), ("GET", f"{URL}/v1/jobs/{done[1]['id']}"), ("GET", f"{URL}/v1/jobs/{done[1]['id']}")]
    assert fake.calls[0][3] == {"format": "jsonl", "partial": False, "learn": True} and "idempotency-key" in fake.calls[0][2]
    put = fake.calls[1]
    assert put[3] == history.read_bytes() or put[3] == json.loads(history.read_bytes())
    assert "authorization" not in put[2] and put[2]["content-type"] == "application/octet-stream"
    assert clock == [0.25, 0.5]


def test_an_import_of_bytes_says_its_format_and_mapping():
    client, fake = ada(answered("an import, waiting for its file"), answered("the import's file, sent to its upload link"))
    j = client.model("routing").import_file(b"product,team\napp,billing\n", format="csv", mapping={"product": "t.w.product", "team": "outcome.team"}, partial=True, learn=False, wait=False)
    assert j.state == "queued" and fake.calls[1][3] == b"product,team\napp,billing\n"
    assert fake.calls[0][3] == {"format": "csv", "mapping": {"product": "t.w.product", "team": "outcome.team"}, "partial": True, "learn": False}
    for source in (b"x", "cases.txt"):
        with pytest.raises(AdaError) as caught:
            client.model("routing").import_file(source)
        assert caught.value.code == "E_INVALID"
    assert len(fake.calls) == 2


def test_an_export_is_waited_for_and_its_file_written(tmp_path, clock):
    done = answered("an export, done, with its download link")
    client, fake = ada((202, job("queued", "export", args={"format": "ada_sqlite"})), done, (200, b"PK\x03\x04zip"))
    out = tmp_path / "tickets.zip"
    j = client.model("tickets").export(format="ada_sqlite", to=out)
    assert j.done and j.download == done[1]["download"] and out.read_bytes() == b"PK\x03\x04zip"
    assert fake.calls[0][3] == {"format": "ada_sqlite"} and fake.calls[2][1] == done[1]["download"]["url"]
    assert "authorization" not in fake.calls[2][2]
    with pytest.raises(AdaError):
        client.download(Job.of(job("running", "export")))


def test_a_backtest_and_tuning_by_versions(clock):
    bt = answered("a backtest, done")
    live = answered("a settings change, live at once")
    reencode = {"version": 3, "active": False, "job": job("queued", "reencode")}
    client, fake = ada(
        (202, job("queued", "backtest")),
        bt,
        (200, {"version": 1, "settings": {"k": 15}}),
        live,
        (200, reencode),
        (200, job("done", "reencode", result={"store": "made"})),
        (200, {"versions": [{"version": 1, "active": False}, {"version": 2, "active": True}]}),
        (200, {"version": 1, "active": True, "job": None}),
        (200, {"version": 4, "active": True, "job": None}),
    )
    m = client.model("tickets")
    j = m.backtest([{"settings": {"word_evidence": 0}, "name": "no word evidence"}], holdout={"newest": 40})
    assert j.done and j.result["candidates"][0]["accuracy"] == bt[1]["result"]["candidates"][0]["accuracy"]
    assert fake.calls[0][3] == {"candidates": [{"settings": {"word_evidence": 0}, "name": "no word evidence"}], "holdout": {"newest": 40}}
    assert m.settings() == {"version": 1, "settings": {"k": 15}}
    assert m.settings({"word_evidence": 0}, note="why", backtest=j.id) == {"version": 2, "active": True, "job": None}
    assert fake.calls[3][3] == {"changes": {"word_evidence": 0}, "note": "why", "backtest": j.id}
    changed = m.settings({"word_weights": False})
    assert changed["version"] == 3 and isinstance(changed["job"], Job) and changed["job"].done
    assert [v["version"] for v in m.versions()] == [1, 2]
    assert m.activate(1)["active"]
    assert m.set_spec({"name": "tickets"}, note="a cost")["version"] == 4
    assert paths(fake) == [
        ("POST", "/v1/models/tickets/backtest"),
        ("GET", "/v1/jobs/j1"),
        ("GET", "/v1/models/tickets/settings"),
        ("PATCH", "/v1/models/tickets/settings"),
        ("PATCH", "/v1/models/tickets/settings"),
        ("GET", "/v1/jobs/j1"),
        ("GET", "/v1/models/tickets/versions"),
        ("POST", "/v1/models/tickets/versions/1/activate"),
        ("PUT", "/v1/models/tickets/spec"),
    ]
    assert all("idempotency-key" in c[2] for c in fake.calls if c[0] != "GET")


def test_a_job_is_cancelled_and_says_what_it_is_doing(clock):
    running = job("running", percent=72.0, stage="restating 41,000 of 52,000 precedents")
    stopping = job("running", percent=72.0, stage="cancelling")
    error = {"code": "E_CANCELLED", "message": "Cancelled by u1. The model is as it was before this learn.", "by": "u1"}
    stopped = job("failed", percent=72.0, stage=None, error=error)
    client, fake = ada((200, running), (200, stopping), (200, stopped), (200, stopped))
    seen = client.job("j1")
    assert (seen.stage, seen.cancelled) == ("restating 41,000 of 52,000 precedents", False)
    asked = client.cancel_job(seen)
    assert asked.stage == "cancelling" and not asked.ended
    with pytest.raises(JobFailedError) as caught:
        client.wait("j1")
    assert caught.value.code == "E_CANCELLED"
    again = client.cancel_job("j1")
    assert again.cancelled and again.stage is None and again.error["by"] == "u1"
    assert paths(fake) == [
        ("GET", "/v1/jobs/j1"),
        ("POST", "/v1/jobs/j1/cancel"),
        ("GET", "/v1/jobs/j1"),
        ("POST", "/v1/jobs/j1/cancel"),
    ]
    client, _ = ada((409, {"error": {"code": "E_JOB_ENDED", "message": "This job has already ended (done).", "trace_id": "t"}}))
    with pytest.raises(AdaError) as ended:
        client.cancel_job("j1")
    assert (ended.value.code, ended.value.status) == ("E_JOB_ENDED", 409)


def test_a_job_that_fails_and_one_that_outlasts_the_wait(clock):
    failed = job("failed", error={"code": "E_SPEC", "message": "Too few graded precedents.", "path": "output"})
    client, _ = ada((202, job("queued")), (200, failed))
    with pytest.raises(JobFailedError) as caught:
        client.model("tickets").learn_job()
    assert (caught.value.code, caught.value.message, caught.value.detail["path"]) == ("E_SPEC", "Too few graded precedents.", "output")
    assert caught.value.detail["job"]["state"] == "failed"
    client, _ = ada(*[(200, job("running", percent=10.0))] * 20)
    with pytest.raises(AdaTimeoutError) as late:
        client.wait("j1", timeout=5)
    assert late.value.code == "E_TIMEOUT" and late.value.detail == {"job": "j1"}
    client, fake = ada((202, job("queued", "calibrate")))
    assert client.model("tickets").calibrate(wait=False).state == "queued" and paths(fake) == [("POST", "/v1/models/tickets/calibrate")]


# cases


def test_record_many_sends_a_thousand_a_request_each_made_once():
    def got(n, total):
        return (200, {"ids": [f"i{k}" for k in range(n)], "added": n, "replaced": 0, "precedents": total})

    client, fake = ada(got(1000, 1000), got(1000, 2000), got(500, 2500))
    total = client.model("tickets").record_many(({"data": {"n": i}, "outcome": "keep"} for i in range(2500)), idempotency_key="load-1")
    assert (total["added"], total["precedents"], len(total["ids"])) == (2500, 2500, 2500)
    assert [len(c[3]["cases"]) for c in fake.calls] == [1000, 1000, 500]
    assert [c[2]["idempotency-key"] for c in fake.calls] == ["load-1", "load-1.1", "load-1.2"]
    client, fake = ada((200, {"id": "a1", "value": "keep"}), (200, {"id": "a1", "forgotten": True}))
    client.model("tickets").grade("a1", "keep", output="team")
    client.model("tickets").forget("a1")
    assert paths(fake) == [("POST", "/v1/models/tickets/grade"), ("DELETE", "/v1/models/tickets/precedents/a1")]
    assert fake.calls[0][3] == {"id": "a1", "value": "keep", "output": "team"}


# refusals


@pytest.mark.parametrize(
    ("name", "error"),
    [
        ("a wrong key", AuthError),
        ("a model that is not there", ModelMissingError),
        ("a spec that reads a role another way", SpecReadingError),
        ("cases past the plan's precedents", LimitError),
        ("past the plan's month of requests", LimitError),
        ("past the plan's calls a second", RateError),
        ("a big model asked with few of its roles", FewRolesError),
        ("another import open on the model", BusyError),
    ],
)
def test_a_refusal_is_its_typed_error(name, error):
    c = case(name)
    client, fake = ada(answered(name), retry_deadline=0)
    with pytest.raises(error) as caught:
        client._call(c["request"]["method"], c["request"]["path"], c["request"]["body"])
    err, sent = caught.value, c["response"]["body"]["error"]
    assert isinstance(err, AdaError) and (err.code, err.status, err.message) == (sent["code"], c["response"]["status"], sent["message"])
    assert err.detail == {k: v for k, v in sent.items() if k not in ("code", "message")} and err.trace_id == sent["trace_id"]
    assert len(fake.calls) == 1
    if name == "cases past the plan's precedents":
        assert (err.reason, err.used, err.max, err.upgrade, err.resets_at) == ("precedents", 995, 1000, None, None)
    if name == "past the plan's month of requests":
        assert (err.reason, err.plan, err.upgrade) == ("requests", "Free", "Basic")
        assert (err.used, err.max, err.resets_at) == (sent["used"], sent["max"], sent["resets_at"]) and err.max == 5_000
    if error is RateError:
        assert err.retry_after == float(c["response"]["headers"]["retry-after"]) == sent["retry_after"] and err.max == 5
    if error is SpecReadingError:
        assert isinstance(err, SpecError) and err.path is None


def test_an_answer_that_is_not_json_or_has_no_code_and_ada_unreachable():
    with pytest.raises(AdaError) as caught:
        Ada(URL, "k", transport=lambda *a: (502, b"<html>bad gateway</html>"), retry_deadline=0).models()
    assert (caught.value.code, caught.value.status) == ("E_RUNTIME", 502)

    def gone(*a):
        raise OSError("no route to host")

    with pytest.raises(AdaError) as caught:
        Ada(URL, "k", transport=gone, retry_deadline=0).models()
    assert caught.value.code == "E_UNREACHABLE"
    for status, code in ((401, "E_AUTH"), (402, "E_LIMIT"), (404, "E_NOT_FOUND"), (429, "E_RATE")):
        with pytest.raises(AdaError) as caught:
            Ada(URL, "k", transport=lambda *a, s=status: (s, b"{}"), retry_deadline=0).models()
        assert caught.value.code == code


# what is sent again


def test_a_write_carrying_its_key_is_sent_again_with_the_same_key_and_body(clock):
    client, fake = ada(
        (503, {"error": {"code": "E_UNAVAILABLE", "message": "Ada is unreachable for a moment: try again."}}),
        (504, {"error": {"code": "E_TIMEOUT", "message": "No answer within 30 seconds: try again."}}),
        (200, {"ids": ["a"], "added": 1, "replaced": 0, "precedents": 1}),
    )
    client.model("tickets").record_many([{"data": {"a": 1}}])
    assert len(fake.calls) == 3 and len({c[2]["idempotency-key"] for c in fake.calls}) == 1
    assert len({json.dumps(c[3]) for c in fake.calls}) == 1 and len(clock) == 2


def test_a_read_is_sent_again_and_a_3_0_write_without_a_key_is_not(clock):
    q = case("a query through POST /v1/runs, as SDK 3.0 calls it")
    client, fake = ada(OSError("reset"), (502, {}), answered(q["name"]))
    r = client.model("tickets").query(q["request"]["body"]["inputs"]["data"])
    assert isinstance(r, Result) and r.data == q["response"]["body"]["data"] and len(fake.calls) == 3
    assert 0.125 <= clock[0] <= 0.25 and 0.25 <= clock[1] <= 0.5
    client, fake = ada(OSError("reset"))
    with pytest.raises(AdaError) as caught:
        client.model("tickets").record({"a": 1}, "keep")
    assert caught.value.code == "E_UNREACHABLE" and len(fake.calls) == 1


def test_too_many_requests_waits_as_retry_after_says_then_raises(clock):
    rate = (429, {"error": {"code": "E_RATE", "message": "Too many requests a second."}}, {"Retry-After": "3"})
    client, fake = ada(rate, answered("a decision"))
    assert client.decide("tickets", {}).outcome and clock == [3.0]
    client, fake = ada(*[rate] * 5, retry_deadline=7)
    with pytest.raises(glyphh.RateError) as caught:
        client.model("tickets").record({"a": 1})
    assert caught.value.retry_after == 3.0 and len(fake.calls) == 3


# SDK 3.0's calls, through POST /v1/runs


def test_3_0s_calls_name_their_functions_and_a_long_learn_is_waited_for(clock):
    q = case("a query through POST /v1/runs, as SDK 3.0 calls it")
    body = q["response"]["body"]
    client, fake = ada(*[(200, body)] * 6)
    m = client.model("tickets")
    validate(m.query(q["request"]["body"]["inputs"]["data"]).data, CONTRACT["answer"])
    m.record({"a": 1}, "keep")
    m.record({"a": 1}, outcomes={"team": "billing"}, ts=5.0)
    m.facts({"a": 1}, top=2, clearance=0.5)
    m.probabilities({"a": 1}, output="team")
    m.call("decide", {"data": {"a": 1}})
    sent = [(c[3]["function"], c[3]["inputs"], c[3].get("clearance")) for c in fake.calls]
    assert sent == [
        ("query", q["request"]["body"]["inputs"], None),
        ("record", {"data": {"a": 1}, "outcome": "keep"}, None),
        ("record", {"data": {"a": 1}, "ts": 5.0, "outcomes": {"team": "billing"}}, None),
        ("facts", {"data": {"a": 1}, "top": 2}, 0.5),
        ("probabilities", {"data": {"a": 1}, "output": "team"}, None),
        ("decide", {"data": {"a": 1}}, None),
    ]
    still = {**body, "function": "learn", "data": {"job": job("running", percent=60.0)}}
    client, fake = ada((200, still), (200, job("done", result={"precedents": 12, "tau": 0.4})))
    r = client.model("tickets").learn(sample=50)
    assert r.done and r.data == {"precedents": 12, "tau": 0.4} and fake.calls[0][3]["inputs"] == {"sample": 50}


# the address and the key


@pytest.fixture
def bare(monkeypatch, tmp_path):
    """Nothing configured: no environment, nothing kept on this machine."""
    for name in ("GLYPHH_ADA_URL", "GLYPHH_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    return tmp_path


def test_the_key_comes_from_the_argument_the_environment_or_what_login_kept(bare, monkeypatch):
    with pytest.raises(AdaError) as caught:
        Ada(URL)
    assert caught.value.code == "E_CONFIG" and "GLYPHH_API_KEY" in caught.value.message
    assert "glyphh login" in caught.value.message
    glyphh.credentials.save_key("glyphh_ak_kept")  # what glyphh login keeps
    assert Ada(URL).key == "glyphh_ak_kept"
    monkeypatch.setenv("GLYPHH_API_KEY", "glyphh_ak_env")
    assert Ada(URL).key == "glyphh_ak_env" and Ada(URL, "glyphh_ak_given").key == "glyphh_ak_given"


def test_no_address_is_built_in_none_set_is_a_clear_error(bare):
    assert not hasattr(glyphh, "DEFAULT_URL") and not hasattr(glyphh.client, "DEFAULT_URL")
    assert "DEFAULT_URL" not in glyphh.__all__
    for make in (lambda: Ada(key="glyphh_ak_x"), lambda: Ada(), lambda: Ada(url="", key="glyphh_ak_x")):
        with pytest.raises(AdaError) as caught:
            make()
        said = caught.value.message
        assert caught.value.code == "E_CONFIG" and type(caught.value) is AdaError
        assert "GLYPHH_ADA_URL" in said and "url=" in said and "glyphh login --url" in said
        assert "glyphh.ai" not in said
    glyphh.credentials.save_key("glyphh_ak_kept")  # a key kept by an older glyphh login, with no address beside it
    with pytest.raises(AdaError) as caught:
        Ada()
    assert caught.value.code == "E_CONFIG" and "GLYPHH_ADA_URL" in caught.value.message
    with pytest.raises(AdaError) as caught:
        Ada("ada.example.com", "glyphh_ak_x")  # not an address a request can go to
    assert caught.value.code == "E_CONFIG" and "https://" in caught.value.message


def test_the_address_is_the_argument_then_the_environment_then_what_login_kept(bare, monkeypatch):
    glyphh.credentials.save_key("glyphh_ak_kept", url="https://kept.example/")  # glyphh login --url
    assert glyphh.credentials.read_url() == "https://kept.example"
    kept = Ada()
    assert (kept.url, kept.key) == ("https://kept.example", "glyphh_ak_kept")
    monkeypatch.setenv("GLYPHH_ADA_URL", "http://ada:8080/")  # the environment wins over what is kept
    assert Ada().url == "http://ada:8080"
    assert Ada("https://given.example/").url == "https://given.example"  # the argument wins over both
    assert Ada(url="https://given.example").url == "https://given.example"
    monkeypatch.setenv("GLYPHH_ADA_URL", "")  # set to nothing is not set
    assert Ada().url == "https://kept.example"
    monkeypatch.setenv("GLYPHH_API_KEY", "glyphh_ak_env")  # a key from the environment still finds the kept address
    assert (Ada().url, Ada().key) == ("https://kept.example", "glyphh_ak_env")
    client = Ada(transport=Fake((200, {"models": []})), retry_deadline=0)
    client.models()
    assert client._send.calls[0][1] == "https://kept.example/v1/models"


def test_nothing_in_the_package_names_a_glyphh_host():
    """What is built into the wheel and the sdist: the module, its README and its pyproject."""
    package = Path(glyphh.__file__).parent
    built = [*sorted(package.rglob("*.py")), ROOT / "sdk/python/README.md", ROOT / "sdk/python/pyproject.toml"]
    assert len(built) > 6
    for path in built:
        text = path.read_text()
        for host in OLD_HOSTS:
            assert host not in text, (path.name, host)
        assert path.suffix == ".md" or "DEFAULT_URL" not in text, path.name  # the README says it is gone


def test_usage_is_typed_in_the_servers_shape():
    c = case("the org's usage")
    client, fake = ada(answered("the org's usage"))
    usage = client.usage()
    assert isinstance(usage, Usage) and paths(fake) == [("GET", "/v1/usage")]
    sent = c["response"]["body"]
    assert (usage.plan, usage.month, usage.resets_at, usage.models) == (sent["plan"], sent["month"], sent["resets_at"], sent["models"])
    assert (usage.precedents.used, usage.precedents.max) == (sent["precedents"]["used"], 1000)
    r = usage.requests
    assert (r.used, r.max, r.over, r.overage, usage.requests_per_second) == (sent["requests"]["used"], 5_000, 0, False, 5)
    assert usage["plan"] == "Free" and usage.data == sent  # reads as the answer's dict too
    assert usage.ada is not None and usage.ada.latest_stable == "ada-1-0" and {v.name: v.models for v in usage.ada} == {"ada-1-1-beta": 0, "ada-1-0": 3}
    assert Usage.of({k: v for k, v in sent.items() if k != "ada"}).ada is None  # a contract 4 server
    # Team past its month, metered; Enterprise, by contract: no caps
    team = {**sent, "plan": "Team", "requests": {"used": 5_012_345, "max": 5_000_000, "over": 12_345, "overage": True}, "requests_per_second": 200}
    enterprise = {**sent, "plan": "Enterprise", "precedents": {"used": 9, "max": None}, "requests": {"used": 3, "max": None, "over": 0, "overage": False}, "requests_per_second": None}
    for body in (team, enterprise):
        validate(body, CONTRACT["usage"])
    client, _ = ada((200, team), (200, enterprise))
    t, e = client.usage(), client.usage()
    assert (t.requests.over, t.requests.overage, t.requests_per_second) == (12_345, True, 200)
    assert (e.precedents.max, e.requests.max, e.requests_per_second) == (None, None, None)


def test_a_rate_refusal_without_the_header_waits_as_its_body_says(clock):
    body = {"error": {"code": "E_RATE", "message": "Your plan allows 5 Ada calls a second: try again in 2 seconds.", "retry_after": 2, "reason": "rate", "max": 5}}
    client, fake = ada((429, body), answered("a decision"))
    assert client.decide("tickets", {}).outcome and clock == [2.0]


def test_retry_after_as_a_date_and_a_transport_that_answers_no_headers(clock):
    assert glyphh.client._retry_after("Wed, 21 Oct 2015 07:28:00 GMT") == 0.0
    assert glyphh.client._retry_after("1.5") == 1.5 and glyphh.client._retry_after("soon") is None
    client, _ = ada((200, {"models": []}))
    assert client.models() == []


def test_the_docs_say_ada_is_where_you_run_it():
    """What a user and Claude read: Ada, an API key, and an address that is theirs to set (Ada Cloud is shut down, so
    no doc gives a Glyphh host to call). No doc, skill or manifest names what Glyphh no longer is."""
    assert "shut down" in (ROOT / "README.md").read_text()  # the one place the old hosts are still named
    for doc in ("sdk/python/README.md", "sdk/typescript/README.md", "plugins/glyphh/skills/ada/SKILL.md", "plugins/glyphh/skills/glyphh-cli/SKILL.md"):
        text = (ROOT / doc).read_text()
        assert "GLYPHH_ADA_URL" in text, doc
        for host in OLD_HOSTS:
            assert host not in text, (doc, host)
    assert "glyphh.ai" not in (ROOT / "plugins/glyphh/.mcp.json").read_text()
    docs = [
        ROOT / "README.md",
        ROOT / "CONTRIBUTING.md",
        ROOT / "sdk/python/README.md",
        ROOT / "sdk/typescript/README.md",
        ROOT / "plugins/glyphh/README.md",
        ROOT / "plugins/glyphh/.claude-plugin/plugin.json",
        ROOT / ".claude-plugin/marketplace.json",
        *sorted((ROOT / "plugins/glyphh/skills").rglob("*.md")),
    ]
    for path in docs:
        text = path.read_text()
        for gone in ("self-host", "Self-host", "install.sh", "runtime key", "model.py", "glyphh.app", "licence key", "license key", "glyphh bot", "glyphh.bots", "HostedBots", "Runtime", "glyphh-memory", "Pipedream"):
            assert gone not in text, (path.name, gone)
    assert "Labs project" in (ROOT / "README.md").read_text() and "Apache-2.0" in (ROOT / "README.md").read_text()
    assert "GLYPHH_API_KEY" in (ROOT / "sdk/python/README.md").read_text()
    assert glyphh.__version__ == "5.0.0"
    for doc in ("sdk/python/README.md", "sdk/typescript/README.md", "plugins/glyphh/skills/ada/SKILL.md"):
        text = (ROOT / doc).read_text()
        assert "ada-1-0" in text and "upgrade" in text, doc


# Ada versions (contract 5)


def test_the_ada_versions_are_listed_typed():
    c = case("the Ada versions")
    client, fake = ada(answered(c["name"]))
    found = client.ada.versions()
    assert paths(fake) == [("GET", "/v1/ada")] and isinstance(found, glyphh.AdaVersions)
    assert (found.latest_stable, found.contract, len(found)) == ("ada-1-0", 5, 2)
    beta, stable = found
    assert (beta.name, beta.kernel, beta.status, beta.beta, beta.open, beta.changes_answers, beta.models) == ("ada-1-1-beta", "3.13.0", "beta", True, True, True, 1)
    assert (stable.name, stable.status, stable.deprecated, stable.ends, stable.released) == ("ada-1-0", "stable", None, None, "2026-10-22")
    assert found.get("ada-1-0") is stable and found.get("ada-9-9") is None and stable["kernel"] == "3.12.2"
    moved = {**c["response"]["body"], "versions": [{**c["response"]["body"]["versions"][1], "name": "ada-1-1", "aliases": ["ada-1-1-beta"]}]}
    client, _ = ada((200, moved))
    assert client.ada.versions().get("ada-1-1-beta").name == "ada-1-1"  # a promoted beta's name resolves
    client, _ = ada((200, c["response"]["body"]))
    assert client.ada.latest_stable() == "ada-1-0"


def test_a_model_carries_its_ada_on_its_info_and_on_each_version():
    info, listed, versions = case("a model and its Ada"), case("the org's models, each with its Ada"), case("a model's versions, each with its Ada")
    client, fake = ada(answered(info["name"]), answered(listed["name"]), answered(versions["name"]))
    m = client.model("tickets")
    i = m.info()
    assert isinstance(i, glyphh.ModelInfo) and isinstance(i, dict) and i == info["response"]["body"]  # a dict, as in 3.2
    assert (i.name, i.version, i.ada, i.ada_status, i.ada_notice) == ("tickets", 4, "ada-1-1-beta", "beta", None)
    assert [(x.name, x.ada) for x in client.models()] == [("routing", "ada-1-0"), ("tickets", "ada-1-1-beta")]
    vs = m.versions()
    assert [(v.version, v.active, v.ada, v.kernel) for v in vs] == [(3, False, "ada-1-0", "3.12.2"), (4, True, "ada-1-1-beta", "3.13.0")]
    assert vs[0]["note"] == "every word as it is"
    assert paths(fake) == [("GET", "/v1/models/tickets"), ("GET", "/v1/models"), ("GET", "/v1/models/tickets/versions")]
    client, _ = ada((200, {"name": "old", "version": 1}))
    old = client.model("old").info()
    assert (old.ada, old.ada_status, old.ada_notice) == (None, None, None)  # a contract 4 server: no ada, no notice


def test_a_model_is_made_on_the_latest_stable_unless_an_ada_is_named():
    beta = case("a model made on a beta Ada")
    client, fake = ada(answered("a model made from its spec"), answered(beta["name"]))
    first = client.create_model("routing", {"name": "routing"})
    assert "ada" not in fake.calls[0][3] and first.created.ada == "ada-1-0"
    # on the latest stable, the quiet notice: a beta is open to try
    assert first.created.ada_notice == glyphh.AdaNotice("beta", "ada-1-1-beta is available to try (beta).", "ada-1-1-beta", None)
    sent = beta["request"]["body"]
    made = client.create_model(sent["name"], sent["spec"], ada="ada-1-1-beta")
    assert fake.calls[1][3] == sent and (made.created.ada, made.created.ada_status, made.created.ada_notice) == ("ada-1-1-beta", "beta", None)


def test_a_backtest_against_another_ada_then_an_upgrade_waited_for_then_a_rollback(clock):
    bt, up = answered("a backtest against another Ada, done"), answered("an upgrade to another Ada")
    done = {**up[1]["job"], "state": "done", "percent": 100.0, "result": {"version": 4, "ada": "ada-1-1-beta"}}
    client, fake = ada(
        (202, {**bt[1], "state": "queued", "percent": 0.0, "result": None}),
        bt,
        up,
        (200, {**done, "state": "running", "percent": 50.0, "result": None}),
        (200, done),
        (200, {"version": 3, "active": True, "job": None}),
    )
    m = client.model("tickets")
    j = m.backtest(ada="ada-1-1-beta", holdout={"newest": 200})
    assert fake.calls[0][3] == {"candidates": [], "ada": "ada-1-1-beta", "holdout": {"newest": 200}}
    assert (j.result["active"]["ada"], j.result["candidates"][0]["ada"]) == ("ada-1-0", "ada-1-1-beta")
    assert j.result["candidates"][0]["cost"] < j.result["active"]["cost"]
    seen = []
    moved = m.upgrade("ada-1-1-beta", note="ada-1-1-beta: 2 fewer wrong on the last 200", backtest=j.id, on_progress=seen.append)
    assert fake.calls[2][3] == {"ada": "ada-1-1-beta", "note": "ada-1-1-beta: 2 fewer wrong on the last 200", "backtest": j.id}
    assert (moved["version"], moved["ada"], moved["from"], moved["active"]) == (4, "ada-1-1-beta", "ada-1-0", True)
    assert isinstance(moved["job"], Job) and moved["job"].kind == "reencode" and [s.state for s in seen] == ["queued", "running", "done"]
    assert m.activate(3)["active"]  # the rollback
    assert paths(fake) == [
        ("POST", "/v1/models/tickets/backtest"),
        ("GET", f"/v1/jobs/{bt[1]['id']}"),
        ("POST", "/v1/models/tickets/upgrade"),
        ("GET", f"/v1/jobs/{up[1]['job']['id']}"),
        ("GET", f"/v1/jobs/{up[1]['job']['id']}"),
        ("POST", "/v1/models/tickets/versions/3/activate"),
    ]
    assert all("idempotency-key" in c[2] for c in fake.calls if c[0] == "POST")
    client, fake = ada(up)
    later = client.model("tickets").upgrade(wait=False)
    assert fake.calls[0][3] == {} and later["active"] is False and later["job"].state == "queued"  # no ada: the latest stable
    client, fake = ada((202, job("queued", "backtest")))
    client.model("tickets").backtest([{"ada": "ada-1-1-beta", "settings": {"k": 5}}], wait=False)
    assert fake.calls[0][3] == {"candidates": [{"ada": "ada-1-1-beta", "settings": {"k": 5}}]}


@pytest.mark.parametrize(
    ("name", "error"),
    [
        ("an Ada that does not exist", glyphh.AdaVersionUnknownError),
        ("a retired Ada", glyphh.AdaVersionRetiredError),
        ("a deprecated Ada as an upgrade's target", glyphh.AdaVersionDeprecatedError),
        ("a beta closed to new models", glyphh.AdaBetaClosedError),
        ("an Ada this deploy does not have", glyphh.AdaVersionUnavailableError),
        ("an upgrade to the Ada the model runs", glyphh.NoChangeError),
    ],
)
def test_an_ada_refusal_is_typed_names_the_latest_stable_and_is_never_sent_again(clock, name, error):
    c = case(name)
    client, fake = ada(answered(name))
    with pytest.raises(error) as caught:
        client._call(c["request"]["method"], c["request"]["path"], c["request"]["body"], idempotency_key="k1")
    err, sent = caught.value, c["response"]["body"]["error"]
    assert (err.code, err.status, err.message) == (sent["code"], c["response"]["status"], sent["message"])
    assert len(fake.calls) == 1 and clock == []  # E_ADA_UNAVAILABLE's 503 is not retried: no kernel comes back
    if isinstance(err, glyphh.AdaVersionError):
        assert (err.ada, err.latest) == (sent["ada"], sent["latest"])


def test_a_deprecated_or_moved_model_warns_once_per_client_and_notice():
    deprecated, moved = case("a model on a deprecated Ada"), case("a decision just after its model was moved off a retired Ada")
    client, _ = ada(answered(deprecated["name"]), answered(deprecated["name"]), answered(moved["name"]))
    with pytest.warns(glyphh.AdaDeprecationWarning) as seen:
        info = client.model("claims").info()
        client.model("claims").info()
        d = client.decide("claims", moved["request"]["body"]["data"])
    assert [str(w.message) for w in seen] == [f"Glyphh Ada: {deprecated['response']['headers']['glyphh-ada-notice']}", f"Glyphh Ada: {moved['response']['headers']['glyphh-ada-notice']}"]
    assert info.ada_notice.kind == "deprecated" and (info.ada_notice.to, info.ada_notice.ends) == ("ada-1-1", "2027-04-21")
    assert (d.ada, d.version) == ("ada-1-1", 3) and issubclass(glyphh.AdaDeprecationWarning, FutureWarning)
    client, _ = ada(answered("a model and its Ada"))
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        client.model("tickets").info()  # a beta's notice is in the body, never a warning


def test_a_server_of_a_newer_contract_is_refused_clearly_never_read():
    newer = {"glyphh-contract": "6"}
    for answer in ((200, {"models": []}, newer), (503, {"error": {"code": "E_UNAVAILABLE", "message": "x"}}, newer)):
        client, fake = ada(answer)
        with pytest.raises(glyphh.ClientTooOldError) as caught:
            client.models()
        err = caught.value
        assert (err.code, err.contract, err.supported) == ("E_CLIENT_TOO_OLD", 6, 5) and len(fake.calls) == 1
        assert "pip install -U glyphh" in err.message and "contract 6" in err.message
    client, _ = ada((200, {**case("the Ada versions")["response"]["body"], "contract": 7}))
    with pytest.raises(glyphh.ClientTooOldError):
        client.ada.versions()
    client, _ = ada((200, {"models": []}, {"Glyphh-Contract": "5"}), (200, {"models": []}, {"glyphh-contract": "4"}), (200, {"models": []}))
    assert client.models() == client.models() == client.models() == []  # its own, an older one, or none: read
