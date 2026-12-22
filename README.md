# crowd-monitoring

被動 Wi-Fi 群眾密度監控平台(第一階段:Hao 2024 資料集重播 → 即時監控)。

## 資料夾

| 路徑 | 內容 | 負責 |
|---|---|---|
| `docs/` | 架構圖、決議、會議文件、時程表 | 共同 |
| `contracts/` | 訊息格式(JSON Schema)、範例訊息、`zones.json` | 共同,改動要雙方同意 |
| `b-data/` | 重播、密度服務、預測、寫入程式、離線分析 | B |
| `c-platform/` | 風險引擎、API + WebSocket、儀表板 | C |
| `docker-compose.yml` | 整合所有服務 | C |

介面約定以 [docs/BC決議草案.md](docs/BC決議草案.md) 為準。開發規則見 [AGENTS.md](AGENTS.md)。

## 開始

需要 Docker 和 Docker Compose:

- Mac:[Colima](https://github.com/abiosoft/colima)(`brew install colima docker docker-compose`,再 `colima start`)或 Docker Desktop
- Windows:WSL 2 + Docker Desktop,repo clone 到 WSL 的 Ubuntu 裡(放 Windows 資料夾會很慢)

```bash
git clone https://github.com/Sam7202/crowd-monitoring.git
cd crowd-monitoring
cp .env.example .env               # 自己的電腦用預設值就能跑;實驗室那台要改 IP 和密碼
docker compose up -d               # 啟動 Kafka、PostgreSQL,並建好 topic、DB 帳號
sh c-platform/infra/check.sh       # 檢查 topic、DB 權限,全部 ok 才算起來了
```

目前 compose 裡只有 Kafka 和 PostgreSQL,B、C 的服務之後會陸續加進來。

### 連線位址

| 連什麼 | 程式跑在同一台電腦 | 程式跑在 compose 的容器裡 | 從別台電腦連實驗室那台 |
|---|---|---|---|
| Kafka | `127.0.0.1:9092` | `kafka:19092` | `<實驗室 IP>:9094` |
| PostgreSQL | `127.0.0.1:5432` | `postgres:5432` | `<實驗室 IP>:5432` |

- 用 `127.0.0.1`,不要用 `localhost`:Mac 的 `localhost` 會先試 IPv6,Kafka client 的 log 會一直出現 Connection refused。
- DB 名稱 `crowd`。B 用 `b_writer`,C 用 `c_app`,密碼在 `.env`。
- 程式裡的位址一律從環境變數讀(見 [AGENTS.md](AGENTS.md)),不要寫死。
- 從自己電腦連 Kafka 的檢查(送一筆、收一筆):

  ```bash
  pip install -r c-platform/infra/requirements.txt
  python c-platform/infra/check_kafka.py                    # 同一台電腦
  python c-platform/infra/check_kafka.py <實驗室 IP>:9094   # 從別台電腦
  ```

### Topic 與 DB 帳號

| topic | partition | 保留 |
|---|---|---|
| `location.observations` | 1 | 7 天 |
| `crowd.metrics` | 3 | 7 天 |
| `crowd.predictions` | 3 | 7 天 |

Kafka 關掉了自動建 topic:topic 名稱打錯會直接報錯。

| 帳號 | 擁有 | 其他權限 |
|---|---|---|
| `b_writer` | `analytics`(B 自己建表、View、索引) | 不能碰 `platform` |
| `c_app` | `platform` | `analytics` 只能讀 B 開放的 View |

**B 建好 View 後要開放給 C**,不然 C 讀不到:

```sql
GRANT SELECT ON analytics.v_crowd_history, analytics.v_predictions TO c_app;
```

### 常用指令

```bash
docker compose ps                  # 看各服務狀態
docker compose logs -f kafka       # 看某個服務的 log
docker compose down                # 停掉(資料保留)
docker compose down -v             # 停掉並清空 Kafka 和 DB 的資料
```

DB 帳號和 schema 只在第一次啟動(資料是空的)時建立。改了 `c-platform/infra/postgres/init/` 裡的腳本,要 `docker compose down -v` 再啟動才會生效。

## 資料集

第一階段使用 Hao 等人公開的被動 Wi-Fi 群眾分析資料集(WiDIA、WiATC、WiDATC):

- 資料集:<https://github.com/vtcm800/Passive-WiFi-Sensing-Based-Fine-Grained-Crowd-Analysis-Dataset>(下載連結在該 repo 的 README)
- 論文:L. Hao, B. Huang, B. Jia and G. Mao, "On the Fine-Grained Crowd Analysis Via Passive WiFi Sensing," *IEEE Transactions on Mobile Computing*, doi: 10.1109/TMC.2023.3324334.

**本 repo 不包含資料本身。** 原作者沒有標示授權,請自行從上面的連結下載,放在 `data/`(已列入 `.gitignore`)。

## 安全

這是公開 repo,推上去的東西所有人都看得到,而且刪掉後 commit 紀錄裡還在。

- 密碼、IP、token 只寫在 `.env`(不會進 git);`.env.example` 只放假值。
- 不要 commit 資料檔、log、截圖裡有個人資訊的檔案。
- 已開啟 secret scanning 和 push protection:推送的內容像密碼時會被擋下來。被擋時**不要**選擇略過,先把密碼從 commit 移掉。
- 如果不小心推了真的密碼:馬上到對應服務換掉密碼,再處理 commit 紀錄。換密碼比刪紀錄重要。

## 授權

程式碼以 MIT 授權釋出(見 [LICENSE](LICENSE))。資料集不在此授權範圍內。

## 協作規則

- 不直接 push 到 `main`,開分支(`b/…`、`c/…`)再開 PR。
- 改 `contracts/` 要對方 review。
- 資料檔和 `.env` 不進 git。
