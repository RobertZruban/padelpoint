import requests
from bs4 import BeautifulSoup
import json
import pandas as pd
from datetime import datetime, timedelta, time
import time as t


def get_blocks_for_date(dt_str):
    url = f"https://rezervacie.padelpoint.sk/?service=1&date={dt_str}"
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        response = requests.get(url, headers=headers, timeout=15)
        soup = BeautifulSoup(response.text, "html.parser")
    except Exception as e:
        print(f"Error requesting {url}: {e}")
        return []

    wire_div = None
    for div in soup.find_all("div", attrs={"wire:initial-data": True}):
        raw_json = div["wire:initial-data"]
        if "membership.reservations" in raw_json:
            wire_div = div
            break
    if not wire_div:
        print(f"No membership.reservations data found for {dt_str}")
        return []

    wire_initial_data = wire_div["wire:initial-data"]
    try:
        data = json.loads(wire_initial_data)
    except Exception as e:
        print(f"Error parsing JSON for {dt_str}: {e}")
        return []

    objects = data["serverMemo"]["data"]["objects"]

    records = []
    for obj in objects:
        court_name = obj.get("name", f"Court {obj.get('id')}")
        for block in obj.get("blocks", []):
            records.append(
                {
                    "court": court_name,
                    "from": block["from"],
                    "to": block["to"],
                    "status": "free" if block["is_available"] else "booked",
                    "price": block.get("price", None),
                }
            )
    return records


def get_free_hour_results(start_date, end_date):
    run_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    free_results = []
    for delta in range((end_date - start_date).days + 1):
        dt = start_date + timedelta(days=delta)
        dt_str = dt.strftime("%d.%m.%Y")
        blocks = get_blocks_for_date(dt_str)
        if not blocks:
            continue
        df = pd.DataFrame(blocks)
        for court in df["court"].unique():
            blocks_court = df[df["court"] == court].to_dict("records")
            weekday = dt.weekday()
            if weekday == 0:
                window_start, window_end = time(17, 0), time(20, 0)
            else:
                window_start, window_end = time(12, 0), time(20, 0)
            free_blocks = [
                b
                for b in blocks_court
                if b["status"] == "free"
                and window_start
                <= datetime.strptime(b["from"], "%Y-%m-%d %H:%M:%S").time()
                < window_end
            ]
            free_blocks.sort(key=lambda b: b["from"])
            for i in range(len(free_blocks) - 1):
                t1 = datetime.strptime(free_blocks[i]["from"], "%Y-%m-%d %H:%M:%S")
                t2 = datetime.strptime(free_blocks[i]["to"], "%Y-%m-%d %H:%M:%S")
                t3 = datetime.strptime(free_blocks[i + 1]["from"], "%Y-%m-%d %H:%M:%S")
                t4 = datetime.strptime(free_blocks[i + 1]["to"], "%Y-%m-%d %H:%M:%S")
                if t2 == t3 and (t4 - t1) == timedelta(hours=1):
                    free_results.append(
                        {
                            "checked_at": run_time,
                            "date": dt_str,
                            "court": court,
                            "from": free_blocks[i]["from"],
                            "to": free_blocks[i + 1]["to"],
                        }
                    )
    return free_results


start_date = datetime(2026, 3, 7)
end_date = datetime(2026, 3, 9)

while True:
    free_results = get_free_hour_results(start_date, end_date)

    if free_results:
        print("\nFree one-hour slots found:")
        print(pd.DataFrame(free_results))
        with open("free_results.json", "a", encoding="utf-8") as f:
            for entry in free_results:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    else:
        print("\nNo free one-hour slots found.")

    print("\nWaiting 5 minutes for the next check...")
    t.sleep(300)
