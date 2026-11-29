"""The desk's pages load, and demo mode never pretends to be live."""

from fastapi.testclient import TestClient

from sprint_kitchen.desk.app import app


def test_pages_load():
    with TestClient(app) as client:
        chat = client.get("/chat/C-002", follow_redirects=True)
        assert chat.status_code == 200 and "Sam Okafor" in chat.text and "DEMO" in chat.text
        assert client.get("/world").status_code == 200
        assert client.get("/outbox").status_code == 200


def test_free_typing_is_refused_in_demo_mode():
    with TestClient(app) as client:
        url = client.get("/chat/C-002", follow_redirects=True).url
        reply = client.post(f"{url.path}/send", data={"text": "hello"})
        assert "Demo mode replays recorded scenarios" in reply.text


def test_queue_and_audit_pages_load():
    with TestClient(app) as client:
        assert client.get("/queue").status_code == 200
        assert client.get("/audit").status_code == 200
        assert client.get("/audit.jsonl").status_code == 200


def test_the_customer_view_is_clean_and_the_agent_internals_sit_behind_a_toggle():
    with TestClient(app) as client:
        page = client.get("/chat/C-002", follow_redirects=True).text
        assert 'id="behind"' in page and "Behind the scenes" in page   # the toggle for the curious
        assert 'class="scenes"' in page                                 # the calls live in a right-hand panel
        assert "htmx:configRequest" in page                             # the sender's message appears at once
