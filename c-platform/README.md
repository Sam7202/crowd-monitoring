# c-platform(C 負責)

風險引擎、API + WebSocket、儀表板。

## infra/

給 `docker-compose.yml` 用的基礎設施腳本。啟動與連線方式見根目錄 [README](../README.md)。

| 檔案 | 用途 |
|---|---|
| `kafka/create-topics.sh` | kafka-init 容器執行:建三個 topic、檢查 partition 數;重複執行沒關係 |
| `postgres/init/01-roles-and-schemas.sh` | PostgreSQL 第一次啟動時執行:建 `b_writer`、`c_app` 帳號和 `analytics`、`platform` schema |
| `check.sh` | 啟動後檢查容器狀態、topic、DB 權限 |
| `check_kafka.py` | 從這台電腦連 Kafka 送一筆、收一筆,確認 listener 設對了 |
| `requirements.txt` | `check_kafka.py` 用的套件 |
