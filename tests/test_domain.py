from datetime import UTC, datetime

from quakeradar.feed.parser import UsgsParser


def test_parser_converts_feature_and_skips_invalid_ones():
    valid = {
        "id": "us1",
        "properties": {"mag": None, "place": None, "time": 0, "url": "https://x"},
        "geometry": {"coordinates": [140.9, 36.3, 38.2]},
    }
    broken = {"id": "us2", "properties": {"time": 0}, "geometry": None}
    outside = {**valid, "id": "us3", "geometry": {"coordinates": [200, 0, 0]}}
    [quake] = UsgsParser().parse({"features": [valid, broken, outside]})
    assert (quake.id, quake.mag, quake.place) == ("us1", None, "")
    assert (quake.lon, quake.lat, quake.depth_km) == (140.9, 36.3, 38.2)
    assert quake.time == datetime(1970, 1, 1, tzinfo=UTC)
