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

```bash
git clone <repo 網址>
cd crowd-monitoring
cp .env.example .env   # 再依自己的機器修改
```

`docker compose up` 的說明等 compose 完成後補上。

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
