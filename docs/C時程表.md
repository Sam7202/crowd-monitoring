---
title: "C(平台後端)時程表:1/22 demo"
created: 2026-12-11
updated: 2026-12-11
---

# C(平台後端)時程表:1/22 demo

相關:[群眾壓力預警-BC時程表](群眾壓力預警-BC時程表.md)、[BC決議草案](BC決議草案.md)、[BC會議-訊息格式與約定](BC會議-訊息格式與約定.md)

日期、查核點跟 B、C 共同時程表一致;C 要交的東西以 [BC決議草案](BC決議草案.md) 為準。

## C 要交的東西

1/22 demo 時,C 負責的部分要做到:

1. `docker compose up` 一個指令啟動全部服務(Kafka、PostgreSQL、B 的服務、C 的服務)。
2. 儀表板即時顯示各區人數、熱力圖、告警,三種狀態(尚無資料、正常、資料中斷)分得清楚。
3. 風險引擎:密度超標、上升太快、預測超標、資料中斷四種告警,而且不重複。
4. 效能報告:後端與端到端 P95 延遲、最高可用重播倍率、故障恢復結果。
5. GitHub Actions:自動檢查訊息格式、跑測試、建映像檔。

份量約 9.5(Kafka 與 PostgreSQL 2、風險引擎 1、API + WebSocket 2、儀表板 2、CI/CD 1、效能與故障測試 1、假資料 0.5)。

## 用哪台機器

| 機器 | 規格 | 用途 |
|---|---|---|
| 自己的 Mac | M1、8 GB | 平常寫程式:Docker 只跑 Kafka、PostgreSQL,自己的服務直接在 Mac 上跑 |
| **實驗室 Windows** | 16 GB、Windows 11、有管理員權限 | **團隊共用**:12/18 小型整合、1/3 端到端、壓力測試、1/22 demo;B 從自己的電腦連進來 |
| 備用 Windows 桌機 | 32 GB | 備援:實驗室那台出問題時頂上 |

壓力測試和 demo 用同一台(實驗室),效能報告的數字才會跟 demo 一致。

## 架構裡 C 的部分

```
B 的服務 ──▶ Kafka ──┬──▶ 風險引擎(C) ──▶ platform.alerts
                    │
                    └──▶ API(C)── WebSocket ──▶ 儀表板(C)
                              ▲
     analytics 的 View(B)─────┘ 歷史查詢
     platform.alerts ─────────┘ 告警列表
```

- **即時資料**:API 直接讀 Kafka(consumer group `api-live`),收到就用 WebSocket 推出去。這樣延遲最短,也最好量。
- **歷史資料**:API 查 B 的 View(`v_crowd_history`、`v_predictions`)。
- **告警**:風險引擎存進 `platform.alerts`;API 每秒查一次有沒有新告警再推出去(第一階段夠用,不用另外開 topic)。

## 總覽

| 週 | 日期 | C 做什麼 | 從 B 拿到什麼 | 查核點 |
|---|---|---|---|---|
| 1 | 12/11–12/14 | repo、compose(Kafka、PostgreSQL)、建 topic、DB 帳號 | JSON Schema、範例訊息、測試場地 zones.json(12/14) | **12/14:compose 起得來** |
| 2 | 12/15–12/20 | 實驗室機器設定、假資料 producer、platform schema、風險引擎 v0、API 骨架 | ATC zones.json(12/16)、seed_test.sql(12/18) | **12/18 小型整合**、**12/20 各自跑得動** |
| 3 | 12/21–12/27 | WebSocket、儀表板 v0、歷史查詢 API;試包自己的容器 | 人數分布(12/27) | |
| 4 | 12/28–1/3 | compose 整合全部服務、健康檢查 | B 的 Dockerfile | **1/3:端到端接通** |
| 5 | 1/4–1/10 | 儀表板完整版、四種告警規則、GitHub Actions | | **1/10:定告警門檻、判斷要不要降級** |
| 6 | 1/11–1/17 | 故障恢復、重播去重、延遲量測工具 | 預測服務上線 | **1/17:功能凍結** |
| 7 | 1/18–1/24 | 壓力測試、效能報告、demo 彩排 | 誤差報告 | **1/22:demo** |
| 8 | 1/25–1/29 | 緩衝:修問題、README | | |

