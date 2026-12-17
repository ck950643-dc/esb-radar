from pathlib import Path
from tempfile import TemporaryDirectory
from price_history import load, partition, update, cutoff
import json

def test_roll():
    docs = Path(__file__).resolve().parent.parent / "docs"
    if not docs.exists():
        docs = Path(".")
    market = json.loads((docs / "data.json").read_text(encoding="utf8"))
    with TemporaryDirectory() as temp:
        folder = Path(temp)
        source = load(docs / "series")
        partition(source, folder, max(source))
        update(folder, market)
        assert load(folder) == source
        data = {"2024-12-16":{"1234":[2345,1200,28140]}, "2024-12-17":{"1234":[None,0,0]}}
        partition(data, folder, "2024-12-17")
        payload = {"meta":{"tradeDate":"2026-12-17"}, "stocks":[{"code":"1234","history":[{"d":"2026-12-17","p":13.11,"v":0.015,"t":0.0197}]}]}
        for _ in range(2):
            update(folder, payload)
        assert load(folder) == {"2024-12-17":{"1234":[None,0,0]}, "2026-12-17":{"1234":[1311,15,197]}}
        assert cutoff("2028-02-29") == "2026-02-28"

if __name__ == "__main__":
    test_roll()
