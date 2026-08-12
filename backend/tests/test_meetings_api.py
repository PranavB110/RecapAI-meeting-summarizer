"""Tests for the /api/meetings endpoints."""
import io


def test_upload_rejects_unsupported_file_type(client, auth_headers):
    fake_file = io.BytesIO(b"not audio")
    response = client.post(
        "/api/meetings",
        files={"file": ("document.pdf", fake_file, "application/pdf")},
        headers=auth_headers,
    )
    assert response.status_code == 400
    assert "Unsupported file type" in response.json()["detail"]


def test_get_nonexistent_meeting_returns_404(client, auth_headers):
    response = client.get("/api/meetings/does-not-exist", headers=auth_headers)
    assert response.status_code == 404


def test_list_meetings_returns_array(client, auth_headers):
    response = client.get("/api/meetings", headers=auth_headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_meetings_require_auth(client):
    """Confirm protected routes reject requests with no token at all."""
    response = client.get("/api/meetings")
    assert response.status_code == 403