"""假資料的內容:每種情境的密度怎麼變、訊息長什麼樣。

這裡只有計算,不碰 Kafka 也不看電腦時間,所以同樣的輸入一定得到同樣的結果,可以直接寫單元測試。
欄位照 docs/BC會議-訊息格式與約定.md 的「欄位草稿」和 docs/BC決議草案.md 第 1、5 項。
"""

import json
import math
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

BASE_MS = 1_798_732_800_000  # 場景的起始時間:2027-01-01 00:00(UTC+8)
WINDOW_S = 30  # 時間窗長度;場景開始後滿 30 秒才有第一筆人數
PREDICT_EVERY_S = 60
HORIZON_S = 1800  # 預測 30 分鐘後


@dataclass(frozen=True)
class Zone:
    zone_id: str
    area_m2: float


@dataclass(frozen=True)
class Scenario:
    description: str
    duration_s: int  # 場景長度(事件時間)
    density: Callable[[int, int, int], float]  # (第幾區, 共幾區, 第幾秒) → 人/m²
    pause_at_s: int | None = None  # 送到第幾秒時停送


def load_zones(path: Path, site: str) -> list[Zone]:
    sites = json.loads(path.read_text(encoding="utf-8"))["sites"]
    for s in sites:
        if s["site"] == site:
            return [Zone(z["zone_id"], z["area_m2"]) for z in s["zones"]]
    raise ValueError(f"{path} 裡沒有場地 {site},只有 {[s['site'] for s in sites]}")


def _normal(i: int, n: int, t: int) -> float:
    """平常的人流:0.12–0.18 人/m² 之間慢慢起伏,每一區錯開,不會碰到門檻(0.5)。"""
    return 0.15 + 0.03 * math.sin(2 * math.pi * t / 300 + i)


def _rising(i: int, n: int, t: int) -> float:
    """中間那一區 0.1 → 0.8 → 0.1,其他區正常。"""
    if i != n // 2:
        return _normal(i, n, t)
    low, high = 0.1, 0.8
    if t <= 600:
        return low
    if t <= 3000:
        return low + (high - low) * (t - 600) / 2400
    if t <= 3600:
        return high
    return max(low, high - (high - low) * (t - 3600) / 600)


def _zero(i: int, n: int, t: int) -> float:
    """最後一區一直沒有人,其他區正常。"""
    return 0.0 if i == n - 1 else _normal(i, n, t)


SCENARIOS = {
    "rising": Scenario("中間那一區慢慢上升到超標,再降回來(測告警產生和解除)", 4500, _rising),
    "zero": Scenario("最後一區一直是 0(測「真的沒人」和「沒資料」分得開)", 600, _zero),
    "dropout": Scenario("送到一半停住再繼續(測「資料中斷」)", 120, _normal, pause_at_s=60),
}


def metrics_message(
    scenario_id: str, zone: Zone, density: float, t: int, progress_ms: int, now_ms: int
) -> dict:
    """crowd.metrics 的一筆:t 秒結束的那個時間窗。

    progress_ms 是「觸發這次輸出的進度訊息」的送出時間,量延遲的起點。
    """
    event_time = BASE_MS + t * 1000
    count = round(density * zone.area_m2, 1)
    return {
        "event_id": f"{scenario_id}-m-{zone.zone_id}-{event_time}",
        "scenario_id": scenario_id,
        "source_type": "simulated",
        "event_time": event_time,
        "emitted_at": now_ms,
        "version": 1,
        "zone_id": zone.zone_id,
        "window_s": WINDOW_S,
        "count_est": count,
        "density": round(count / zone.area_m2, 4),
        "n_detections": round(count * 0.7),  # 隨便抓的比例:有些手機沒被偵測到
        "method": "baseline",
        "last_emitted_at": progress_ms,
    }


def prediction_message(
    scenario_id: str, zone: Zone, density_pred: float, t: int, now_ms: int
) -> dict:
    """crowd.predictions 的一筆:在 t 秒時預測 30 分鐘後。"""
    event_time = BASE_MS + t * 1000
    count = round(density_pred * zone.area_m2, 1)
    return {
        "event_id": f"{scenario_id}-p-{zone.zone_id}-{event_time}-{HORIZON_S}",
        "scenario_id": scenario_id,
        "source_type": "simulated",
        "event_time": event_time,
        "emitted_at": now_ms,
        "version": 1,
        "zone_id": zone.zone_id,
        "target_time": event_time + HORIZON_S * 1000,
        "horizon_s": HORIZON_S,
        "count_pred": count,
        "density_pred": round(count / zone.area_m2, 4),
        "model": "fake-v1",
    }


def messages_at(
    scenario: Scenario, scenario_id: str, zones: list[Zone], t: int, now_ms: int
) -> list[tuple[str, dict]]:
    """場景第 t 秒要送的所有訊息:[(topic, 訊息), …]。每一區都有,沒人的區也照送 0。"""
    n = len(zones)
    out = [
        (
            "crowd.metrics",
            metrics_message(scenario_id, zone, scenario.density(i, n, t), t, now_ms, now_ms),
        )
        for i, zone in enumerate(zones)
    ]
    if t % PREDICT_EVERY_S == 0:
        # 直接拿 30 分鐘後的「答案」當預測,等於假設模型完全準確;
        # 這裡只要測預測規則會不會動,不是測預測準不準。
        out += [
            (
                "crowd.predictions",
                prediction_message(
                    scenario_id, zone, scenario.density(i, n, t + HORIZON_S), t, now_ms
                ),
            )
            for i, zone in enumerate(zones)
        ]
    return out
