from app import llm
from app.metrics import Metrics, percentile


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_chat_and_history_roundtrip(client):
    r = client.post("/chat", json={"session_id": "s1", "message": "hello there"})
    assert r.status_code == 200 and r.json()["reply"] == "[echo] hello there"
    client.post("/chat", json={"session_id": "s1", "message": "second"})
    msgs = client.get("/history", params={"session_id": "s1"}).json()["messages"]
    assert [m["role"] for m in msgs] == ["user", "assistant", "user", "assistant"]
    assert msgs[2]["content"] == "second"


def test_history_is_isolated_per_session(client):
    client.post("/chat", json={"session_id": "a", "message": "one"})
    assert client.get("/history", params={"session_id": "b"}).json()["messages"] == []


def test_chat_validation(client):
    assert client.post("/chat", json={"session_id": "s", "message": ""}).status_code == 422
    assert client.post("/chat", json={"message": "no session"}).status_code == 422


def test_document_upload(client):
    r = client.post("/documents", files={"file": ("notes.txt", b"refund policy is 14 days", "text/plain")})
    assert r.status_code == 201 and r.json()["filename"] == "notes.txt" and r.json()["characters"] == 24


def test_document_rejects_binary_and_oversize(client):
    assert client.post("/documents", files={"file": ("x.bin", b"\xff\xfe\x00", "application/octet-stream")}
                       ).status_code == 415
    big = b"a" * 1_000_001
    assert client.post("/documents", files={"file": ("big.txt", big, "text/plain")}).status_code == 413


def test_llm_failure_returns_502(client, monkeypatch):
    def boom(*_):
        raise RuntimeError("upstream down")
    monkeypatch.setattr(llm, "generate", boom)
    assert client.post("/chat", json={"session_id": "s", "message": "hi"}).status_code == 502


def test_metrics_endpoint_counts_requests(client):
    client.get("/health")
    snap = client.get("/metrics").json()
    assert snap["requests_total"] >= 1 and {"avg_latency_ms", "p95_latency_ms", "error_rate"} <= snap.keys()


def test_percentile_and_metrics_math():
    assert percentile([], 95) == 0.0
    assert percentile(list(range(1, 101)), 95) == 95
    m = Metrics()
    for ms, status in [(10, 200), (20, 200), (30, 500), (40, 200)]:
        m.record(ms, status)
    s = m.snapshot()
    assert s["requests_total"] == 4 and s["errors_total"] == 1 and s["error_rate"] == 0.25
    assert s["avg_latency_ms"] == 25.0


def test_echo_backend_is_deterministic(monkeypatch):
    monkeypatch.setenv("LLM_BACKEND", "echo")
    assert llm.generate([{"role": "user", "content": "x"}], ["doc"]) == "[echo] x"
