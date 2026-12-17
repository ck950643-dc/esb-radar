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

## 掛牌、研究與重大訊息更新

原有的 weekday GitHub Actions 執行 scripts/fetch_esb.py，接續呼叫 scripts/research.py。發布檔 docs/data.json 的 research 欄位與行情一起保存。docs/research-v5.json 是歷史底稿，前端依公司、財報期與月份合併歷次資料。第一次讀取及手動更新均比較發布時間，即使行情交易日相同也可載入新公告。

- TPEx OpenAPI 的 mopsfin_t187ap03_R 更新公司基本資料，t187ap05_R 更新月營收，mopsfin_t187ap06_U_* 更新六類損益。毛利率及營益率依累計損益計算，未披露不補零。另分批查核 company/emergingDetail 的主要業務和最近一期報表，每次最多 26 家，優先新股及最久未查者。
- 證交所 applylisting 提供上市申請，publicForm 提供初次發行申購、抽籤與撥券。剔除取消申購並按市場比對。競拍資料改取證交所投標日程表。櫃買中心 ib150news 的開始交易公告用於準興櫃。媒體規劃維持人工觀察。
- 公開資訊觀測站 t05st02 依台灣日期重查近期公告，重疊回查以涵蓋晚間公告，依公司、公告日期及序號去重。對部分董事會概括決議查詢 t05st02_detail，分批續查未完成者。只列出符合文字條件的申請決議，非對所有董事會議事錄的全面查核。追蹤保留一年，後續送件依公司、目標市場及日期比對。重大訊息不加入正式申請數。
- 各來源分別記錄最近成功查核日。異常保留最近成功資料並標示，檢視 Actions 的 warning 與頁尾更新說明。測試可執行 python3 scripts/test_research.py。

## 掛牌日期與異動

scripts/listing_dates.py 合併交易所買賣日期、櫃買市場轉板公告、證交所初次上市櫃競價拍賣和公開申購日程。排除取消場次及非初次發行。上市櫃買賣日與正式轉板公告列 A，撥券日列 B。來源不一致會在詳情提示。B 級即使日期已過，仍須等待正式資料。

未公告的案件按近兩年同市場已掛牌案例的相同階段至掛牌日的日曆天數中位數推估，上市再區分一般板、創新板和上櫃轉上市。最新階段不足五筆時改用前一階段。C 級為研究參考，未列入行事曆或 iCalendar。未來區間按日曆天篩選，剩餘交易日以台灣日期計，從明天起算至掛牌日，排除週末與證交所開休市表所列休市日，不含臨時停市。未取得年度行事曆時不顯示確切倒數。

首頁與掛牌追蹤保留近 30 天正式或承銷預定日的異動。新收錄、同日由 B 升 A、模型變動及抓取失敗不視為日期異動。提醒在網站內顯示。測試執行 python scripts/test_listing_dates.py。
