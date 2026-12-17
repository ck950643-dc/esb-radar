# 台股興櫃潛力觀測站（ESB Radar）

以櫃買中心 OpenAPI 的興櫃行情、月營收、注意交易資訊與申請上櫃名單，提供篩選、評分、進度看板與自選追蹤。自選清單只儲存在目前瀏覽器。評分依頁面設定計算，僅供研究。

## GitHub Pages

1. 建立公開的 esb-radar 儲存庫，預設分支為 main。把套件內容放在儲存庫根目錄，包含隱藏的 .github/workflows/daily_update.yml。
2. 在 Settings → Pages → Build and deployment 將 Source 設為 GitHub Actions。工作流程已分別要求寫入資料及部署 Pages 所需權限。
3. 在 Actions → Daily TPEx ESB Update 按 Run workflow，選 main。確認 build 與 deploy 成功，由部署網址開啟網頁。推送網站檔案會直接發布現有資料，手動及定時執行會先抓取新資料。
4. 排程為台北時間週一至週五 16:30，實際啟動時間依 GitHub 排隊狀況而定。日期依行情資料，同日重跑覆蓋同一天。若抓取失敗，可查看 Actions 紀錄並手動重跑。

## 資料說明

- scripts/fetch_esb.py 每日更新 data/history.json（最多 65 個交易日）與 docs/data.json（最近 60 個交易日）。個股圖表顯示最近 60 個交易日內有掛牌紀錄的均價及成交量。無成交日保留零量與空白均價。
- 5、20、60 日漲跌比較當日與往前相隔指定市場交易日的日均價，未調整除權息。計算 60 日漲跌另需一個基期日。未掛牌或起訖日缺價顯示 --。DNA 價格動能仍按 1、5、20 日計算。
- 歷史回補採 [櫃買中心日行情表（電腦議價點選成交）](https://www.tpex.org.tw/zh-tw/esb/trading/info/historical/day.html)，初次涵蓋 2026/09/17 至 12/16，另含 09/16 基期。按當日掛牌名單保留歷史，首頁顯示最新名單。歷史成交額採官方數值，日常 OpenAPI 新增的成交額則以日均價乘成交股數估算。量比以過去 20 個交易日內有成交的樣本為基準，無基期時採 1 倍。行情、全市場統計與公告的資料日可能不同。
- 申請上櫃清單分列進行中與已掛牌或撤件的案件。審議日期只代表有審議紀錄，個案結果請查閱櫃買中心公告。
- 來源為 https://www.tpex.org.tw/openapi/ 。本機可用 Python 3.12 執行以下指令並開啟 http://localhost:8000/ 。

```bash
python3 scripts/fetch_esb.py
python3 -m http.server 8000 --directory docs
```