1/1 放假;第 6 週可能撞期末,所以排得比較輕。

## 每週細項

### 第 1 週(12/11–12/14):環境先起來,B 才能開工

- [ ] 開 repo:`contracts/`、`b-data/`、`c-platform/`、`docker-compose.yml`;`main` 設保護,`contracts/` 設成要對方 review(CODEOWNERS)
- [ ] repo 加 `.gitattributes`,寫一行 `* text=auto eol=lf`:之後在 Windows 上 clone,shell 腳本才不會變成 Windows 換行,在容器裡執行失敗
- [ ] 跟 B 開會,照 [BC決議草案](BC決議草案.md) 逐項確認
- [ ] compose 加 Kafka(KRaft 單機),先在 Mac 上跑起來
  - 三個 listener:同一台電腦上的程式連 `localhost:9092`;容器之間連 `kafka:19092`;別台電腦連 `<主機 IP>:9094`
  - 主機 IP 從 `.env` 的 `KAFKA_LAN_HOST` 讀,Mac 上填 `localhost`,實驗室那台填它的 IP;compose 檔不用因為換機器而改
  - Kafka heap 用環境變數調:Mac 上 512 MB,實驗室那台 1 GB
  - 關掉自動建 topic
- [ ] 建 topic 的腳本(compose 裡用一個只跑一次的容器執行 `kafka-topics.sh --create`):
  - `location.observations`:1 個 partition
  - `crowd.metrics`、`crowd.predictions`:3 個 partition
  - 保留 7 天
- [ ] compose 加 PostgreSQL 16,資料存在 volume
- [ ] DB 初始化腳本(放 `docker-entrypoint-initdb.d/`):
  - 建 `analytics`、`platform` 兩個 schema
  - 帳號 `b_writer`:擁有 analytics
  - 帳號 `c_app`:擁有 platform;對 analytics 只能讀 View
- [ ] 寫一頁 README:怎麼啟動、怎麼連 Kafka 和 DB,讓 B 照著做就能用

**12/14 查核**:B 在自己電腦上執行 `docker compose up`,能連上 Kafka 和 DB。

### 第 2 週(12/15–12/20):不用等 B 也能動

**實驗室那台的設定(12/16 前,12/18 整合要用)**

- [ ] 確認虛擬化有開:工作管理員 → 效能 → CPU,「虛擬化:已啟用」
- [ ] 系統管理員 PowerShell 執行 `wsl --install`,重開機後用 `wsl --status` 確認是 WSL 2
- [ ] 在 `%UserProfile%\.wslconfig` 限制 WSL 用的記憶體(16 GB 的機器留 6 GB 給 Windows):

```ini
[wsl2]
memory=10GB
swap=4GB
```

- [ ] 裝 Docker Desktop(WSL 2 後端),設成登入後自動啟動
- [ ] repo clone 到 WSL 的 Ubuntu 裡(例如 `~/crowd`),在 WSL 終端機裡跑 `docker compose`;放在 Windows 的資料夾會慢很多
- [ ] 請實驗室或學校網管給**固定 IP**,或在路由器做 DHCP 保留;IP 一變,B 就連不上 Kafka
- [ ] Windows 防火牆只對 B 的 IP(或實驗室網段)開 9094(Kafka)和 5432(PostgreSQL),系統管理員 PowerShell:

```powershell
New-NetFirewallRule -DisplayName "crowd-kafka" -Direction Inbound -Protocol TCP -LocalPort 9094 -RemoteAddress <B的IP或網段> -Action Allow
New-NetFirewallRule -DisplayName "crowd-postgres" -Direction Inbound -Protocol TCP -LocalPort 5432 -RemoteAddress <B的IP或網段> -Action Allow
```

- [ ] DB 帳號改用強密碼(DB 開放在校園網路上了),密碼放 `.env`,不要進 git
- [ ] 電源選項:睡眠設成「永不」
- [ ] 從 B 的筆電測試:Kafka `<IP>:9094` 和 PostgreSQL `<IP>:5432` 都連得上
- [ ] 問一下實驗室其他人平常怎麼用這台,壓力測試要挑沒人用的時段

