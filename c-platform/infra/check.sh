#!/bin/sh
# docker compose up 之後跑這支,確認基礎設施設對了:
#   1. kafka、postgres 健康,kafka-init 跑完沒出錯
#   2. 三個 topic 的 partition 數、保留天數;broker 關掉了自動建 topic
#   3. DB 帳號權限:b_writer / c_app 各自只能動自己的 schema,c_app 只讀得到 B 開放的 View
#
# 用法(在 repo 根目錄):sh c-platform/infra/check.sh
# 測試會建幾個 _check_ 開頭的暫時表,跑完自動刪掉。
set -eu
cd "$(dirname "$0")/../.."

fail() { echo "失敗:$*" >&2; exit 1; }

echo "== 容器狀態 =="
# 剛 up 完服務可能還在啟動,kafka-init 也要等 Kafka 健康後才開始建 topic,
# 所以先等一下(最多 120 秒),不要一看到還沒好就判失敗。
waited=0
tick() {
  waited=$((waited + 1))
  [ "$waited" -le 120 ] || fail "$1"
  sleep 1
}
for svc in kafka postgres; do
  while health=$(docker compose ps --format '{{.Health}}' "$svc"); [ "$health" = "starting" ]; do
    tick "$svc 等了 120 秒還沒啟動好"
  done
  [ "$health" = "healthy" ] || fail "$svc 狀態是「${health:-沒有在跑}」,不是 healthy。先 docker compose up -d"
  echo "ok  $svc healthy"
done
while init=$(docker compose ps -a --format '{{.State}} {{.ExitCode}}' kafka-init); \
      [ "${init%% *}" = "running" ] || [ "${init%% *}" = "created" ]; do
  tick "kafka-init 等了 120 秒還沒跑完,看 docker compose logs kafka-init"
done
[ "$init" = "exited 0" ] || fail "kafka-init 狀態是「${init:-沒有跑過}」,看 docker compose logs kafka-init"
echo "ok  kafka-init 跑完(exit 0)"

echo "== Kafka topic =="
kafka() { docker compose exec -T -e KAFKA_HEAP_OPTS=-Xmx64m kafka "$@"; }
desc=$(kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka:19092 --describe)
for pair in location.observations:1 crowd.metrics:3 crowd.predictions:3; do
  name=${pair%%:*}
  want=${pair##*:}
  line=$(printf '%s\n' "$desc" | grep "Topic: $name[[:space:]].*PartitionCount" || true)
  [ -n "$line" ] || fail "找不到 topic $name"
  printf '%s' "$line" | grep -q "PartitionCount: $want[[:space:]]" || fail "$name 的 partition 數不是 $want:$line"
  printf '%s' "$line" | grep -q "retention.ms=604800000" || fail "$name 的保留時間不是 7 天:$line"
  echo "ok  $name  partitions=$want  保留 7 天"
done
auto=$(kafka /opt/kafka/bin/kafka-configs.sh --bootstrap-server kafka:19092 \
         --describe --entity-type brokers --entity-name 1 --all \
       | grep -o 'auto.create.topics.enable=[a-z]*' | head -n 1)
[ "$auto" = "auto.create.topics.enable=false" ] || fail "自動建 topic 沒有關掉($auto)"
echo "ok  自動建 topic 已關閉"

echo "== DB 帳號權限 =="
# 用帳號密碼走 TCP 連線(跟服務連 DB 的方式一樣),順便驗證密碼。密碼只在容器裡讀,不會印出來。
psql_as() {  # psql_as <帳號> <SQL>
  docker compose exec -T -e PGUSER="$1" -e SQL="$2" postgres sh -c '
    if [ "$PGUSER" = b_writer ]; then PGPASSWORD=$B_WRITER_PASSWORD; else PGPASSWORD=$C_APP_PASSWORD; fi
    export PGPASSWORD
    psql -h 127.0.0.1 -d crowd -v ON_ERROR_STOP=1 -qtA -c "$SQL"' 2>&1
}
expect_ok() {  # expect_ok <說明> <帳號> <SQL>
  if out=$(psql_as "$2" "$3"); then echo "ok  $1"; else fail "$1:$out"; fi
}
expect_denied() {  # expect_denied <說明> <帳號> <SQL>
  if out=$(psql_as "$2" "$3"); then fail "$1:應該被拒絕,卻成功了"; fi
  case $out in
    *"permission denied"*) echo "ok  $1(被拒絕)" ;;
    *) fail "$1:預期 permission denied,實際:$out" ;;
  esac
}
cleanup() {
  psql_as b_writer "DROP VIEW IF EXISTS analytics._check_v; DROP TABLE IF EXISTS analytics._check_t;" > /dev/null 2>&1 || true
  psql_as c_app "DROP TABLE IF EXISTS platform._check_p;" > /dev/null 2>&1 || true
}
trap cleanup EXIT
cleanup

tz=$(psql_as c_app "SHOW timezone;")
[ "$tz" = "UTC" ] || fail "DB 時區是 $tz,應該是 UTC"
echo "ok  DB 時區 UTC"

expect_ok     "b_writer 可以在 analytics 建表、建 View、開放 View 給 c_app" b_writer \
  "CREATE TABLE _check_t (id int); INSERT INTO _check_t VALUES (1);
   CREATE VIEW _check_v AS SELECT id FROM _check_t;
   GRANT SELECT ON _check_v TO c_app;"
expect_ok     "c_app 讀得到 B 開放的 View"            c_app    "SELECT count(*) FROM analytics._check_v;"
expect_denied "c_app 不能直接讀 B 的表"               c_app    "SELECT * FROM analytics._check_t;"
expect_denied "c_app 不能在 analytics 建表"           c_app    "CREATE TABLE analytics._check_x (id int);"
expect_ok     "c_app 可以在 platform 建表"            c_app    "CREATE TABLE _check_p (id int);"
expect_denied "b_writer 不能讀 platform"              b_writer "SELECT * FROM platform._check_p;"
expect_denied "b_writer 不能在 platform 建表"         b_writer "CREATE TABLE platform._check_x (id int);"
expect_denied "c_app 不能在 public 建表"              c_app    "CREATE TABLE public._check_x (id int);"
expect_denied "b_writer 不能在 public 建表"           b_writer "CREATE TABLE public._check_x (id int);"

echo
echo "全部通過。從這台電腦連 Kafka 的檢查:python c-platform/infra/check_kafka.py"
