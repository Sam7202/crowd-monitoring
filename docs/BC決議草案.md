---
title: "B、C 決議草案"
created: 2026-12-11
updated: 2026-12-11
status: 草案(待 B、C 共同確認)
---

# B、C 決議草案

相關:[BC會議-訊息格式與約定](BC會議-訊息格式與約定.md)、[群眾壓力預警-BC時程表](群眾壓力預警-BC時程表.md)

逐項回答「B、C 併行開發評估與補充約定」第 4 節的十二個項目。每項的「決議」都是**提案**,開會時 C 同意就照做,不同意就當場改。決議跟會議文件不一樣的地方,列在最後一節。

## 總表

| # | 項目 | 決議重點 | 誰 | 期限 |
|---|---|---|---|---|
| 1 | JSON Schema、版本規則 | 照會議文件的欄位;`location.observations` 加 `record_type`;不認得的欄位一律忽略 | B 寫 Schema | 12/14 |
| 2 | Kafka 設定 | `location.observations` 只開 1 個 partition,其他 3 個;第一階段不改 | C | 12/14 |
| 3 | zones.json | 編號改成三位數 `atc-Z001`;先給一個測試場地 `test` | B | 測試場地 12/14;ATC 12/16 |
| 4 | SQL View | 先做 2 個;時間用 `timestamptz`;API 一定要帶 `scenario_id` | B | 測試腳本 12/18 |
| 5 | 時間窗、亂序、缺失、去重 | 重播每秒送一筆「進度」;每秒每區都輸出;C 用電腦時間判斷中斷 | B、C | 12/18 前講定 |
| 6 | Python、開發環境 | Python 3.12;每個服務各自一份 requirements.txt | 共同 | 12/14 |
| 7 | 假資料、測試、驗收 | 假資料 C 做;B 給範例訊息;12/18 先做一次小型整合 | B、C | 12/18 |
| 8 | DB 內部表結構 | B 第 3 週自己定,有兩條硬規定 | B | 12/27 |
| 9 | 告警門檻 | B 給人數分布,C 依此定;開發期先用暫定值 | B → C | 分布 12/27、門檻 1/10 |
| 10 | 預測模型 | 先做 ARIMA,每 60 秒算一次,預測 30 分鐘後 | B | 1/17 |
| 11 | Kubernetes | 第一階段不做 | — | — |
| 12 | CSI、probe.raw、device.status | 等 A 回來再定;topic 先不建 | — | — |

---

## 1. JSON Schema 與版本變更規則

**決議**
- 格式:JSON(UTF-8),Schema 用 JSON Schema draft 2020-12。
- 檔案位置:`contracts/schemas/location.observations.v1.json`、`crowd.metrics.v1.json`、`crowd.predictions.v1.json`。
- 欄位:照 [BC會議-訊息格式與約定](BC會議-訊息格式與約定.md) 的「欄位草稿」,另外有兩處修改:
  - `location.observations` 新增 `record_type`(見第 5 項)。
  - `crowd.metrics` 的 `last_emitted_at` 定義改了(見第 5 項)。
- Schema 設 `additionalProperties: true`;**讀的一方遇到不認得的欄位一律忽略**。這樣新增欄位時不會弄壞對方的程式。
- 版本規則:

| 改動 | 怎麼做 |
|---|---|
| 新增選填欄位 | `version` 不變;開 PR 讓對方知道就好 |
| 改欄位名稱、刪欄位、改型別、改意思 | `version` 加 1;要對方 review 同意;兩邊在同一個 PR 一起改好 |

- `contracts/examples/` 放每個 topic 幾筆手寫的範例訊息,CI 會檢查範例符不符合 Schema,兩邊的測試都可以拿來用。

## 2. Kafka Topic、Key、Partition、Consumer Group

**決議**

