import json
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone, timedelta

BASE_URL = "https://pvp.mcxssg.net/api/hero/lane-matchups"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Referer": "https://pvp.mcxssg.net/battle",
    "Accept": "application/json",
}

def fetch_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            if resp.status == 200:
                return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None
    return None

def main():
    # 1. 先探测所有有效的 heroId (遍历任意分路即可发现全部出现过的英雄名与ID)
    # 王者荣耀英雄 ID 分布在 105 ~ 600 之间
    candidate_ids = list(range(105, 205)) + list(range(500, 620))
    valid_hero_positions = []  # [(heroId, position), ...]
    id_to_name = {}

    print("正在探测有效英雄与分路...")
    for hid in candidate_ids:
        for pos in range(5):
            data = fetch_json(f"{BASE_URL}?heroId={hid}&position={pos}")
            if data and data.get("baselineMatches", 0) >= 100:
                valid_hero_positions.append((hid, pos, data))
            time.sleep(0.05)  # 礼貌限速，避免给对方服务器造成压力

    print(f"共抓取到 {len(valid_hero_positions)} 条有效（英雄+分路）数据")

    # 通过交叉比对反推出每个 heroId 对应的准确中文名
    # 原理：某 heroId 在 position P 下出现时，其他英雄的 lanes[P] 里必然包含该英雄名，且胜率互补
    records = []
    for hid, pos, data in valid_hero_positions:
        vs_map = {}
        with_map = {}

        for lane in data.get("lanes", []):
            l_pos = lane.get("position")
            for h in lane.get("heroes", []):
                if h.get("totalMatches", 0) >= 100:
                    # 存整数万分比节省体积，例如 0.6083 -> 6083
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
            "matches": data.get("baselineMatches", 0),
            "vs": vs_map,
            "with": with_map,
        })

    # 自动识别 heroId -> 中文名
    for r in records:
        hid, pos, base = r["id"], r["pos"], r["base"]
        # 寻找在所有其他记录中，出现在 pos 分路且与 r 胜率之和最接近 10000 的英雄名
        candidate_scores = {}
        for other in records:
            if other["id"] == hid:
                continue
            target_key_prefix = f"|{pos}"
            for k, opp_wr in other["vs"].items():
                if k.endswith(target_key_prefix):
                    hname = k.split("|")[0]
                    # 查 r 打 other 的胜率
                    # 只有当能双向核对时计分
                    candidate_scores[hname] = candidate_scores.get(hname, 0) + 1

        # 更直接精确的识别：利用对方记录中唯一的自身缺失项（synergyLanes同分路为空，且lanes同分路不包含自己）
        # 每个英雄在自己的 pos 分路里，lanes[pos] 不会出现自己！
        all_names_in_pos = set()
        for other in records:
            if other["pos"] == pos:
                for k in other["vs"]:
                    if k.endswith(f"|{pos}"):
                        all_names_in_pos.add(k.split("|")[0])
        names_in_my_vs = {k.split("|")[0] for k in r["vs"] if k.endswith(f"|{pos}")}
        diff = all_names_in_pos - names_in_my_vs
        if len(diff) == 1:
            id_to_name[hid] = list(diff)[0]

    # 补充输出格式
    final_heroes = []
    for r in records:
        name = id_to_name.get(r["id"], f"英雄_{r['id']}")
        final_heroes.append({
            "name": name,
            "pos": r["pos"],
            "base": r["base"],
            "vs": r["vs"],
            "with": r["with"],
        })

    tz_cn = timezone(timedelta(hours=8))
    output = {
        "updatedAt": datetime.now(tz_cn).strftime("%Y-%m-%d %H:%M"),
        "heroes": final_heroes,
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, separators=(",", ":"))

    print(f"生成完毕！共 {len(final_heroes)} 个分路英雄模型，更新时间：{output['updatedAt']}")

if __name__ == "__main__":
    main()
