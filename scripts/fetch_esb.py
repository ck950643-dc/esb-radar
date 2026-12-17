#!/usr/bin/env python3
"""
台股興櫃潛力觀測站 (ESB Radar) — 每日自動資料抓取與指標計算腳本
資料來源：證券櫃檯買賣中心 (TPEx) OpenAPI v1（免金鑰、純標準函式庫）
"""

import json
import time
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DOCS_DIR = BASE_DIR / "docs"
HISTORY_FILE = DATA_DIR / "history.json"
OUTPUT_FILE = DOCS_DIR / "data.json"

TPEX_BASE = "https://www.tpex.org.tw/openapi/v1"
USER_AGENT = "ESB-Radar/1.0 (TPEx public market dashboard)"
MAX_HISTORY_DAYS = 65


def fetch_json(endpoint: str, timeout: int = 25):
    url = f"{TPEX_BASE}/{endpoint}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                rows = json.loads(resp.read().decode("utf-8-sig"))
                if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
                    raise ValueError(f"Invalid data from {endpoint}")
                return rows
        except (OSError, ValueError):
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))


def to_float(val, default=0.0):
    if val is None:
        return default
    s = str(val).strip().replace(",", "").replace("%", "")
    if not s or s in ("-", "--", "N/A", "NaN"):
        return default
    try:
        return float(s)
    except ValueError:
        return default


def roc_to_iso(roc_str: str) -> str:
    s = str(roc_str or "").strip()
    if len(s) == 7 and s.isdigit():
        y = int(s[:3]) + 1911
        return f"{y}-{s[3:5]}-{s[5:7]}"
    if len(s) == 8 and s.isdigit():
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    return s


def classify_ipo_stage(app_row: dict, quote_row: dict) -> tuple[str, int]:
    """回傳 (IPO階段文字, IPO催化分數 0-100)"""
    if app_row:
        if app_row.get("closed"):
            return "申請上櫃已結案", 45
        listing = str(app_row.get("ListingDate", "")).strip()
        approved = str(app_row.get("TPExApprovedTradingDate", "")).strip()
        sanctioned = str(app_row.get("TPExSanctionedDate", "")).strip()
        committee = str(app_row.get("TPExListingScreeningCommitteeDate", "")).strip()
        if listing:
            return f"即將上櫃 ({listing})", 98
        if approved or sanctioned:
            return "已同意契約待上櫃", 95
        if committee:
            return "已有審議紀錄", 85
        return "已送件申請上櫃", 75

    applying_status = str(quote_row.get("ApplyingStatus", "")).strip()
    if applying_status:
        return f"申請中 ({applying_status})", 75
    return "興櫃一般追蹤", 45


def load_history() -> dict:
    if HISTORY_FILE.exists():
        return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    return {"dates": [], "by_code": {}}


def apply_history(payload, history):
    """Use the same exchange dates for every ticker. No synthetic prices."""
    dates = history["dates"]
    assert dates[-1] == payload["meta"]["tradeDate"]
    visible = dates[-60:]
    payload["meta"].update(historyDays=len(visible), historyStart=visible[0],
                           baseDates={str(n): dates[-n-1] if len(dates)>n else None
                                      for n in (5, 20, 60)})
    for s in payload["stocks"]:
        lookup = {pt["d"]: pt for pt in history["by_code"].get(s["code"], [])}
        last = lookup[dates[-1]]
        if not last["p"]:
            s["chg1d"] = None
        for n in (5, 20, 60):
            base = lookup.get(dates[-n-1], {}).get("p") if len(dates)>n else None
            s[f"chg{n}d"] = (round((last["p"]/base-1)*100, 2)
                             if last["p"] and base else None)
        past = [lookup[d]["v"] for d in dates[-21:-1] if d in lookup and lookup[d]["v"] > 0]
        s["volRatio"] = round(last["v"] * len(past) / sum(past), 2) if past else 1.0
        s["volLots"] = last["v"]
        s["turnoverWan"] = last["t"]
        s["dnaTags"] = [tag for tag in s["dnaTags"] if tag == "lingjia"]
        if s["ipoScore"] >= 75 or last["t"] >= 5000:
            s["dnaTags"].append("shantaishi")
        if s["volRatio"] >= 2 or last["t"] >= 3000:
            s["dnaTags"].append("volume_surge")
        s["history"] = [lookup[d] for d in visible if d in lookup]
    return payload