備用桌機照同樣步驟裝 WSL 2 和 Docker Desktop 就好,`.wslconfig` 可以給到 16–20 GB;不用開防火牆和固定 IP。

- [ ] platform schema:
  - `zones`:從 `contracts/zones.json` 匯入
  - `alerts`:scenario_id、zone_id、規則、開始時間、結束時間、狀態(open / closed)、最大值
- [ ] **假資料 producer**(12/18):照 JSON Schema 送 `crowd.metrics`、`crowd.predictions`,`scenario_id` 用 `fake-` 開頭,至少三種情境:
  - 人數慢慢上升到超標
  - 某一區一直是 0
  - 中途停送(測資料中斷)
- [ ] **風險引擎 v0**(12/18 收得到、12/20 有規則):
  - consumer group `risk-engine`,處理完才 commit offset
  - 狀態按 `(scenario_id, zone_id)` 分開記
  - 規則先做一條:密度 ≥ 0.5 人/m²(暫定值)
  - 告警去重:同一區同一條規則,告警還沒解除就不重複產生
- [ ] API 骨架(建議 FastAPI,跟大家一樣用 Python 3.12):
  - `GET /zones`
  - `GET /history?scenario_id=…&zone_id=…&from=…&to=…`,用 B 的 `seed_test.sql` 測
  - `scenario_id` 沒帶就回錯誤
- [ ] **12/18 小型整合**(跟 B 一起,在實驗室那台):B 從自己的筆電把手寫的 `crowd.metrics` 送進來,風險引擎收得到、解析得了;同一個 `event_id` 送兩次看去重

**12/20 查核**:用假資料跑得通「假資料 → Kafka → 風險引擎 → alerts 表」,API 查得到 B 的測試資料。

### 第 3 週(12/21–12/27):畫面出來

- [ ] API 加 WebSocket:
  - 背景執行緒跑 Kafka consumer(group `api-live`),收到人數或預測就推給瀏覽器
  - 每秒查一次 `platform.alerts`,有新告警就推
  - 推出去的訊息帶 `sent_at`(量後端延遲用)
- [ ] React 儀表板 v0(建議 Vite + React):
  - 場景選單
  - 區域格子圖,用密度上色(熱力圖),格子位置照 zones.json
  - 點一區看人數曲線
- [ ] 三種狀態先做出來:尚無資料、正常、資料中斷(10 秒沒收到新資料就變灰)
- [ ] **試包自己的容器**:風險引擎、API、儀表板各一個 Dockerfile,在 compose 裡跑一次,確認容器裡連得上 `kafka:19092`

### 第 4 週(12/28–1/3):端到端接通

- [ ] compose 加入 B 的服務(重播、密度、預測、寫入;B 可能共用一個 Dockerfile)
- [ ] 每個服務加健康檢查;B、C 的服務都等 Kafka、PostgreSQL 健康了才啟動
- [ ] `.env.example`:列出所有環境變數
- [ ] **跟 B 一起接通**:WiATC 一段資料 1 倍速重播 → 儀表板每區有人數 → 超標會告警
- [ ] 同一段重播兩次,確認 analytics 沒有重複資料

**1/3 查核**:一個指令啟動,畫面上看得到即時人數和告警。

### 第 5 週(1/4–1/10):功能補齊

- [ ] 風險引擎補齊四種規則:
  - 密度超標
  - 5 分鐘內人數變成 2 倍以上
  - 預測 30 分鐘後超標(黃燈;還沒有預測資料時這條不啟用)
  - 資料中斷(電腦時間 10 秒沒收到新人數)
- [ ] 儀表板:告警列表、歷史查詢、預測線(沒有預測就顯示「尚無預測」)
- [ ] GitHub Actions:
  - 檢查 `contracts/examples/` 符合 Schema
  - 跑兩邊的單元測試
  - 建映像檔(如果 demo 機器是 x86,要建 amd64 版)
- [ ] 1/10 跟 B 定第一版告警門檻(B 在 12/27 前給人數分布)

