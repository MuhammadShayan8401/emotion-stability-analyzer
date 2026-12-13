import json

import pytest


def test_health(client):
    assert client.get("/healthz").json() == {"status": "ok"}


def test_register_login_me(client):
    body = {"email": "Alice@Example.com", "password": "s3cretpass"}
    assert client.post("/api/auth/register", json={**body, "accepted_terms": True}).status_code == 201
    assert client.post("/api/auth/register", json={**body, "accepted_terms": True}).status_code == 409  # duplicate (case-insensitive)
    bad = client.post("/api/auth/login", json={**body, "password": "wrongpass1"})
    assert bad.status_code == 401
    tok = client.post("/api/auth/login", json=body).json()["access_token"]
    me = client.get("/api/me", headers={"Authorization": f"Bearer {tok}"}).json()
    assert me["email"] == "alice@example.com" and me["consented"] is False


def test_weak_password_and_bad_email(client):
    assert client.post("/api/auth/register", json={"email": "x@example.com", "password": "short", "accepted_terms": True}).status_code == 422
    assert client.post("/api/auth/register", json={"email": "nope", "password": "longenough1", "accepted_terms": True}).status_code == 422


def test_requires_auth(client):
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/sessions").status_code == 401


def test_text_requires_consent_then_works(client, auth):
    r = client.post("/api/text/analyze", json={"text": "I love this"}, headers=auth["headers"])
    assert r.status_code == 403
    assert client.post("/api/me/consent", headers=auth["headers"]).json()["consented"] is True
    r = client.post("/api/text/analyze", json={"text": "I love this, it was fantastic!"}, headers=auth["headers"])
    assert r.status_code == 200, r.text
    j = r.json()
    assert set(j["probabilities"]) == {"Sad", "Neutral", "Happy"}
    assert abs(sum(j["probabilities"].values()) - 1) < 0.01
    hist = client.get("/api/checkins", headers=auth["headers"]).json()
    assert len(hist) == 1 and "text" not in hist[0]  # text never stored


def test_websocket_requires_valid_token(client):
    with client.websocket_connect("/ws/camera") as ws:
        ws.send_text(json.dumps({"type": "auth", "token": "garbage"}))
        assert ws.receive_json()["code"] == "unauthorized"


def test_websocket_requires_consent(client, auth):
    with client.websocket_connect("/ws/camera") as ws:
        ws.send_text(json.dumps({"type": "auth", "token": auth["token"]}))
        assert ws.receive_json()["code"] == "consent_required"


def test_camera_stream_end_to_end(client, auth, face_jpeg, blank_jpeg):
    client.post("/api/me/consent", headers=auth["headers"])
    with client.websocket_connect("/ws/camera") as ws:
        ws.send_text(json.dumps({"type": "auth", "token": auth["token"]}))
        assert ws.receive_json()["type"] == "ready"
        ws.send_bytes(blank_jpeg)
        assert ws.receive_json() == {"type": "result", "face": False, "reason": "no_face"}
        ws.send_bytes(b"not a jpeg")
        assert ws.receive_json()["face"] is False
        for _ in range(3):
            ws.send_bytes(face_jpeg)
            r = ws.receive_json()
        assert r["face"] is True, r
        assert r["label"] in {"Happy", "Neutral", "Sad"}
        assert abs(sum(r["probs"].values()) - 1) < 0.02
        assert r["label"] == "Happy"  # the test portrait is smiling
        assert "detail" in r and r["detail_label"] == "happy"  # pretrained 7-class backend
        x, y, w, h = r["box"]
        assert 0 <= x < 1 and 0 <= y < 1 and w > 0 and h > 0
        ws.send_bytes(b"\0" * 200_000)
        assert ws.receive_json()["code"] == "frame_too_large"
    sessions = client.get("/api/sessions", headers=auth["headers"]).json()
    assert len(sessions) == 1 and sessions[0]["seconds"] >= 0
    assert client.get("/api/usage", headers=auth["headers"]).json()["limit_seconds"] == 900


def test_export_and_delete_account(client, auth):
    client.post("/api/me/consent", headers=auth["headers"])
    data = client.get("/api/account/export", headers=auth["headers"]).json()
    assert data["user"]["email"] == auth["email"]
    assert client.delete("/api/account", headers=auth["headers"]).status_code == 204
    assert client.get("/api/me", headers=auth["headers"]).status_code == 401


