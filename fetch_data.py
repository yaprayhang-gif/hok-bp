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
    # 覆盖全部经典 ID (105~210) 与新英雄 ID (500~650)
    candidate_ids = list(range(105, 210)) + list(range(500, 650))
    tasks = [(hid, pos) for hid in candidate_ids for pos in range(5)]
    valid_hero_positions = []

    with ThreadPoolExecutor(max_workers=10) as pool:
        futures = [pool.submit(fetch_one, hid, pos) for hid, pos in tasks]
        for fut in as_completed(futures):
            res = fut.result()
            if res:
                valid_hero_positions.append(res)

    records = []
    for hid, pos, data in valid_hero_positions:
        vs_map, with_map, vs_raw = {}, {}, {}
        for lane in data.get("lanes", []):
            l_pos = lane.get("position")
            for h in lane.get("heroes", []):
                m = h.get("totalMatches", 0)
                if m >= 100:
                    key = f"{h['heroName']}|{l_pos}"
                    vs_map[key] = round(h["winRate"] * 10000)
                    vs_raw[key] = (h["winRate"], m)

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
            "vs_raw": vs_raw,
        })

    # 核心校验：利用双向对局“场次相等 + 胜率互补(之和≈1.0)”精确锁定每个 heroId 的真实中文名
    votes = {}  # {hid: {heroName: count}}
    for r in records:
        hid_a, pos_a = r["id"], r["pos"]
        votes.setdefault(hid_a, {})
        for other in records:
            hid_b, pos_b = other["id"], other["pos"]
            if hid_a == hid_b and pos_a == pos_b:
                continue
            # 遍历 A 对位 B 分路下的所有英雄名 name_b
            for k_b, (wr_a, m_a) in r["vs_raw"].items():
                name_b, lp_b = k_b.split("|")
                if int(lp_b) != pos_b:
                    continue
                # 检查 B 对位 A 分路下，是否存在场次相同且胜率互补的 name_a
                for k_a, (wr_b, m_b) in other["vs_raw"].items():
                    name_a, lp_a = k_a.split("|")
                    if int(lp_a) == pos_a and m_a == m_b and abs((wr_a + wr_b) - 1.0) <= 0.002:
                        votes[hid_a][name_a] = votes[hid_a].get(name_a, 0) + 1

    id_to_name = {}
    for hid, name_counts in votes.items():
        if name_counts:
            id_to_name[hid] = max(name_counts.items(), key=lambda x: x[1])[0]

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
