"""Tests for the live-meeting endpoints (no external AI calls are made)."""


def test_live_requires_auth(client):
    assert client.post("/api/live").status_code == 403


def test_start_live_meeting(client, auth_headers):
    response = client.post("/api/live", json={"title": "Standup"}, headers=auth_headers)
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "transcribing"
    assert data["original_filename"] == "Standup"


def test_end_live_meeting_without_speech_fails(client, auth_headers):
    meeting_id = client.post("/api/live", json={}, headers=auth_headers).json()["id"]
    response = client.post(f"/api/live/{meeting_id}/end", headers=auth_headers)
    assert response.status_code == 400