def test_sessions_isolated_between_users(client, auth):
    other = client.post("/api/auth/register", json={"email": "o@example.com", "password": "otherpass12", "accepted_terms": True}).json()
    assert client.get("/api/sessions/999", headers={"Authorization": f"Bearer {other['access_token']}"}).status_code == 404


def test_signup_requires_accepting_terms(client):
    base = {"email": "noterms@example.com", "password": "longenough1"}
    assert client.post("/api/auth/register", json=base).status_code == 422
    assert client.post("/api/auth/register", json={**base, "accepted_terms": False}).status_code == 422
    assert client.post("/api/auth/register", json={**base, "accepted_terms": True}).status_code == 201


def test_waitlist_is_public_and_idempotent(client):
    body = {"email": "Fan@Example.com", "plan": "pro"}
    assert client.post("/api/waitlist", json=body).status_code == 201
    assert client.post("/api/waitlist", json=body).status_code == 201
    assert client.post("/api/waitlist", json={"email": "a@example.com", "plan": "enterprise"}).status_code == 422
    from sqlalchemy import select
    from app.db import SessionLocal
    from app.models import WaitlistEntry
    with SessionLocal() as db:
        assert len(db.scalars(select(WaitlistEntry).where(WaitlistEntry.email == "fan@example.com")).all()) == 1


def test_practice_label_and_report_metrics(client, auth, face_jpeg, blank_jpeg):
    client.post("/api/me/consent", headers=auth["headers"])
    with client.websocket_connect("/ws/camera") as ws:
        ws.send_text(json.dumps({"type": "auth", "token": auth["token"], "label": "Tell me about yourself"}))
        ready = ws.receive_json()
        assert ready["type"] == "ready" and isinstance(ready["session_id"], int)
        sid = ready["session_id"]
        for img in (face_jpeg, face_jpeg, blank_jpeg, face_jpeg):
            ws.send_bytes(img)
            ws.receive_json()
    import time
    for _ in range(40):  # the final flush happens just after the socket closes
        d = client.get(f"/api/sessions/{sid}", headers=auth["headers"]).json()
        if d["presence"] is not None:
            break
        time.sleep(0.05)
    assert d["label"] == "Tell me about yourself"
    assert 0.5 <= d["presence"] <= 0.8  # 3 of 4 frames had a face
    assert d["arc"] is None and d["moments"] == []  # too short for an arc, no tense stretch


def test_report_moments_and_arc_from_samples(client, auth):
    from app.db import SessionLocal
    from app.models import CamSession, EmotionSample
    uid = client.get("/api/me", headers=auth["headers"]).json()["id"]
    with SessionLocal() as db:
        cs = CamSession(user_id=uid, label="Why this role?", seconds=20, frames=40, face_frames=40)
        db.add(cs)
        db.flush()
        # warm start, tense middle (3 samples), calmer end
        rows = [(0, .8, .15, .05), (2, .7, .2, .1), (4, .1, .3, .6), (6, .1, .2, .7), (8, .1, .3, .6), (10, .4, .5, .1), (12, .5, .4, .1), (14, .6, .35, .05)]
        db.add_all([EmotionSample(session_id=cs.id, t=t, happy=h, neutral=n, sad=s_) for t, h, n, s_ in rows])
        db.commit()
        sid = cs.id
    d = client.get(f"/api/sessions/{sid}", headers=auth["headers"]).json()
    assert d["moments"] and d["moments"][0]["start"] == 4 and d["moments"][0]["end"] == 8
    assert d["arc"] is not None and d["presence"] == 1.0
    lst = client.get("/api/sessions", headers=auth["headers"]).json()
    assert any(x["label"] == "Why this role?" for x in lst)


# ---------- growth features ----------
def test_health_and_contact(client):
    h = client.get("/api/health").json()
    assert h["status"] in ("ok", "degraded") and "database" in h["components"]
    assert client.post("/api/contact", json={"email": "a@example.com", "message": "Hello there, question"}).status_code == 201
    assert client.post("/api/contact", json={"email": "bad", "message": "x"}).status_code == 422


def test_custom_prompts_limit(client, auth):
    h = auth["headers"]
    for i in range(5):
        assert client.post("/api/prompts", json={"text": f"Custom question number {i}"}, headers=h).status_code == 201
    assert client.post("/api/prompts", json={"text": "One more question"}, headers=h).status_code == 403
    rows = client.get("/api/prompts", headers=h).json()
    assert len(rows["prompts"]) == 5 and rows["limit"] == 5
    assert client.delete(f"/api/prompts/{rows['prompts'][0]['id']}", headers=h).status_code == 204
    assert client.post("/api/prompts", json={"text": "Now there is room"}, headers=h).status_code == 201


