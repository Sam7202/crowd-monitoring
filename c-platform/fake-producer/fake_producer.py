"""假資料 producer:假裝成 B 的密度服務和預測服務,往 Kafka 送 crowd.metrics、crowd.predictions。

用法(在 repo 根目錄):
  python c-platform/fake-producer/fake_producer.py rising --speed 60
  python c-platform/fake-producer/fake_producer.py dropout
  python c-platform/fake-producer/fake_producer.py zero --run test1

每次執行預設都是新的 scenario_id(fake-<情境>-<時間>)。
用 --run 指定同一個名字跑兩次,event_id 會完全一樣,可以拿來測去重。

環境變數:
  KAFKA_BOOTSTRAP  Kafka 位址,預設 127.0.0.1:9092
  ZONES_FILE       區域表,預設用同資料夾的 zones.test.json
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

from confluent_kafka import KafkaException, Producer

from fakedata import BASE_MS, SCENARIOS, WINDOW_S, Scenario, Zone, load_zones, messages_at

TOPICS = ("crowd.metrics", "crowd.predictions")


def log(text: str) -> None:
    print(f"{datetime.now():%H:%M:%S} {text}", flush=True)


def now_ms() -> int:
    return time.time_ns() // 1_000_000


def wait_for_kafka(producer: Producer, bootstrap: str) -> None:
    """等到連得上、而且 topic 都建好了才開始送。"""
    while True:
        try:
            topics = producer.list_topics(timeout=5).topics
            missing = [t for t in TOPICS if t not in topics]
            if not missing:
                return
            log(f"Kafka 連上了,但還沒有 topic {missing},3 秒後再試")
        except KafkaException as e:
            log(f"連不上 Kafka({bootstrap}),3 秒後再試:{e}")
        time.sleep(3)


class Sender:
    def __init__(self, producer: Producer):
        self.producer = producer
        self.delivered = 0
        self.failed = 0

    def _on_delivery(self, err, msg) -> None:
        # produce() 只是放進本機的緩衝區;Kafka 真的收下或失敗,結果才會從這裡回報。
        if err is None:
            self.delivered += 1
        else:
            self.failed += 1
            log(f"送出失敗({msg.topic()}):{err}")

    def send(self, topic: str, message: dict) -> None:
        # key 用 zone_id:同一區的訊息會進同一個 partition,順序才不會亂。
        value = json.dumps(message, ensure_ascii=False).encode()
        while True:
            try:
                self.producer.produce(
                    topic, key=message["zone_id"], value=value, on_delivery=self._on_delivery
                )
                return
            except BufferError:  # 緩衝區滿了,等 Kafka 收掉一些再放
                self.producer.poll(1)


def run(
    sender: Sender, scenario: Scenario, scenario_id: str, zones: list[Zone], speed: float, pause: float
) -> None:
    start = time.monotonic()
    last_log = start
    for t in range(WINDOW_S, scenario.duration_s + 1):
        if t == scenario.pause_at_s:
            sender.producer.flush(10)
            log(f"停送 {pause:g} 秒(照電腦時間,不受 --speed 影響)")
            time.sleep(pause)
            start += pause
            log("繼續送")

        # 每一秒該在什麼時候送,都從起點算,誤差才不會一秒一秒累積。
        delay = start + (t - WINDOW_S) / speed - time.monotonic()
        if delay > 0:
            time.sleep(delay)

        batch = messages_at(scenario, scenario_id, zones, t, now_ms())
        for topic, message in batch:
            sender.send(topic, message)
        sender.producer.poll(0)  # 讓送達結果的回報有機會執行

        if time.monotonic() - last_log >= 5:
            last_log = time.monotonic()
            top = max((m for name, m in batch if name == "crowd.metrics"), key=lambda m: m["density"])
            log(f"場景第 {t} 秒  最高 {top['zone_id']} {top['density']:.2f} 人/m²  已送達 {sender.delivered} 筆")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="往 Kafka 送假的人數和預測")
    parser.add_argument(
        "scenario", choices=SCENARIOS, help=";".join(f"{k}:{v.description}" for k, v in SCENARIOS.items())
    )
    parser.add_argument("--speed", type=float, default=1, help="幾倍速,預設 1")
    parser.add_argument("--pause", type=float, default=20, help="dropout 停送幾秒(電腦時間),預設 20")
    parser.add_argument("--run", help="這次執行的名字,預設用現在時間;同名重跑會送出一樣的 event_id")
    parser.add_argument("--site", default="test", help="用區域表裡的哪個場地,預設 test")
    args = parser.parse_args()
    if args.speed <= 0:
        parser.error("--speed 要大於 0")
    if args.pause < 0:
        parser.error("--pause 不能是負的")
    return args


def main() -> int:
    args = parse_args()
    bootstrap = os.environ.get("KAFKA_BOOTSTRAP", "127.0.0.1:9092")
    zones_file = Path(os.environ.get("ZONES_FILE", Path(__file__).with_name("zones.test.json")))
    zones = load_zones(zones_file, args.site)
    scenario = SCENARIOS[args.scenario]
    scenario_id = f"fake-{args.scenario}-{args.run or datetime.now().strftime('%m%d-%H%M%S')}"

    producer = Producer(
        {
            "bootstrap.servers": bootstrap,
            # 網路不穩、client 自動重送時,Kafka 不會多存一筆,順序也不會亂。
            "enable.idempotence": True,
            # 斷線後至少隔 1 秒再重連(預設 0.1 秒,Kafka 沒開時 log 會洗版)。
            "reconnect.backoff.ms": 1000,
        }
    )
    sender = Sender(producer)
    try:
        wait_for_kafka(producer, bootstrap)
        minutes = (scenario.duration_s - WINDOW_S) / args.speed / 60
        log(f"{scenario_id}:{scenario.description}")
        log(f"{len(zones)} 區,{args.speed:g} 倍速,約 {minutes:.1f} 分鐘;事件時間從 {BASE_MS} 開始")
        run(sender, scenario, scenario_id, zones, args.speed, args.pause)
    except KeyboardInterrupt:
        log("收到 Ctrl+C,把還沒送完的送完就結束")
    unsent = producer.flush(30)
    log(f"結束:送達 {sender.delivered} 筆,失敗 {sender.failed} 筆,沒送出 {unsent} 筆")
    return 1 if sender.failed or unsent else 0


if __name__ == "__main__":
    sys.exit(main())
