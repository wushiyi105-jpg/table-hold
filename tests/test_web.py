from fastapi.testclient import TestClient

from table_hold.adapters.db import store
from table_hold.iface.web import app


def _reset(client: TestClient) -> None:
    client.post("/app/reset")


def _register(client: TestClient, name: str, size: str = "2", chair: str = "") -> str:
    data = {"name": name, "size": size, "note": "", "arrival": "", "need_chair": chair}
    response = client.post("/app/parties", data=data, follow_redirects=False)
    assert response.status_code == 303
    return response.headers["location"].split("party=")[-1]


def test_landing_and_workbench():
    client = TestClient(app)
    home = client.get("/")
    assert home.status_code == 200
    assert "Table Hold" in home.text
    assert "候位与桌图" in home.text
    assert client.get("/app").status_code == 200
    assert "桌位平面图" in client.get("/app").text


def test_register_seat_and_refresh_keeps_state():
    client = TestClient(app)
    _reset(client)
    party_id = _register(client, "测试客人")
    page = client.get(f"/app?party={party_id}")
    assert page.status_code == 200
    assert "测试客人" in page.text
    assert "确认入座" in page.text

    response = client.post("/app/seat", data={"party_id": party_id, "table_ids": "T1"}, follow_redirects=False)
    assert response.status_code == 303
    refreshed = TestClient(app).get("/app")
    assert "测试客人" in refreshed.text
    assert "T1" in refreshed.text


def test_double_booking_same_table_is_rejected():
    client = TestClient(app)
    _reset(client)
    first = _register(client, "先到客")
    assert client.post("/app/seat", data={"party_id": first, "table_ids": "T1"}, follow_redirects=False).status_code == 303
    second = _register(client, "后到客")
    response = client.post("/app/seat", data={"party_id": second, "table_ids": "T1"}, follow_redirects=True)
    assert response.status_code == 409
    assert "已被占用" in response.text


def test_clear_child_table_then_seat_family():
    client = TestClient(app)
    _reset(client)
    assert client.post("/app/clear", data={"table_id": "T3"}, follow_redirects=False).status_code == 303
    page = client.get("/app?party=P2")
    assert page.status_code == 200
    assert "T3" in page.text
    response = client.post("/app/seat", data={"party_id": "P2", "table_ids": "T3"}, follow_redirects=False)
    assert response.status_code == 303
    assert "一家四口" in client.get("/app").text


def test_skip_and_export_latest_snapshot():
    client = TestClient(app)
    _reset(client)
    response = client.post("/app/skip", data={"party_id": "P1"}, follow_redirects=False)
    assert response.status_code == 303
    assert "已过号" in client.get("/app").text

    _register(client, "导出测试")
    record_id = store.latest("table-board")["id"]
    assert client.get(f"/app/records/{record_id}.csv").status_code == 200
    md = client.get(f"/app/records/{record_id}.md")
    assert md.status_code == 200
    assert "候位与桌图" in md.text
    assert client.get("/app/me").status_code == 200
    assert client.get("/app/settings").status_code == 200


def test_table_config_page_and_save():
    client = TestClient(app)
    _reset(client)
    page = client.get("/app/tables")
    assert page.status_code == 200
    assert "桌位配置" in page.text
    assert "T4+T5" in page.text

    data = {}
    for table_id, seats, zone, chair, combo in [
        ("T1", 2, "窗边", "", "T1+T2"), ("T2", 2, "窗边", "", "T1+T2"),
        ("T3", 4, "中区", "on", ""), ("T4", 4, "中区", "", "T4+T5"),
        ("T5", 6, "里侧", "", "T4+T5"), ("T6", 8, "包间", "on", ""),
    ]:
        data[f"seats_{table_id}"] = str(seats)
        data[f"zone_{table_id}"] = zone
        data[f"chair_{table_id}"] = chair
        data[f"combo_{table_id}"] = combo
    response = client.post("/app/tables", data=data, follow_redirects=False)
    assert response.status_code == 303
    saved = client.get("/app/tables?saved=1")
    assert "桌位配置已保存" in saved.text
    assert "T1+T2" in saved.text
    assert "T4+T5" in saved.text


def test_table_config_rejects_shrinking_occupied_table():
    client = TestClient(app)
    _reset(client)
    data = {}
    for table_id, seats, zone, chair, combo in [
        ("T1", 2, "窗边", "", "T1+T2"), ("T2", 2, "窗边", "", "T1+T2"),
        ("T3", 3, "中区", "on", ""), ("T4", 4, "中区", "", "T4+T5"),
        ("T5", 6, "里侧", "", "T4+T5"), ("T6", 8, "包间", "on", ""),
    ]:
        data[f"seats_{table_id}"] = str(seats)
        data[f"zone_{table_id}"] = zone
        data[f"chair_{table_id}"] = chair
        data[f"combo_{table_id}"] = combo
    response = client.post("/app/tables", data=data, follow_redirects=True)
    assert response.status_code == 400
    assert "不能缩到" in response.text


def test_bad_input_returns_form_error():
    client = TestClient(app)
    response = client.post("/app/parties", data={"name": "", "size": "2", "note": "", "arrival": "", "need_chair": ""})
    assert response.status_code == 400
    assert "alert" in response.text