def _make_session(client, auth, face_jpeg):
    client.post("/api/me/consent", headers=auth["headers"])
    with client.websocket_connect("/ws/camera") as ws:
        ws.send_text(json.dumps({"type": "auth", "token": auth["token"]}))
        sid = ws.receive_json()["session_id"]
        ws.send_bytes(face_jpeg)
        ws.receive_json()
    return sid


def test_speech_stats(client, auth, face_jpeg):
    sid = _make_session(client, auth, face_jpeg)
    r = client.post(f"/api/sessions/{sid}/speech", json={"words": 300, "speech_seconds": 120, "fillers": {"um": 6, "like": 3, "bogus": 9}}, headers=auth["headers"])
    assert r.status_code == 200
    d = r.json()
    assert d["wpm"] == 150 and d["fillers"] == {"um": 6, "like": 3} and d["filler_total"] == 9 and d["filler_per_100_words"] == 3.0
    got = client.get(f"/api/sessions/{sid}", headers=auth["headers"]).json()
    assert got["speech"]["wpm"] == 150
    other = client.post("/api/auth/register", json={"email": "other@example.com", "password": "correct horse", "accepted_terms": True}).json()["access_token"]
    assert client.post(f"/api/sessions/{sid}/speech", json={"words": 1, "speech_seconds": 1}, headers={"Authorization": f"Bearer {other}"}).status_code == 404


def _make_coach(client, auth):
    from sqlalchemy import select
    from app.db import SessionLocal
    from app.models import User
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.email == auth["email"]))
        u.plan = "coach"
        db.commit()


def test_coach_flow_and_learner_control(client, auth, face_jpeg):
    import uuid
    coach = auth
    _make_coach(client, coach)
    ch = coach["headers"]
    lemail = f"{uuid.uuid4().hex[:8]}@example.com"
    ltoken = client.post("/api/auth/register", json={"email": lemail, "password": "correct horse", "accepted_terms": True}).json()["access_token"]
    lh = {"Authorization": f"Bearer {ltoken}"}
    # a non-coach cannot invite
    assert client.post("/api/coach/invites", headers=lh).status_code == 403
    inv = client.post("/api/coach/invites", headers=ch).json()
    assert client.post("/api/coach/join", json={"code": inv["code"]}, headers=lh).status_code == 200
    assert client.post("/api/coach/join", json={"code": inv["code"]}, headers=lh).status_code == 404  # already used
    link_id = inv["id"]
    # learner practised, but has not shared: coach is refused
    learner_auth = {"email": lemail, "token": ltoken, "headers": lh}
    _make_session(client, learner_auth, face_jpeg)
    assert client.get(f"/api/coach/learners/{link_id}/sessions", headers=ch).status_code == 403
    assert client.post(f"/api/coach/links/{link_id}/share", json={"share": True}, headers=lh).status_code == 200
    rows = client.get(f"/api/coach/learners/{link_id}/sessions", headers=ch).json()
    assert len(rows) == 1 and "timeline" not in rows[0]
    # revoke again
    client.post(f"/api/coach/links/{link_id}/share", json={"share": False}, headers=lh)
    assert client.get(f"/api/coach/learners/{link_id}/sessions", headers=ch).status_code == 403
    # shared prompt sets reach the learner
    assert client.post("/api/coach/prompt-sets", json={"name": "Behavioural", "prompts": ["Tell me about a conflict", "Why us?"]}, headers=ch).status_code == 201
    mine = client.get("/api/coach/mine", headers=lh).json()
    assert mine["coaches"][0]["share"] is False and mine["prompt_sets"][0]["name"] == "Behavioural"
    # a stranger cannot read or toggle someone else's link
    stranger = {"Authorization": "Bearer " + client.post("/api/auth/register", json={"email": f"{uuid.uuid4().hex[:8]}@example.com", "password": "correct horse", "accepted_terms": True}).json()["access_token"]}
    assert client.post(f"/api/coach/links/{link_id}/share", json={"share": True}, headers=stranger).status_code == 404
    # learner can leave
    assert client.delete(f"/api/coach/links/{link_id}", headers=lh).status_code == 204


def test_paid_plan_gets_longer_quota(client, auth):
    assert client.get("/api/usage", headers=auth["headers"]).json()["limit_seconds"] == 900
    _make_coach(client, auth)
    assert client.get("/api/usage", headers=auth["headers"]).json()["limit_seconds"] == 7200
