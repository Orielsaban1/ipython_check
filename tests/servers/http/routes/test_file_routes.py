import pytest

pytestmark = pytest.mark.anyio


# --- success --------------------------------------------------------------------


async def test_uploaded_file_can_be_listed_and_downloaded(http_client):
    upload = await http_client.post("/files", files={"file": ("x.csv", b"a,b\n")}, data={"path": "data/in.csv"})
    assert (upload.status_code, upload.json()["path"]) == (201, "data/in.csv")
    assert [f["path"] for f in (await http_client.get("/files")).json()] == ["data/in.csv"]
    download = await http_client.get("/files/data/in.csv")
    assert (download.content, download.headers["content-disposition"]) == (b"a,b\n", 'attachment; filename="in.csv"')


async def test_upload_without_a_path_uses_the_file_name(http_client):
    assert (await http_client.post("/files", files={"file": ("helper.py", b"x = 1")})).json()["path"] == "helper.py"


async def test_deleted_file_is_gone(http_client):
    await http_client.post("/files", files={"file": ("temp.txt", b"bye")})
    assert (await http_client.delete("/files/temp.txt")).status_code == 200
    assert (await http_client.get("/files/temp.txt")).status_code == 404


# --- failure --------------------------------------------------------------------


@pytest.mark.parametrize("bad_path", ["../evil.py", "/etc/passwd", "a/../../evil.py"])
async def test_path_leaving_the_workspace_is_rejected_with_400(http_client, fake_file_storage, bad_path):
    response = await http_client.post("/files", files={"file": ("e.py", b"x")}, data={"path": bad_path})
    assert response.status_code == 400
    assert fake_file_storage.files == {}


async def test_too_large_upload_is_rejected_with_413(make_http_client, fake_file_storage):
    async with make_http_client(max_upload_mb=1) as client:
        response = await client.post("/files", files={"file": ("big.bin", b"x" * (1024 * 1024 + 1))})
    assert response.status_code == 413
    assert fake_file_storage.files == {}


async def test_downloading_a_missing_file_answers_404(http_client):
    assert (await http_client.get("/files/nope.txt")).status_code == 404
