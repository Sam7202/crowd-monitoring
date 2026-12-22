#!/bin/sh
# 建立第一階段的三個 topic,再檢查 partition 數對不對。
# 由 docker-compose.yml 的 kafka-init 容器執行;重複執行沒關係。
#
# partition 數、保留天數照 docs/BC決議草案.md 第 2 項,第一階段不改。
# location.observations 只開 1 個 partition:進度訊息要排在同一秒所有偵測的後面,
# Kafka 只保證同一個 partition 內照順序。
set -eu

BOOTSTRAP="${KAFKA_BOOTSTRAP:-kafka:19092}"
TOPICS_CMD=/opt/kafka/bin/kafka-topics.sh
RETENTION_MS=604800000   # 7 天

create() {
  name=$1
  partitions=$2
  "$TOPICS_CMD" --bootstrap-server "$BOOTSTRAP" --create --if-not-exists \
    --topic "$name" --partitions "$partitions" --replication-factor 1 \
    --config retention.ms="$RETENTION_MS"
}

# --if-not-exists 遇到已存在的 topic 不會改它,所以另外檢查 partition 數,
# 避免有人手動建錯了還以為沒問題。
check() {
  name=$1
  want=$2
  got=$("$TOPICS_CMD" --bootstrap-server "$BOOTSTRAP" --describe --topic "$name" \
        | sed -n 's/.*PartitionCount: *\([0-9][0-9]*\).*/\1/p' | head -n 1)
  if [ "$got" != "$want" ]; then
    echo "錯誤:$name 有 ${got:-?} 個 partition,應該是 $want" >&2
    exit 1
  fi
  echo "ok  $name  partitions=$got"
}

create location.observations 1
create crowd.metrics 3
create crowd.predictions 3

check location.observations 1
check crowd.metrics 3
check crowd.predictions 3

echo "topic 建立完成"
