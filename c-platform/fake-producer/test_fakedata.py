import json
from pathlib import Path

import pytest

from fakedata import (
    BASE_MS,
    HORIZON_S,
    SCENARIOS,
    WINDOW_S,
    load_zones,
    messages_at,
)

HERE = Path(__file__).parent
SCHEMAS = HERE.parents[1] / "contracts" / "schemas"
ZONES = load_zones(HERE / "zones.test.json", "test")
THRESHOLD = 0.5  # 決議第 9 項的暫定門檻

COMMON = {
    "event_id": str,
    "scenario_id": str,
    "source_type": str,
    "event_time": int,
    "emitted_at": int,
    "version": int,
    "zone_id": str,
}
FIELDS = {
    "crowd.metrics": COMMON
    | {
        "window_s": int,
        "count_est": float,
        "density": float,
        "n_detections": int,
        "method": str,
        "last_emitted_at": int,
    },
    "crowd.predictions": COMMON
    | {
        "target_time": int,
        "horizon_s": int,
        "count_pred": float,
        "density_pred": float,
        "model": str,
    },
}


def series(name, topic, zone_id, field):
    """某情境裡某一區的 {秒: 值}。"""
    scenario = SCENARIOS[name]
    out = {}
    for t in range(WINDOW_S, scenario.duration_s + 1):
        for tp, m in messages_at(scenario, f"fake-{name}-x", ZONES, t, now_ms=1):
            if tp == topic and m["zone_id"] == zone_id:
                out[t] = m[field]
    return out


def test_zones_match_decision():
    assert [z.zone_id for z in ZONES] == [f"test-Z00{i}" for i in range(1, 10)]
    assert all(z.area_m2 == 100 for z in ZONES)


@pytest.mark.parametrize("name", SCENARIOS)
def test_fields_and_types(name):
    for topic, m in messages_at(SCENARIOS[name], f"fake-{name}-x", ZONES, 60, now_ms=123):
        assert {k: type(v) for k, v in m.items()} == FIELDS[topic]


def test_ids_and_times_follow_the_rules():
    batch = messages_at(SCENARIOS["zero"], "fake-zero-x", ZONES, 60, now_ms=123)
    metric = next(m for t, m in batch if t == "crowd.metrics")
    pred = next(m for t, m in batch if t == "crowd.predictions")
    at = BASE_MS + 60_000
    assert metric["event_id"] == f"fake-zero-x-m-test-Z001-{at}"
    assert pred["event_id"] == f"fake-zero-x-p-test-Z001-{at}-{HORIZON_S}"
    assert pred["target_time"] == at + HORIZON_S * 1000


def test_every_zone_every_second_and_predictions_every_minute():
    scenario = SCENARIOS["zero"]
    topics = [t for t, _ in messages_at(scenario, "x", ZONES, 61, 1)]
    assert topics == ["crowd.metrics"] * 9
    topics = [t for t, _ in messages_at(scenario, "x", ZONES, 120, 1)]
    assert topics.count("crowd.metrics") == topics.count("crowd.predictions") == 9


def test_same_run_gives_same_event_ids_even_if_sent_later():
    scenario = SCENARIOS["rising"]
    first = messages_at(scenario, "fake-rising-x", ZONES, 60, now_ms=1)
    again = messages_at(scenario, "fake-rising-x", ZONES, 60, now_ms=999)
    assert [m["event_id"] for _, m in first] == [m["event_id"] for _, m in again]


def test_rising_crosses_threshold_once_and_comes_back():
    d = series("rising", "crowd.metrics", "test-Z005", "density")
    over = [t for t, v in d.items() if v >= THRESHOLD]
    assert over == list(range(over[0], over[-1] + 1))  # 連續一段,不會在門檻附近跳來跳去
    assert d[WINDOW_S] < THRESHOLD and d[max(d)] < THRESHOLD


def test_rising_prediction_warns_before_it_happens():
    now = series("rising", "crowd.metrics", "test-Z005", "density")
    pred = series("rising", "crowd.predictions", "test-Z005", "density_pred")
    first_over = min(t for t, v in now.items() if v >= THRESHOLD)
    first_warn = min(t for t, v in pred.items() if v >= THRESHOLD)
    assert min(pred) < first_warn < first_over  # 一開始不警告,之後比真的超標早


def test_other_zones_never_reach_threshold():
    for zone in ZONES:
        if zone.zone_id != "test-Z005":
            assert max(series("rising", "crowd.metrics", zone.zone_id, "density").values()) < THRESHOLD


def test_zero_zone_still_reports_zero():
    counts = series("zero", "crowd.metrics", "test-Z009", "count_est")
    assert len(counts) == SCENARIOS["zero"].duration_s - WINDOW_S + 1  # 每秒都有,不是沒送
    assert set(counts.values()) == {0.0}
    assert min(series("zero", "crowd.metrics", "test-Z001", "count_est").values()) > 0


@pytest.mark.parametrize("topic", FIELDS)
def test_matches_contract_schema(topic):
    """B 的 JSON Schema 放進 contracts/schemas/ 之後,這個測試會自動開始檢查。"""
    path = SCHEMAS / f"{topic}.v1.json"
    if not path.exists():
        pytest.skip(f"還沒有 {path.name}")
    jsonschema = pytest.importorskip("jsonschema")
    validator = jsonschema.Draft202012Validator(json.loads(path.read_text(encoding="utf-8")))
    for name, scenario in SCENARIOS.items():
        for tp, m in messages_at(scenario, f"fake-{name}-x", ZONES, 60, now_ms=123):
            if tp == topic:
                validator.validate(m)
