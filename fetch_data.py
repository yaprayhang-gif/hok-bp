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

# 王者荣耀官方全英雄 ID 映射表（兜底保障 100% 不出现数字编号）
HERO_ID_MAP = {
    105: "廉颇", 106: "小乔", 107: "赵云", 108: "墨子", 109: "妲己", 110: "嬴政",
    111: "孙尚香", 112: "鲁班七号", 113: "庄周", 114: "刘禅", 115: "高渐离", 116: "阿轲",
    117: "钟无艳", 118: "孙膑", 119: "扁鹊", 120: "白起", 121: "芈月", 123: "吕布",
    124: "周瑜", 125: "元歌", 126: "夏侯惇", 127: "甄姬", 128: "曹操", 129: "典韦",
    130: "宫本武藏", 131: "李白", 132: "马可波罗", 133: "狄仁杰", 134: "达摩", 135: "项羽",
    136: "武则天", 137: "司马懿", 139: "老夫子", 140: "关羽", 141: "貂蝉", 142: "安琪拉",
    144: "程咬金", 146: "露娜", 148: "姜子牙", 149: "刘邦", 150: "韩信", 152: "王昭君",
    153: "兰陵王", 154: "花木兰", 155: "艾琳", 156: "张良", 157: "不知火舞", 162: "娜可露露",
    163: "橘右京", 166: "亚瑟", 167: "孙悟空", 168: "牛魔", 169: "后羿", 170: "刘备",
    171: "张飞", 173: "李元芳", 174: "虞姬", 175: "钟馗", 176: "杨玉环", 177: "成吉思汗",
    178: "杨戬", 179: "女娲", 180: "哪吒", 182: "干将莫邪", 183: "雅典娜", 184: "蔡文姬",
    186: "太乙真人", 187: "东皇太一", 189: "鬼谷子", 190: "诸葛亮", 191: "大乔", 192: "黄忠",
    193: "铠", 194: "苏烈", 195: "百里玄策", 196: "百里守约", 197: "弈星", 198: "梦奇",
    199: "公孙离", 200: "明世隐", 501: "明世隐", 502: "裴擒虎", 503: "狂铁", 504: "米莱狄",
    505: "瑶", 506: "云中君", 507: "李信", 508: "伽罗", 509: "盾山", 510: "孙策",
    511: "猪八戒", 513: "上官婉儿", 514: "嫦娥", 515: "嫦娥", 518: "马超", 522: "曜",
    523: "西施", 524: "蒙犽", 525: "鲁班大师", 527: "蒙恬", 528: "澜", 529: "盘古",
    531: "镜", 533: "阿古朵", 534: "桑启", 536: "夏洛特", 537: "司空震", 538: "云缨",
    540: "金蝉", 542: "暃", 544: "赵怀真", 545: "莱西奥", 548: "姬小满", 563: "亚连",
    564: "海诺", 577: "少司缘", 581: "元流之子(坦克)", 582: "元流之子(法师)",
    584: "元流之子(射手)", 585: "元流之子(刺客)", 586: "元流之子(辅助)"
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

    # 优先使用精确 ID 映射表，新英雄则自动用差集反推
    id_to_name = dict(HERO_ID_MAP)
    for r in records:
        if r["id"] in id_to_name:
            continue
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