| topic | key | partition | 保留 | consumer group |
|---|---|---|---|---|
| `location.observations` | `zone_id`(進度訊息為 null) | **1** | 7 天 | `density` |
| `crowd.metrics` | `zone_id` | 3 | 7 天 | `predictor`、`analytics-writer`、`risk-engine`、`api-live` |
| `crowd.predictions` | `zone_id` | 3 | 7 天 | `analytics-writer`、`risk-engine`、`api-live` |

- **`location.observations` 只開 1 個 partition**。理由:第 5 項的「進度訊息」要保證排在同一秒所有偵測的**後面**才到;Kafka 只保證同一個 partition 裡照順序。只有 1 個 partition 就不用處理跨 partition 的順序問題。第一階段的資料量(WiDATC 約 400–500 人,10 倍速重播)一個 partition 就夠用。
- 第一階段**不改 partition 數**,要改的話兩人都同意。
- 每個 consumer group 都在 DB 寫好後(寫入程式)或處理完後(其他服務)才 commit offset,不用自動 commit。
- `api-live`(2026-12-11 補):C 的 API 直接讀 Kafka,用 WebSocket 即時推給儀表板;歷史資料才查 DB。只讀不寫,不影響 B。
- 連線位址(Kafka 設三個 listener):同一台電腦上的程式連 `localhost:9092`;compose 裡的容器連 `kafka:19092`;從別台電腦連實驗室那台(團隊共用機器)用 `<實驗室 IP>:9094`。
- 關掉自動建 topic(`auto.create.topics.enable=false`),topic 名稱打錯會直接報錯,不會默默建出一個新 topic。

## 3. zones.json 格式與測試區域

**決議**
- 格式照會議文件,**編號改成三位數**:`atc-Z001`、`dia-Z001`。ATC 的格子可能超過 99 個。
- 編號規則:從原點開始,先沿 x 方向、再沿 y 方向依序編號。
- 只收「有人走過的格子」:整個資料集裡從來沒有人出現過的格子就不列。
- `area_m2`:把格子再切成 1 m × 1 m 的小格,有人走過的小格數就是可走面積。邊界的格子會小於 100。
- **測試場地 `test`**:3 × 3 共 9 格(`test-Z001` 到 `test-Z009`),每格 100 m²。給 C 開發和 12/18 的整合測試用,B 在 12/14 前放進 `contracts/zones.json`。
- ATC 的實際格子:B 讀完資料後,12/16 前補上。

## 4. SQL View 介面與責任歸屬

**決議**
- 責任:analytics 的表、View、索引、測試腳本都是 B 的;C 只透過 View 讀,不碰 B 的表。
- 第一階段先做 2 個 View:

**`analytics.v_crowd_history`**(一列 = 某場景、某區、某一秒的人數)

| 欄位 | 型別 | 說明 |
|---|---|---|
| `scenario_id` | text | |
| `source_type` | text | `simulated` / `measured` |
| `zone_id` | text | |
| `event_time` | timestamptz | 時間窗的結束時間 |
| `window_s` | int | 30 |
| `count_est` | real | 人 |
| `density` | real | 人/m² |
| `n_detections` | int | |
| `method` | text | |

**`analytics.v_predictions`**(一列 = 某場景、某區、某次預測)

| 欄位 | 型別 | 說明 |
|---|---|---|
| `scenario_id` | text | |
| `source_type` | text | |
| `zone_id` | text | |
| `issued_time` | timestamptz | 預測算出來的時間(訊息裡的 `event_time`) |
| `target_time` | timestamptz | 預測的是哪個時間點 |
| `horizon_s` | int | 1800 |
| `count_pred` | real | |
| `density_pred` | real | |
| `model` | text | |

