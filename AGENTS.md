# 開發規則(給 AI 工具和組員)

Codex 讀這份,Claude Code 透過 `CLAUDE.md` 也會讀這份。兩人的 AI 工具照同一套規則。

## 專案

被動 Wi-Fi 群眾密度監控平台,第一階段用 Hao 2024 公開資料集重播,做即時監控:人數估計、預測、告警、儀表板。

介面約定一律以 `docs/BC決議草案.md` 為準;時程見 `docs/群眾壓力預警-BC時程表.md`。

## 誰負責哪裡

| 路徑 | 負責人 | AI 可以改嗎 |
|---|---|---|
| `b-data/` | B | 只有 B 的 AI 可以改 |
| `c-platform/`、`docker-compose.yml`、`.github/` | C | 只有 C 的 AI 可以改 |
| `contracts/`、`docs/`、`AGENTS.md` | B、C 共同 | **不要自己改**;需要改時先說明理由,由人決定 |
| `a-edge/`(之後 A 加入才會有) | A | 只有 A 的 AI 可以改 |

如果任務需要改到別人負責的路徑,停下來,說明要改什麼、為什麼,讓人去跟對方討論。

## 一定要遵守的介面規則

- 訊息格式照 `contracts/schemas/` 的 JSON Schema;讀的一方遇到不認得的欄位要忽略,不能報錯。
- 時間:Kafka 訊息用 Unix epoch 毫秒整數;`event_time` 是資料時間,`emitted_at` 是送出時的電腦時間。時間窗、預測照 `event_time` 算;判斷資料中斷照電腦時間。
- `event_id` 用固定規則組成,不能用隨機 UUID。
- 真值(Hao 的 corrected 檔)不能送進 Kafka,只能離線評估和訓練用。
- B 的串流服務只寫 Kafka;只有寫入程式(analytics writer)寫 DB。
- 寫 DB 的程式:DB transaction 成功後才 commit Kafka offset;`event_id` 唯一,`ON CONFLICT DO NOTHING`。
- 狀態一律按 `(scenario_id, zone_id)` 分開。

## 程式寫法

- Python 3.12;每個服務一份 `requirements.txt`,版本用 `==` 固定。
- 連線位址、密碼、路徑都從環境變數讀(見 `.env.example`),不要寫死 `localhost` 或本機路徑。
- 連不上 Kafka 或 DB 時等幾秒重試,不要直接結束程式。
- log 輸出到 stdout,不要寫檔案。
- 新功能附單元測試;改到訊息格式相關的程式,要用 `contracts/examples/` 的範例測。

## 不要做的事

- 不要 commit 資料檔(`.mat`、`.parquet`、`data/`)和 `.env`。
- 不要直接 push 到 `main`;開分支(`b/…`、`c/…`)再開 PR。
- 不要自己改 Kafka topic 的 partition 數。
