---
title: "B、C 第一次會議:訊息格式與約定"
created: 2026-12-11
updated: 2026-12-11
---

# B、C 第一次會議:訊息格式與約定

相關:[群眾壓力預警-BC時程表](群眾壓力預警-BC時程表.md)、[probe系統架構與分工.pdf](probe系統架構與分工.pdf)

> **2026-12-11 更新**:各項的建議決議已整理在 [BC決議草案](BC決議草案.md),有幾處跟本文不同(partition 數、`record_type`、`last_emitted_at`、區域編號等),**以決議草案為準**。

**目標**:把約定定下來,之後 B、C 可以各自開發,不用互相等。每一項都先附了建議,照著過一遍,有異議再改;決議直接寫在各項的「決議」那行。

**會前 B 準備**:下面的欄位草稿看過一遍;如果 Hao 資料已經下載,先看座標範圍(第 5 項會用到)。

---

## 議程

### 1. 訊息格式

- [ ] 用 JSON,另寫 JSON Schema 放 `contracts/`
- [ ] 確認三個 topic 的欄位(見下方「欄位草稿」)
- [ ] 改格式的規則:兩人都同意才改,`version` 加 1

決議:

### 2. 時間怎麼表示

- [ ] 每筆都有兩個時間:`event_time`(資料裡的時間)、`emitted_at`(送出時的電腦時間),都用毫秒整數(Unix epoch ms)
- [ ] 重播時把 Hao 資料的相對秒數接到一個固定的起始時間,例如 2027-01-01 00:00(UTC+8)
- [ ] 時間窗、預測一律照 `event_time` 算,不用電腦時間;這樣 10 倍速重播的結果會跟 1 倍速一樣

決議:

### 3. 端到端延遲怎麼量

- [ ] 定義:重播送出 → 儀表板收到
- [ ] 重播在每筆 `location.observations` 寫 `emitted_at`
- [ ] 密度服務算完一個時間窗,把窗內最後一筆的 `emitted_at` 放進 `crowd.metrics` 的 `last_emitted_at`
- [ ] C 在儀表板(或 WebSocket 送出時)記錄收到的時間,兩者相減就是延遲,取 P95

決議:

### 4. 人數還是密度

- [ ] `crowd.metrics` 兩個都給:`count_est`(人)和 `density`(人/m²)
- [ ] 密度 = 人數 ÷ 區域面積,面積記在區域表

決議:

### 5. 區域怎麼切

- [ ] 作法:10 m × 10 m 格子
- [ ] 編號加場地前綴,避免兩個場地撞號:`atc-Z01`、`dia-Z01`(WiDIA 要做跨場地測)
- [ ] 區域表放 `contracts/zones.json`,B、C 讀同一份;C 匯入 platform schema
- [ ] 邊界的格子如果只有一部分是可走的區域,`area_m2` 填實際可走面積
- [ ] 實際格子:等 B 讀完資料、知道座標範圍後補上(第 1 週內)

決議:

### 6. Kafka 設定

| topic | key | partition | 保留 | 誰寫 | 誰讀(consumer group) |
|---|---|---|---|---|---|
| `location.observations` | `zone_id` | 3 | 7 天 | 重播(B) | `density`(B) |
| `crowd.metrics` | `zone_id` | 3 | 7 天 | 密度服務(B) | `predictor`(B)、`analytics-writer`(B)、`risk-engine`(C) |
| `crowd.predictions` | `zone_id` | 3 | 7 天 | 預測(B) | `analytics-writer`(B)、`risk-engine`(C) |
| `probe.raw` | — | — | — | 之後 A 接 sniffer 再定 | |
| `device.status` | — | — | — | 之後 A 接設備管理再定 | |

- [ ] key 用 `zone_id`:同一區的資料一定照順序到
- [ ] 保留 7 天:方便重讀、補歷史
- [ ] partition 數和保留天數 C 可以依機器調整

決議:

### 7. 假資料

- [ ] 選一種:(a) B 先給一份 10 分鐘的 `crowd.metrics` 範例檔;(b) C 照 JSON Schema 自己寫假資料 producer
- [ ] 不管哪種,假資料的 `source_type` 都標 `simulated`,`scenario_id` 用 `fake-*` 開頭,之後好清掉

決議:

### 8. repo 和開發環境

- [ ] 一個 repo,結構:

```
contracts/          # JSON Schema、zones.json(改動要兩人同意)
b-data/             # B:重播、密度服務、預測、寫入程式、離線分析
c-platform/         # C:風險引擎、API、儀表板
docker-compose.yml  # C 整合
```

- [ ] 每個服務各一個 Dockerfile,B 寫 B 的,compose 由 C 整合
- [ ] Python 版本:
- [ ] 分支規則:各自開分支,改 `contracts/` 要對方 review

決議:

### 9. 時程

- [ ] 查核點:12/20 各自用假資料跑得動、1/3 端到端接通、1/10 檢查要不要降級、1/17 功能凍結、1/22 demo
- [ ] 每週對進度的時間:週日晚上 30 分鐘

決議:

---

## 欄位草稿

### 共同欄位(三個 topic 都有)

| 欄位 | 型別 | 說明 |
|---|---|---|
| `event_id` | string | 用固定規則組出來,不能隨機;同一筆資料重送時 ID 一樣,寫入程式才能去重 |
| `scenario_id` | string | 哪份資料,例如 `wiatc-d1-s2`(WiATC 第 1 天第 2 段)、`widatc-d1` |
| `source_type` | string | `simulated` 或 `measured` |
| `event_time` | int(ms) | 資料裡的時間 |
| `emitted_at` | int(ms) | 這筆送出時的電腦時間 |
| `version` | int | 訊息格式版本,從 1 開始 |