- 時間:Kafka 訊息用毫秒整數;**進 DB 後一律轉成 `timestamptz`**(方便用 `date_trunc` 做每小時統計)。儀表板用台北時間顯示。
- 查詢規則:C 的 API **一定要帶 `scenario_id`**,避免不同場景混在一起。B 在 `(scenario_id, zone_id, event_time)` 上建索引。
- 缺資料的意思:View 不補空格。查不到資料 = 那段時間沒有資料;還沒有預測 = `v_predictions` 查不到,API 回空陣列,儀表板顯示「尚無預測」。
- `v_hourly_statistics`、`v_density_trend`:**先不做**。儀表板真的需要時,C 提出要哪些欄位,B 再加。
- B 在 12/18 前提供 `b-data/sql/seed_test.sql`:建表、建 View、塞一小時的測試資料(`scenario_id = fake-seed`),C 可以在自己電腦上先開發 API。
- 權限:C 的 DB 帳號對 analytics 只有 View 的 SELECT 權限。帳號由 C 架 DB 時建。

## 5. 時間窗、事件時間推進、亂序、缺失、去重

這一項最重要,B、C 都要照這裡寫。

### 5.1 時間窗

- 30 秒、每秒更新一次,全部照 `event_time` 算,不看電腦時間。
- 時間窗結束在 t,就包含 `t − 30000 < event_time ≤ t` 的偵測。
- 輸出的 `event_time` = t(時間窗的結束時間)。
- 第一個完整的時間窗:**場景開始後滿 30 秒才開始輸出**。前 30 秒沒有輸出,儀表板顯示「尚無資料」。

### 5.2 進度訊息(推進事件時間)

重播每送完一秒的所有偵測,就在 `location.observations` 送一筆**進度訊息**,意思是「t 以前的偵測都送完了」。那一秒完全沒有偵測,也要照送。

`location.observations` 新增欄位 `record_type`:

| 值 | 意思 | 其他欄位 |
|---|---|---|
| `observation` | 一般的偵測 | 照原本的欄位 |
| `progress` | t 以前的偵測都送完了 | `zone_id`、`device_id`、`x`、`y` 為 null |
| `end` | 這個場景重播結束 | 同上 |

```json
{"record_type": "progress", "event_id": "wiatc-d1-s2-progress-1798732830000",
 "scenario_id": "wiatc-d1-s2", "source_type": "simulated",
 "event_time": 1798732830000, "emitted_at": 1796947230450, "version": 1,
 "zone_id": null, "device_id": null, "x": null, "y": null}
```

密度服務**每收到一筆進度訊息,就對 zones.json 裡該場地的每一區各輸出一筆 `crowd.metrics`**。收到 `end` 就清掉這個場景的狀態,不再輸出。

### 5.3 三種「沒有人數」的情況

| 情況 | B 怎麼輸出 | C 怎麼顯示 | 告警 |
|---|---|---|---|
| 系統正常,那區沒偵測到 | 照常輸出,`count_est` = 0、`n_detections` = 0 | 顯示 0 | 照常判斷 |
| 還沒有資料(前 30 秒、或場景還沒開始) | 不輸出 | 「尚無資料」 | 不判斷 |
| 資料來源中斷 | 不輸出(因為收不到進度) | 該場景**超過 10 秒(電腦時間)沒收到新的 `crowd.metrics`**,就顯示「資料中斷」,畫成灰色 | 不判斷人數規則;另外產生一筆「資料中斷」告警 |

判斷中斷**只能用電腦時間**:來源一停,事件時間也跟著停,用事件時間永遠看不出中斷。重播結束後也會進入「資料中斷」狀態,第一階段可以接受。

### 5.4 亂序與遲到

- 重播是單一程式,送出前先照 `event_time` 排序;加上 `location.observations` 只有 1 個 partition,第一階段**不會有亂序**。
- 密度服務收到 `event_time` ≤ 最後一次進度的偵測,視為遲到,直接丟掉,並在 log 記數量。第一階段不等遲到資料。
- 同一份資料要重跑(例如壓力測試),換一個 `scenario_id`。用同一個 `scenario_id` 重送,舊的偵測都會被當成遲到丟掉,不會重算。

### 5.5 場景隔離

