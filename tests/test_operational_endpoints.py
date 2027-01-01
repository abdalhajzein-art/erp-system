def test_liveness_endpoint(client):
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.get_json()["status"] == "alive"
    assert response.headers["Cache-Control"] == "no-store"


def test_readiness_endpoint(client):
    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.get_json()["status"] == "ready"
    assert response.get_json()["database"] == "connected"
    assert response.headers["Cache-Control"] == "no-store"
