import pytest


@pytest.mark.asyncio
async def test_create_workspace(client):
    response = await client.post("/api/v1/workspaces/", json={
        "name": "Test Workspace",
        "description": "A test workspace",
    })
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Test Workspace"
    assert "id" in data


@pytest.mark.asyncio
async def test_list_workspaces(client):
    # Create one first
    await client.post("/api/v1/workspaces/", json={"name": "WS1"})
    await client.post("/api/v1/workspaces/", json={"name": "WS2"})

    response = await client.get("/api/v1/workspaces/")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2


@pytest.mark.asyncio
async def test_get_workspace(client):
    res = await client.post("/api/v1/workspaces/", json={"name": "Get Test"})
    ws_id = res.json()["id"]

    response = await client.get(f"/api/v1/workspaces/{ws_id}")
    assert response.status_code == 200
    assert response.json()["name"] == "Get Test"


@pytest.mark.asyncio
async def test_delete_workspace(client):
    res = await client.post("/api/v1/workspaces/", json={"name": "Delete Me"})
    ws_id = res.json()["id"]

    response = await client.delete(f"/api/v1/workspaces/{ws_id}")
    assert response.status_code == 200

    # Should be gone
    response = await client.get(f"/api/v1/workspaces/{ws_id}")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_get_nonexistent_workspace(client):
    response = await client.get("/api/v1/workspaces/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404