- 密度服務、預測服務、風險引擎的記憶體狀態,一律按 `(scenario_id, zone_id)` 分開。
- 兩個場景可以同時重播,互不影響。

### 5.6 去重

| 誰 | 怎麼去重 |
|---|---|
| 寫入程式(B) | `event_id` 設唯一,`ON CONFLICT DO NOTHING`;DB 存好才 commit offset |
| 密度服務(B) | 不另外去重。重開時把 offset 往回調 30 秒重讀,重算的輸出 `event_id` 相同,由寫入程式擋掉 |
| 風險引擎(C) | 同一個 `(scenario_id, zone_id, 規則)` 在告警還沒解除前,不重複產生新告警 |

### 5.7 延遲怎麼量(順便定)

- `crowd.metrics` 的 `last_emitted_at` = **觸發這次輸出的那筆進度訊息的 `emitted_at`**。進度訊息一定在那一秒所有偵測之後送出,所以它就是「最後一筆」;那一秒完全沒偵測也有值,不會出現不存在的時間戳。
- 兩種延遲都記:

| 指標 | 起點 | 終點 | 誰量 |
|---|---|---|---|
| 後端延遲 | `last_emitted_at` | WebSocket 送出 | C |
| 端到端延遲 | `last_emitted_at` | 瀏覽器收到 | C |

- 第一階段所有服務和瀏覽器都在同一台電腦,不用對時。如果瀏覽器在別台電腦,就只報後端延遲。
- 比較 P95 時,重播倍率、場景、量測終點要一樣。
- 這兩個指標不包含「等時間窗滿」的 30 秒;告警反應時間之後要另外定義。

### 5.8 還沒有預測時

- 風險引擎只靠 `crowd.metrics` 就要能跑基本告警;預測規則等 `crowd.predictions` 有資料才啟用。
- 儀表板顯示「尚無預測」,不要顯示 0。

## 6. Python 版本及共用開發環境

**決議**
- Python 3.12。
- 每個服務一份 `requirements.txt`,版本號固定(`==`)。
- 共用套件:`confluent-kafka`(Kafka)、`psycopg[binary]` 3(PostgreSQL)、`pandas` + `pyarrow`(Parquet)、`jsonschema`(驗證訊息);B 另外用 `scipy`、`h5py`(讀 .mat)、`statsmodels`(ARIMA)。
- Kafka 用 KRaft 單機版、PostgreSQL 16;映像檔版本由 C 選好後寫死在 compose 裡。
- 前端框架由 C 決定。
- Git:`main` 不直接 push;分支用 `b/…`、`c/…` 開頭,開 PR 合併;**改 `contracts/` 一定要對方 review**。
- GitHub Actions 先做兩件事:檢查 `contracts/examples/` 符合 Schema、跑各服務的單元測試。
- 所有時間存 UTC,只有畫面顯示轉台北時間。

## 7. 假資料、測試方式及整合驗收標準

**假資料**
- **C 寫假資料 producer**(會議議程第 7 項選 b),照 Schema 送 `crowd.metrics`、`crowd.predictions`,`scenario_id` 用 `fake-` 開頭。
- 假資料至少要能模擬三種狀況:人數慢慢上升到超過門檻、某一區一直是 0、整個停送(測「資料中斷」)。
- B 提供:`contracts/examples/` 的範例訊息(12/14)、`seed_test.sql`(12/18)。

**測試方式**
- B:密度服務用小型手造資料寫單元測試,例如「Z001 有 3 筆偵測 → 期望輸出多少」;進度訊息、遲到丟棄、場景隔離各一個測試。
- C:風險引擎用假資料寫單元測試;三種顯示狀態各一個測試。

**整合驗收**

