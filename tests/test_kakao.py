from jjup.clients.kakao import parse_coord


def test_parse_coord_returns_lat_lng():
    payload = {"documents": [{"x": "127.0276", "y": "37.4979"}]}
    assert parse_coord(payload) == (37.4979, 127.0276)


def test_parse_coord_empty_returns_none():
    assert parse_coord({"documents": []}) is None
