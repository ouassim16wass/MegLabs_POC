import pytest
import io


@pytest.mark.asyncio
async def test_upload_csv(client):
    # Create a workspace first
    ws_res = await client.post("/api/v1/workspaces/", json={"name": "DS Test"})
    ws_id = ws_res.json()["id"]

    # Upload a CSV
    csv_content = "name,age,city\nAlice,30,Paris\nBob,25,Lyon\nCharlie,35,Marseille\n"
    files = {"file": ("test.csv", io.BytesIO(csv_content.encode()), "text/csv")}
    data = {"workspace_id": ws_id}

    response = await client.post("/api/v1/datasets/upload", data=data, files=files)
    assert response.status_code == 200
    result = response.json()
    assert result["name"] == "test"
    assert result["row_count"] == 3
    assert result["column_count"] == 3
    assert "id" in result


@pytest.mark.asyncio
async def test_list_datasets(client):
    ws_res = await client.post("/api/v1/workspaces/", json={"name": "List DS"})
    ws_id = ws_res.json()["id"]

    csv = "a,b\n1,2\n3,4\n"
    files = {"file": ("data.csv", io.BytesIO(csv.encode()), "text/csv")}
    await client.post("/api/v1/datasets/upload", data={"workspace_id": ws_id}, files=files)

    response = await client.get(f"/api/v1/datasets/workspace/{ws_id}")
    assert response.status_code == 200
    assert len(response.json()) == 1


@pytest.mark.asyncio
async def test_preview_dataset(client):
    ws_res = await client.post("/api/v1/workspaces/", json={"name": "Preview"})
    ws_id = ws_res.json()["id"]

    csv = "x,y\n10,20\n30,40\n50,60\n"
    files = {"file": ("preview.csv", io.BytesIO(csv.encode()), "text/csv")}
    upload_res = await client.post("/api/v1/datasets/upload", data={"workspace_id": ws_id}, files=files)
    ds_id = upload_res.json()["id"]

    response = await client.get(f"/api/v1/datasets/{ds_id}/preview", params={"rows": 2})
    assert response.status_code == 200
    data = response.json()
    assert "columns" in data
    assert "rows" in data
    assert len(data["rows"]) <= 2


@pytest.mark.asyncio
async def test_export_csv(client):
    ws_res = await client.post("/api/v1/workspaces/", json={"name": "Export"})
    ws_id = ws_res.json()["id"]

    csv = "col1,col2\na,1\nb,2\n"
    files = {"file": ("export.csv", io.BytesIO(csv.encode()), "text/csv")}
    upload_res = await client.post("/api/v1/datasets/upload", data={"workspace_id": ws_id}, files=files)
    ds_id = upload_res.json()["id"]

    response = await client.get(f"/api/v1/datasets/{ds_id}/export-csv")
    assert response.status_code == 200
    assert "text/csv" in response.headers["content-type"]
    assert "col1,col2" in response.text


@pytest.mark.asyncio
async def test_delete_dataset(client):
    ws_res = await client.post("/api/v1/workspaces/", json={"name": "Del DS"})
    ws_id = ws_res.json()["id"]

    csv = "a\n1\n"
    files = {"file": ("del.csv", io.BytesIO(csv.encode()), "text/csv")}
    upload_res = await client.post("/api/v1/datasets/upload", data={"workspace_id": ws_id}, files=files)
    ds_id = upload_res.json()["id"]

    response = await client.delete(f"/api/v1/datasets/{ds_id}")
    assert response.status_code == 200

    response = await client.get(f"/api/v1/datasets/{ds_id}")
    assert response.status_code == 404
