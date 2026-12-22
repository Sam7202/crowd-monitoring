"""從「這台電腦」連 Kafka,確認 listener 設對了。

Kafka 連線分兩步:client 先連你給的位址拿到 broker 清單,之後改連 broker「自己報的位址」
(advertised listener)。位址報錯的話,第一步會成功、送資料時才失敗,所以這裡真的送一筆、收一筆:
建一個暫時的 topic,送一筆、收回來比對,再把 topic 和 consumer group 刪掉,不碰正式的 topic。

用法:
  python c-platform/infra/check_kafka.py                     # 同一台電腦:127.0.0.1:9092
  python c-platform/infra/check_kafka.py <實驗室 IP>:9094    # 從別台電腦連實驗室那台

需要 confluent-kafka:pip install -r c-platform/infra/requirements.txt
"""

import sys
import time
import uuid

from confluent_kafka import Consumer, KafkaException, Producer
from confluent_kafka.admin import AdminClient, NewTopic

EXPECTED_PARTITIONS = {
    "location.observations": 1,
    "crowd.metrics": 3,
    "crowd.predictions": 3,
}


def main() -> int:
    bootstrap = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1:9092"
    print(f"連線到 {bootstrap}")

    admin = AdminClient({"bootstrap.servers": bootstrap})
    try:
        metadata = admin.list_topics(timeout=10)
    except KafkaException as e:
        print(f"失敗:連不上 {bootstrap}:{e}")
        return 1
    for broker in metadata.brokers.values():
        print(f"ok  broker 報的位址是 {broker.host}:{broker.port}")

    ok = True
    for name, want in EXPECTED_PARTITIONS.items():
        topic = metadata.topics.get(name)
        got = len(topic.partitions) if topic is not None and topic.error is None else None
        if got == want:
            print(f"ok  {name}  partitions={got}")
        else:
            print(f"失敗:{name} partitions={got},應該是 {want}")
            ok = False

    check_topic = f"connectivity-check-{uuid.uuid4().hex[:8]}"
    token = uuid.uuid4().hex
    admin.create_topics([NewTopic(check_topic, num_partitions=1, replication_factor=1)])[
        check_topic
    ].result(timeout=15)
    try:
        producer = Producer({"bootstrap.servers": bootstrap})
        producer.produce(check_topic, value=token.encode())
        if producer.flush(10) != 0:
            print("失敗:送不出去。broker 報的位址從這台電腦連不到,檢查 .env 的 KAFKA_LAN_HOST")
            return 1

        consumer = Consumer(
            {
                "bootstrap.servers": bootstrap,
                "group.id": check_topic,
                "auto.offset.reset": "earliest",
                "enable.auto.commit": False,
            }
        )
        consumer.subscribe([check_topic])
        received = None
        deadline = time.monotonic() + 20
        while received is None and time.monotonic() < deadline:
            msg = consumer.poll(1.0)
            if msg is not None and msg.error() is None:
                received = msg.value().decode()
        consumer.close()
    finally:
        admin.delete_topics([check_topic])[check_topic].result(timeout=15)
        try:
            admin.delete_consumer_groups([check_topic])[check_topic].result(timeout=15)
        except KafkaException:
            pass  # group 沒建起來(例如收訊息前就失敗)就不用刪

    if received == token:
        print("ok  送一筆、收一筆成功")
    else:
        print("失敗:送出去了但 20 秒內沒收回來")
        ok = False

    print("全部通過" if ok else "有項目失敗")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
