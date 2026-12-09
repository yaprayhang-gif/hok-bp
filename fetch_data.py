import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone, timedelta

BASE_URL = "https://pvp.mcxssg.net/api/hero/lane-matchups"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Referer": "https://pvp.mcxssg.net/battle",
    "Accept": "application/json",
}

def fetch_one(hid, pos):
    url = f"{BASE_URL}?heroId={hid}&position={pos}"
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=4) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                if data and data.get("baselineMatches", 0) >= 100:
                    return (hid, pos, data)
    except Exception:
        pass
    return None

def main():
    candidate_ids = list(range(105, 205)) + list(range(500, 620))
    tasks = [(hid, pos) for hid in candidate_ids for pos in range(5)]
    valid_hero_positions = []

    # 10 线程并发抓取，约 15 秒完成
    with ThreadPoolExecutor(max_workers=10) as pool:
        futures = [pool.submit(fetch_one, hid, pos) for hid, pos in tasks]
        for fut in as_completed(futures):
            res = fut.result()
            if res:
                valid_hero_positions.append(res)

    records = []
    for hid, pos, data in valid_hero_positions:
        vs_map, with_map = {}, {}
        for lane in data.get("lanes", []):
            l_pos = lane.get("position")
            for h in lane.get("heroes", []):
                if h.get("totalMatches", 0) >= 100:
                    vs_map[f"{h['heroName']}|{l_pos}"] = round(h["winRate"] * 10000)
        for lane in data.get("synergyLanes", []):
            l_pos = lane.get("position")
            for h in lane.get("heroes", []):
                if h.get("totalMatches", 0) >= 100:
                    with_map[f"{h['heroName']}|{l_pos}"] = round(h["winRate"] * 10000)

        records.append({
            "id": hid,
            "pos": pos,
            "base": round(data.get("baselineWinRate", 0.5) * 10000),
            "vs": vs_map,
            "with": with_map,
        })

    id_to_name = {}
    for r in records:
        pos = r["pos"]
        all_names_in_pos = set()
        for other in records:
            if other["pos"] == pos:
                for k in other["vs"]:
                    if k.endswith(f"|{pos}"):
                        all_names_in_pos.add(k.split("|")[0])
        names_in_my_vs = {k.split("|")[0] for k in r["vs"] if k.endswith(f"|{pos}")}
        diff = all_names_in_pos - names_in_my_vs
        if len(diff) == 1:
            id_to_name[r["id"]] = list(diff)[0]

    final_heroes = [{
        "name": id_to_name.get(r["id"], f"英雄_{r['id']}"),
        "pos": r["pos"],
        "base": r["base"],
        "vs": r["vs"],
        "with": r["with"],
    } for r in records]

    tz_cn = timezone(timedelta(hours=8))
    output = {
        "updatedAt": datetime.now(tz_cn).strftime("%Y-%m-%d %H:%M"),
        "heroes": final_heroes,
    }
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, separators=(",", ":"))

if __name__ == "__main__":
    main()