| 日期 | 驗收 |
|---|---|
| **12/18(新增)** | 小型整合:B 手寫幾筆 `crowd.metrics` 送進 C 架的 Kafka,C 的 `risk-engine` 收得到、解析得了;同一個 `event_id` 送兩次,確認去重行為(還沒做就記成待驗收) |
| 12/20 | 兩邊各自用測試資料跑通主要模組 |
| 1/3 | 端到端:WiATC 一段資料 1 倍速重播 → 儀表板每區有人數、超標會告警;同一段重播兩次,analytics 沒有重複資料 |
| 1/22 | 「跑起來」五件事都做到,並附數字:測試日 MAE、1 倍速和 10 倍速的後端與端到端 P95 延遲、最高可用重播倍率(lag 不會一直變大)、每個服務各關掉重開一次後 analytics 不掉資料也不重複、告警不重複 |

延遲先定一個暫定目標:1 倍速時端到端 P95 < 3 秒。量到實際數字後再調整。

## 8. PostgreSQL 內部資料表結構

**決議**:B 在第 3 週(12/27 前)寫寫入程式時自己定,不需要 C 同意,只要 View 的欄位不變。兩條硬規定:
- 每張表都有 `event_id` 唯一約束。
- 時間欄位用 `timestamptz`。

## 9. 實際告警門檻

**決議**
- 12/27 前,B 用訓練日的資料算出每一區密度的分布(P50、P90、P99),放進 analytics。
- C 依分布定第一版規則,1/10 前定案。
- 開發期間先用**暫定值**,只是為了測流程,不代表真的危險:
  - 密度 ≥ 0.5 人/m² → 告警
  - 5 分鐘內人數變成 2 倍以上 → 告警
  - 預測 30 分鐘後密度 ≥ 0.5 人/m² → 黃燈

## 10. LSTM / ARIMA 模型與更新頻率

**決議**
- 先做 ARIMA,每個場景每 60 秒(事件時間)算一次,預測 30 分鐘後。
- 訓練資料:每區每分鐘的**真值**人數,按天切。
- 預測服務啟動時,從 analytics 讀回最近 2 小時的人數當歷史。
- LSTM:1/10 查核點再決定要不要做;1/17 功能凍結前沒做完就不做。

## 11. Kubernetes

**決議**:第一階段不做,只用 Docker Compose。

## 12. CSI、probe.raw、device.status

**決議**:等 A 回來接硬體再定格式。第一階段**不建這三個 topic**,儀表板的設備面板先隱藏。

---

## 跟會議文件不一樣的地方

[BC會議-訊息格式與約定](BC會議-訊息格式與約定.md) 是開會前的草稿,以這份為準。改了這幾處:

| 項目 | 會議文件 | 這份 |
|---|---|---|
| `location.observations` 的 partition | 3 | **1**(配合進度訊息) |
| `location.observations` 欄位 | 沒有 `record_type` | **新增 `record_type`**:`observation` / `progress` / `end` |
| `last_emitted_at` | 窗內最後一筆偵測的 `emitted_at` | **觸發輸出的進度訊息的 `emitted_at`** |
| 區域編號 | `atc-Z07`(兩位數) | **`atc-Z007`(三位數)** |
| 延遲終點 | 儀表板或 WebSocket 擇一 | **兩個都量**:後端延遲、端到端延遲 |
| 假資料 | (a)、(b) 待選 | **(b) C 寫假資料 producer** |
| 整合 | 1/3 第一次接通 | **12/18 先做一次小型整合** |
| SQL View | 沒說誰做、做幾個 | **B 做 2 個**,另外兩個等需要再加 |

## 會後待辦

**B**
- [ ] 12/14:三個 JSON Schema、`contracts/examples/`、測試場地 `zones.json`
- [ ] 12/16:ATC 實際格子補進 `zones.json`
- [ ] 12/18:`seed_test.sql`;小型整合測試用的測試訊息

**C**
- [ ] 12/14:repo、Docker Compose(Kafka、PostgreSQL)、依第 2 項建 topic
- [ ] 12/18:假資料 producer;`risk-engine` 能收、能解析;小型整合測試
