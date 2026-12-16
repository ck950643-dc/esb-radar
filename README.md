# 台股興櫃潛力觀測站（ESB Radar）

以櫃買中心 OpenAPI 的興櫃行情、月營收、注意交易資訊與申請上櫃名單，提供篩選、評分、進度看板與自選追蹤。自選清單只儲存在目前瀏覽器。評分依頁面設定計算，僅供研究。

## GitHub Pages

1. 建立公開的 esb-radar 儲存庫，預設分支為 main。把套件內容放在儲存庫根目錄，包含隱藏的 .github/workflows/daily_update.yml。
2. 在 Settings → Pages → Build and deployment 將 Source 設為 GitHub Actions。工作流程已分別要求寫入資料及部署 Pages 所需權限。
3. 在 Actions → Daily TPEx ESB Update 按 Run workflow，選 main。確認 build 與 deploy 成功，由部署網址開啟網頁。推送網站檔案會直接發布現有資料，手動及定時執行會先抓取新資料。
4. 排程為台北時間週一至週五 16:30，實際啟動時間依 GitHub 排隊狀況而定。日期依行情資料，同日重跑覆蓋同一天。若抓取失敗，可查看 Actions 紀錄並手動重跑。

## 資料說明

- scripts/fetch_esb.py 以 Python 標準函式庫更新 data/history.json 和 docs/data.json。行情樣本最多保留 65 日。5 日及 20 日漲跌以當日均價與前 5 或 20 個觀測日均價比較，缺少基期時顯示 --。動能分數依可用期間重新分配權重。
- 成交額以均價乘成交股數估算。量比以過去至多 20 個有成交的樣本計算，沒有基期時以 1 倍作為圖表及評分的中性值。行情、全市場統計與公告的資料日可能不同。
- 申請上櫃清單分列進行中與已掛牌或撤件的案件。審議日期只代表有審議紀錄，個案結果請查閱櫃買中心公告。
- 來源為 https://www.tpex.org.tw/openapi/ 。本機可用 Python 3.12 執行以下指令並開啟 http://localhost:8000/ 。

```bash
python3 scripts/fetch_esb.py
python3 -m http.server 8000 --directory docs
```