def fetch_market():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)

    print("Fetching TPEx OpenAPI endpoints...")
    quotes = fetch_json("tpex_esb_latest_statistics")
    highlight_arr = fetch_json("tpex_esb_highlight")
    applicants = fetch_json("tpex_esb_applicant_companies")
    revenues = fetch_json("t187ap05_R")
    warnings = fetch_json("tpex_esb_warning_information")

    highlight = highlight_arr[0] if highlight_arr else {}
    if not quotes or not revenues or not highlight or not applicants:
        raise ValueError("Missing TPEx data. Previous version preserved.")
    trade_date = roc_to_iso(quotes[0]["Date"])
    datetime.strptime(trade_date, "%Y-%m-%d")
    if any(roc_to_iso(q["Date"]) != trade_date or not q.get("SecuritiesCompanyCode") for q in quotes):
        raise ValueError("Inconsistent quote dates or missing codes")
    for row in applicants:
        listing_date = roc_to_iso(row.get("ListingDate"))
        row["closed"] = bool((listing_date and listing_date <= trade_date)
                             or any(word in (row.get("Note") or "") for word in ("自撤", "撤回", "退件", "撤件", "終止審查")))

    # Build lookup maps
    app_map = {}
    for row in applicants:
        code = str(row.get("SecuritiesCompanyCode", "")).strip()
        if code and code not in app_map:
            app_map[code] = row

    rev_map = {}
    for row in revenues:
        code = str(row.get("公司代號", "")).strip()
        if code:
            rev_map[code] = row

    warn_map = {}
    for row in warnings:
        code = str(row.get("證券代號", "")).strip()
        if code:
            warn_map.setdefault(code, []).append(roc_to_iso(row.get("公告日期")) + " " + str(row.get("注意交易資訊", "")).strip())

    # Update rolling daily history
    history = load_history()
    dates = history.get("dates", [])
    by_code = history.get("by_code", {})

    if dates and trade_date < dates[-1]:
        raise ValueError("Older TPEx snapshot. Previous version preserved.")
    if trade_date not in dates:
        dates.append(trade_date)
        dates = sorted(set(dates))[-MAX_HISTORY_DAYS:]

    for q in quotes:
        code = str(q.get("SecuritiesCompanyCode", "")).strip()
        if not code:
            continue
        avg_price = to_float(q.get("Average"))
        latest_price = to_float(q.get("LatestPrice"))
        prev_avg = to_float(q.get("PreviousAveragePrice"))
        price = avg_price if avg_price > 0 else (latest_price if latest_price > 0 else prev_avg)
        vol_shares = to_float(q.get("TransactionVolume"))
        turnover_wan = round((vol_shares * price) / 10000.0, 1)

        series = by_code.get(code, [])
        series = [pt for pt in series if pt.get("d") != trade_date]
        series.append({"d": trade_date, "p": round(avg_price, 2) if vol_shares > 0 and avg_price > 0 else None,
                       "v": round(vol_shares / 1000.0, 3), "t": turnover_wan})
        series = sorted(series, key=lambda x: x["d"])[-MAX_HISTORY_DAYS:]
        by_code[code] = series

    by_code = {k: [pt for pt in v if pt["d"] >= dates[0]]
               for k, v in by_code.items() if v and v[-1]["d"] >= dates[0]}
    history = {"dates": dates, "by_code": by_code}
    HISTORY_FILE.write_text(json.dumps(history, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")

    # Build enriched stock records
    stocks = []
    for q in quotes:
        code = str(q.get("SecuritiesCompanyCode", "")).strip()
        name = str(q.get("CompanyName", "")).strip()
        if not code:
            continue

        prev_avg = to_float(q.get("PreviousAveragePrice"))
        avg_price = to_float(q.get("Average"))
        latest_price = to_float(q.get("LatestPrice"))
        price = avg_price if avg_price > 0 else (latest_price if latest_price > 0 else prev_avg)
        vol_shares = to_float(q.get("TransactionVolume"))
        vol_lots = round(vol_shares / 1000.0, 1)
        turnover_wan = round((vol_shares * price) / 10000.0, 1)

        chg1d = round(((price - prev_avg) / prev_avg) * 100.0, 2) if (prev_avg > 0 and price > 0) else 0.0

        # Revenue & sector info
        rev = rev_map.get(code, {})
        sector = str(rev.get("產業別", "")).strip() or "興櫃企業"
        rev_ym = str(rev.get("資料年月", "")).strip()
        rev_yoy = to_float(rev.get("營業收入-去年同月增減(%)"), default=None)
        rev_cum_yoy = to_float(rev.get("累計營業收入-前期比較增減(%)"), default=None)
        rev_cur_k = to_float(rev.get("營業收入-當月營收"), default=0.0)
        rev_note = str(rev.get("備註", "")).strip()

        # IPO status
        app_row = app_map.get(code)
        ipo_stage, ipo_score = classify_ipo_stage(app_row, q)

        # Growth score based on revenue YoY
        if rev_yoy is not None:
            growth_score = max(15, min(100, int(50 + rev_yoy * 0.45)))
        else:
            growth_score = 50

        # DNA tags
        dna_tags = []
        if (rev_yoy is not None and rev_yoy >= 30) or (rev_cum_yoy is not None and rev_cum_yoy >= 25):
            dna_tags.append("lingjia")
        # Catalysts list
        catalysts = []
        if app_row:
            underwriter = str(app_row.get("LeadUnderwriter", "")).strip()
            offer_price = str(app_row.get("OfferingPrice", "")).strip()
            detail = f"申請上櫃進度：{ipo_stage}"
            if underwriter:
                detail += f"（主辦券商：{underwriter}）"
            if offer_price:
                detail += f"，承銷價 {offer_price} 元"
            catalysts.append(detail)
        if rev_yoy is not None:
            rev_yi = rev_cur_k / 100000.0
            sign = "+" if rev_yoy > 0 else ""
            c_sign = "+" if (rev_cum_yoy or 0) > 0 else ""
            msg = f"{rev_ym} 月營收 {rev_yi:.2f} 億元（YoY {sign}{rev_yoy:.1f}%，累計 YoY {c_sign}{(rev_cum_yoy or 0):.1f}%）"
            if rev_note and rev_note != "-":
                msg += f" — {rev_note}"
            catalysts.append(msg)
        if code in warn_map:
            for w_txt in warn_map[code]:
                catalysts.append(f"⚠️ 公布注意交易資訊：{w_txt}")
        if not catalysts:
            catalysts.append(f"當日成交均價 {price:.2f} 元，成交量 {vol_lots:,.1f} 張（成交額 {turnover_wan:,.1f} 萬元）")

        stocks.append({
            "code": code,
            "name": name,
            "sector": sector,
            "price": round(price, 2),
            "prevAvg": round(prev_avg, 2),
            "chg1d": chg1d,
            "volLots": vol_lots,
            "turnoverWan": turnover_wan,
            "revYoy": round(rev_yoy, 2) if rev_yoy is not None else None,
            "revCumYoy": round(rev_cum_yoy, 2) if rev_cum_yoy is not None else None,
            "ipoStage": ipo_stage,
            "ipoScore": ipo_score,
            "growthScore": growth_score,
            "dnaTags": dna_tags,
            "isWarning": code in warn_map,
            "catalysts": catalysts,
        })

    # IPO pipeline grouped stages
    ipo_pipeline = {
        "approved": [],
        "reviewing": [],
        "applying": [],
        "closed": []
    }
    for row in applicants:
        code = str(row.get("SecuritiesCompanyCode", "")).strip()
        name = str(row.get("CompanyName", "")).strip()
        underwriter = str(row.get("LeadUnderwriter", "")).strip()
        listing = str(row.get("ListingDate", "")).strip()
        approved = str(row.get("TPExApprovedTradingDate", "")).strip()
        sanctioned = str(row.get("TPExSanctionedDate", "")).strip()
        committee = str(row.get("TPExListingScreeningCommitteeDate", "")).strip()
        offer = str(row.get("OfferingPrice", "")).strip()
        note = str(row.get("Note", "")).strip()

        item = {
            "code": code,
            "name": f"{name} ({code})" if code else name,
            "note": " · ".join([x for x in [
                f"主辦：{underwriter}" if underwriter else "",
                f"掛牌日：{listing}" if listing else "",
                f"承銷價：{offer} 元" if offer else "",
                note
            ] if x]) or "櫃買中心審核進度追蹤中",
            "dates": [roc_to_iso(row.get("Date")),roc_to_iso(committee),roc_to_iso(sanctioned),roc_to_iso(approved)],
            "highlight": bool(listing or approved or sanctioned)
        }
        if row["closed"]:
            ipo_pipeline["closed"].append(item)
        elif listing or approved or sanctioned:
            ipo_pipeline["approved"].append(item)
        elif committee:
            ipo_pipeline["reviewing"].append(item)
        else:
            ipo_pipeline["applying"].append(item)

    now_tpe = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M TST")
    payload = {
        "meta": {
            "tradeDate": trade_date,
            "updatedAt": now_tpe,
            "historyDays": len(dates),
            "totalRegistered": int(to_float(highlight.get("RegisteredStocksNumber"), len(stocks))),
            "increaseCount": int(to_float(highlight.get("IncreaseNumber"), 0)),
            "decreaseCount": int(to_float(highlight.get("DecreaseNumber"), 0)),
            "totalAmountMil": to_float(highlight.get("TransactionAmount"), 0),
            "summaryDate": roc_to_iso(highlight.get("Date")),
            "applicantCount": len(applicants) - len(ipo_pipeline["closed"])
        },
        "stocks": stocks,
        "ipoPipeline": ipo_pipeline
    }

    apply_history(payload, history)
    return payload, revenues


def main():
    import research
    previous = json.loads(OUTPUT_FILE.read_text(encoding="utf-8")) if OUTPUT_FILE.exists() else {}
    try:
        payload, revenues = fetch_market()
    except Exception as exc:
        if not previous.get("stocks"):
            raise
        print("::warning::Market fetch failed. Preserving quotes:", type(exc).__name__)
        payload, revenues = previous, None
        payload["meta"]["stale"] = True

    old = previous.get("research", {})
    try:
        payload["research"] = research.refresh(old, payload["stocks"], revenues, pipeline=payload["ipoPipeline"])
    except Exception as exc:
        print("::warning::Research update failed:", type(exc).__name__)
        payload["research"] = old
        payload["meta"]["researchStale"] = True
    else:
        payload["meta"].pop("researchStale", None)
    if not payload["meta"].get("stale"):
        from price_history import update
        update(DOCS_DIR / "series", payload)
    payload["meta"]["publishedAt"] = datetime.now(research.TZ).isoformat(timespec="seconds")
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    if len(payload["stocks"]) < 300 or any(ch in data for ch in "<>"):
        raise ValueError("Invalid publication. Previous data preserved.")
    tmp = OUTPUT_FILE.with_suffix(".tmp")
    tmp.write_text(data, encoding="utf-8")
    tmp.replace(OUTPUT_FILE)
    print("Published",payload["meta"]["publishedAt"],"quotes",payload["meta"]["tradeDate"])


if __name__ == "__main__":
    main()
