from cook_data_core.devices import (
    DEVICES, device_response, display_name, import_device, mentioned_device, resolve_device,
)


def test_catalogue_and_aliases():
    expected = {"btbu_robot": "BTBU机械臂", "midea_steam_roast": "美的微蒸烤一体机",
                "openfire_household": "家庭明火炒菜机"}
    data = device_response()["devices"]
    assert set(data) == set(expected)
    for d in DEVICES:
        assert data[d.device_id]["name"] == data[d.device_id]["display_name"] == expected[d.device_id]
        assert "legacy_aliases" not in data[d.device_id]
        for name in (d.device_id, d.display_name, *d.legacy_aliases):
            assert resolve_device("  " + name.swapcase() + " ") == d.device_id
            assert import_device(name) == d.device_id
            assert list(device_response(name)["devices"]) == [d.device_id]
            assert mentioned_device("生成" + name + "工艺") == d.device_id


def test_unknown_device_and_legacy_protocol():
    for token in ("device-arm-a", "btbu_robot_v2", "midea_other", "openfire-2", ""):
        assert resolve_device(token) is None
        assert import_device(token) is None
        assert mentioned_device(token) is None
        assert display_name(token).startswith("未知设备")
    assert import_device("robot") == "btbu_robot"
    assert import_device("steam_roast") == "midea_steam_roast"