同一份資料要當成不同場景重跑時(例如壓力測試),換一個 `scenario_id`,不然會被當成重複資料去掉。

### `location.observations`(重播 → 密度服務)

| 欄位 | 型別 | 說明 |
|---|---|---|
| `device_id` | string 或 null | 裝置 ID。Hao 的 README 說 wifi 檔是「每秒一個 cell,裡面是被偵測到的裝置的模擬位置」,**看起來沒有 ID**,下載後確認;沒有就填 null |
| `x`、`y` | float(m) | 定位位置 |
| `zone_id` | string | 重播依 `zones.json` 算好再送 |

`event_id` 規則:`{scenario_id}-{event_time}-{device_id}`;沒有 device_id 就用該秒內的序號。

```json
{"event_id": "wiatc-d1-s2-1798732800000-d042", "scenario_id": "wiatc-d1-s2",
 "source_type": "simulated", "event_time": 1798732800000, "emitted_at": 1796947200123,
 "version": 1, "device_id": "d042", "x": 31.2, "y": 18.5, "zone_id": "atc-Z07"}
```

### `crowd.metrics`(密度服務 → 預測、寫入程式、風險引擎)

| 欄位 | 型別 | 說明 |
|---|---|---|
| `zone_id` | string | |
| `window_s` | int | 時間窗長度,30 |
| `count_est` | float | 估計人數 |
| `density` | float | 人/m² |
| `n_detections` | int | 窗內的原始偵測數,除錯和校正用 |
| `method` | string | `baseline`、`calibrated` 或 `ratecount` |
| `last_emitted_at` | int(ms) | 窗內最後一筆 observation 的 `emitted_at`,量延遲用 |

`event_time` 是時間窗的結束時間。`event_id` 規則:`{scenario_id}-m-{zone_id}-{event_time}`。

```json
{"event_id": "wiatc-d1-s2-m-atc-Z07-1798732830000", "scenario_id": "wiatc-d1-s2",
 "source_type": "simulated", "event_time": 1798732830000, "emitted_at": 1796947230456,
 "version": 1, "zone_id": "atc-Z07", "window_s": 30, "count_est": 23.4,
 "density": 0.234, "n_detections": 17, "method": "calibrated",
 "last_emitted_at": 1796947230120}
```

### `crowd.predictions`(預測 → 寫入程式、風險引擎)

| 欄位 | 型別 | 說明 |
|---|---|---|
| `zone_id` | string | |
| `target_time` | int(ms) | 預測的是哪個時間點 |
| `horizon_s` | int | 預測多久之後,1800 |
| `count_pred` | float | 預測人數 |
| `density_pred` | float | 預測密度 |
| `model` | string | 例如 `arima-v1` |

`event_time` 是預測算出來的時間,`target_time` = `event_time` + `horizon_s` × 1000。`event_id` 規則:`{scenario_id}-p-{zone_id}-{event_time}-{horizon_s}`。多久算一次,第 5 週做預測時再定。

```json
{"event_id": "wiatc-d1-s2-p-atc-Z07-1798732860000-1800", "scenario_id": "wiatc-d1-s2",
 "source_type": "simulated", "event_time": 1798732860000, "emitted_at": 1796947260789,
 "version": 1, "zone_id": "atc-Z07", "target_time": 1798734660000, "horizon_s": 1800,
 "count_pred": 41.0, "density_pred": 0.41, "model": "arima-v1"}
```

### `contracts/zones.json`

```json
{"version": 1,
 "sites": [{"site": "atc", "cell_m": 10, "origin": "待確認",
   "zones": [{"zone_id": "atc-Z01", "x_min": 0, "x_max": 10, "y_min": 0, "y_max": 10, "area_m2": 100},
             {"zone_id": "atc-Z02", "x_min": 10, "x_max": 20, "y_min": 0, "y_max": 10, "area_m2": 64}]}]}
```

以上數字都是示意,實際值等讀完資料再填。

---

## 之後再定

| 題目 | 什麼時候 | 誰 |
|---|---|---|
| 告警門檻 | 跑出 Hao 資料各區的人數分布後(第 3–4 週) | B 給分布,C 定規則 |
| analytics 的表結構 | 寫寫入程式時(第 3 週) | B;C 只需要知道唯讀 view 長什麼樣 |
| DB 帳號權限(B 只能寫 analytics;C 讀 analytics 只能讀) | 架 DB 時(第 2–3 週) | C |
| 預測多久算一次、預測幾分鐘後 | 做預測時(第 5 週) | B |
| `probe.raw`、`device.status` 的格式 | A 回來接硬體時 | A、B、C |

---

## 會後各自要做(第 1 週)

**B**
- [ ] .mat 轉 Parquet,確認欄位(時間單位、座標範圍、wifi 檔有沒有裝置 ID)
- [ ] 依座標範圍填好 `zones.json`
- [ ] 把決議的欄位寫成 JSON Schema 放 `contracts/`
- [ ] (如果第 7 項選 a)做 10 分鐘的 `crowd.metrics` 範例檔

**C**
- [ ] 開 repo,建好資料夾結構
- [ ] Docker Compose 架 Kafka、PostgreSQL,依第 6 項建 topic
- [ ] (如果第 7 項選 b)寫假資料 producer
