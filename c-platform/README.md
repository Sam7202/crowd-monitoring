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

## fake-producer/

假裝成 B 的密度服務和預測服務,往 Kafka 送 `crowd.metrics`、`crowd.predictions`。B 的服務接上之前,風險引擎、API、儀表板都用它開發和測試。

```bash
python3.12 -m venv c-platform/.venv && source c-platform/.venv/bin/activate   # 第一次
pip install -r c-platform/fake-producer/requirements-dev.txt                  # 第一次

python c-platform/fake-producer/fake_producer.py rising --speed 60
python -m pytest c-platform/fake-producer
```

| 情境 | 內容 | 用來測 | 1 倍速要多久 |
|---|---|---|---|
| `rising` | `test-Z005` 從 0.1 慢慢上升到 0.8 人/m²,再降回來 | 告警產生和解除;預測會比實際早超標 | 約 75 分鐘(建議 `--speed 60`) |
| `zero` | `test-Z009` 一直是 0,但每秒照送 | 「真的沒人」和「沒資料」分得開 | 約 10 分鐘 |
| `dropout` | 送到一半停 20 秒再繼續 | 「資料中斷」 | 約 2 分鐘 |

- 每次執行都是新的 `scenario_id`,例如 `fake-rising-1223-120231`。
- 要測去重,用 `--run <名字>` 指定同一個名字跑兩次,`event_id` 會完全一樣。
- `dropout` 停多久照電腦時間算,不受 `--speed` 影響,因為判斷中斷也是照電腦時間。
- 用 `--pause` 改停送秒數。
- `zones.test.json` 是照決議第 3 項做的暫用測試場地。`contracts/zones.json` 有了以後,改用那一份並刪掉這個檔案。
- `contracts/schemas/` 有 JSON Schema 之後,測試會自動檢查假訊息符不符合;現在會顯示 2 個 skipped。
