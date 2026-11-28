from datetime import UTC, datetime, timedelta

from quakeradar.alerts.dispatcher import DefaultAlertDispatcher
from quakeradar.config import AlertSettings
from quakeradar.domain.quake import Quake
from quakeradar.feed.parser import UsgsParser
from quakeradar.realtime.broadcaster import QUEUE_SIZE, QuakeBroadcaster


def make_quake(mag: float | None = 5.1, age_hours: float = 0, id: str = "us1") -> Quake:
    time = datetime.now(UTC) - timedelta(hours=age_hours)
    return Quake(id, mag, "Japan", time, 10.0, None, 140.9, 36.3)


class Recorder:
    def __init__(self, fail: bool = False) -> None:
        self.seen: list[str] = []
        self.fail = fail

    async def notify(self, quake: Quake) -> None:
        self.seen.append(quake.id)
        if self.fail:
            raise RuntimeError("falhou")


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


async def test_dispatcher_filters_by_age_and_magnitude():
    broadcaster, notifier = QuakeBroadcaster(), Recorder()
    dispatcher = DefaultAlertDispatcher(broadcaster, [notifier], AlertSettings())
    with broadcaster.subscribe() as queue:
        await dispatcher.dispatch(make_quake(age_hours=7, id="old"))
        await dispatcher.dispatch(make_quake(mag=2.0, id="small"))
        await dispatcher.dispatch(make_quake(mag=None, id="unknown"))
        await dispatcher.dispatch(make_quake(mag=5.0, id="big"))
        published = [queue.get_nowait().id for _ in range(queue.qsize())]
    assert published == ["small", "unknown", "big"]
    assert notifier.seen == ["big"]


async def test_failing_notifier_does_not_stop_the_others():
    first, second = Recorder(fail=True), Recorder()
    await DefaultAlertDispatcher(
        QuakeBroadcaster(), [first, second], AlertSettings()
    ).dispatch(make_quake())
    assert second.seen == ["us1"]


def test_broadcaster_drops_oldest_when_queue_is_full():
    broadcaster = QuakeBroadcaster()
    with broadcaster.subscribe() as queue:
        for n in range(QUEUE_SIZE + 1):
            broadcaster.publish(make_quake(id=str(n)))
        assert queue.qsize() == QUEUE_SIZE
        assert queue.get_nowait().id == "1"


def test_broadcaster_reports_when_full():
    broadcaster = QuakeBroadcaster(max_subscribers=1)
    assert not broadcaster.full
    with broadcaster.subscribe():
        assert broadcaster.full
    assert not broadcaster.full