**1/10 查核**:對照「C 要交的東西」,落後就啟用下面的降級方案。

### 第 6 週(1/11–1/17):測試

- [ ] 故障恢復,每一項都記錄「有沒有掉資料、有沒有重複」:
  - 關掉風險引擎再重開(重開時從 `alerts` 表讀回還沒解除的告警,避免重複告警)
  - 關掉 API 再重開
  - 重開 Kafka
  - 暫停 PostgreSQL 30 秒
- [ ] 重播去重測試(跟 B 一起)
- [ ] 延遲量測工具:
  - 後端延遲 = `sent_at` − `last_emitted_at`,記在 API 的 log
  - 端到端延遲 = 瀏覽器收到的時間 − `last_emitted_at`,前端記下來,測完匯出
  - 寫一支小程式算 P95

**1/17 查核**:功能凍結,之後只修 bug。

### 第 7 週(1/18–1/24):壓力測試、demo

- [ ] 1/18 前在實驗室那台**暫停 Windows Update**(設定 → Windows Update → 暫停更新),避免 demo 前自動重開機
- [ ] 壓力測試(在實驗室那台,挑沒人用的時段;同時開 `docker stats` 看記憶體):
  - WiATC 一整天,1 倍速和 10 倍速,量兩種 P95 延遲
  - 逐步調高重播倍率,看 consumer lag 會不會一直變大,找出最高可用倍率
  - WiDATC 重播,看人多時撐不撐得住
- [ ] 效能報告:延遲、最高倍率、故障恢復結果
- [ ] 1/21 彩排、**1/22 demo**

### 第 8 週(1/25–1/29):緩衝

- [ ] 修 demo 發現的問題
- [ ] README:架構、怎麼啟動、怎麼重播、怎麼看結果、怎麼跑測試

## 技術上要注意的

| 坑 | 會怎樣 | 怎麼避免 |
|---|---|---|
| Kafka listener 只設一個 | B 在電腦上連得上,容器裡連不上(或相反) | 第 1 週就設兩個 listener,兩種連線都測 |
| PostgreSQL 初始化腳本只在 volume 是空的時候跑 | 改了腳本卻沒生效 | 改完要 `docker compose down -v` 清掉 volume 再起 |
| 用事件時間判斷資料中斷 | 來源停了,事件時間也停,永遠看不出中斷 | 一律用電腦時間 |
| 沒有預測時顯示 0 | 看起來像預測沒人 | 顯示「尚無預測」 |
| 風險引擎重開後忘了原本開著的告警 | 同一個告警又跳一次 | 啟動時從 `alerts` 表讀回 open 的告警 |
| 前端直接查 DB | 權限和安全都亂掉 | 前端只跟 API 講話 |
| Windows 換行(CRLF) | shell 腳本在容器裡跑不起來 | `.gitattributes` 設 `eol=lf` |
| repo 放在 Windows 資料夾 | 建映像檔、掛載檔案很慢 | 放在 WSL 的 Ubuntu 裡 |
| 實驗室那台 IP 變了 | B 連不上 Kafka | 固定 IP 或 DHCP 保留 |
| Windows 自動更新重開機 | 測試或 demo 到一半系統停掉 | demo 週暫停更新;睡眠設「永不」 |

## 如果沒碰過這些

各花半天到一天先跑過官方入門範例,不用全學完:

- Docker Compose:多個容器、volume、健康檢查
- Kafka:topic、partition、consumer group、offset(用 `kafka-console-producer` / `kafka-console-consumer` 手動玩一次)
- FastAPI:REST 和 WebSocket 各寫一個範例
- React + Vite:做一個每秒更新的數字
- GitHub Actions:push 後自動跑 `pytest`

## 降級方案(1/10 落後時)

依序砍:

1. 歷史查詢畫面不做,只留即時畫面。
2. 映像檔只建一種晶片版本,CI 只跑測試。
3. 「上升太快」規則先不做,只留超標、預測、資料中斷。
4. 效能報告只量 1 倍速和 10 倍速,不找最高倍率。

**不能砍**:一鍵啟動、即時人數和告警畫面、資料中斷顯示、P95 延遲、至少一次故障恢復測試。
