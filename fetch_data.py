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

# 常用王者荣耀英雄汉字拼音映射表（用于生成全拼与首字母，支持零延迟拼音搜索）
CHAR_PINYIN = {
    "阿": "a", "艾": "ai", "安": "an", "敖": "ao", "八": "ba", "白": "bai", "百": "bai",
    "宝": "bao", "贝": "bei", "本": "ben", "扁": "bian", "波": "bo", "不": "bu", "蔡": "cai",
    "苍": "cang", "曹": "cao", "操": "cao", "婵": "chan", "嫦": "chang", "超": "chao", "成": "cheng",
    "程": "cheng", "蚩": "chi", "奼": "cha", "刺": "ci", "达": "da", "妲": "da", "大": "da",
    "刀": "dao", "狄": "di", "典": "dian", "貂": "diao", "东": "dong", "盾": "dun", "朵": "duo",
    "娥": "e", "耳": "er", "儿": "er", "法": "fa", "芳": "fang", "飞": "fei", "妃": "fei",
    "暃": "fei", "锋": "feng", "辅": "fu", "夫": "fu", "伽": "jia", "干": "gan", "高": "gao",
    "戈": "ge", "公": "gong", "宫": "gong", "谷": "gu", "古": "gu", "关": "guan", "官": "guan",
    "鬼": "gui", "海": "hai", "韩": "han", "号": "hao", "后": "hou", "虎": "hu", "花": "hua",
    "怀": "huai", "环": "huan", "黄": "huang", "皇": "huang", "火": "huo", "姬": "ji", "吉": "ji",
    "己": "ji", "渐": "jian", "姜": "jiang", "将": "jiang", "戒": "jie", "金": "jin", "瑾": "jin",
    "镜": "jing", "京": "jing", "橘": "ju", "君": "jun", "铠": "kai", "客": "ke", "轲": "ke",
    "空": "kong", "孔": "kong", "狂": "kuang", "兰": "lan", "澜": "lan", "老": "lao", "雷": "lei",
    "李": "li", "里": "li", "莉": "li", "离": "li", "连": "lian", "廉": "lian", "良": "liang",
    "亮": "liang", "烈": "lie", "琳": "lin", "陵": "ling", "刘": "liu", "六": "liu", "流": "liu",
    "鲁": "lu", "露": "lu", "卢": "lu", "吕": "lv", "罗": "luo", "洛": "luo", "马": "ma",
    "满": "man", "梦": "meng", "蒙": "meng", "芈": "mi", "米": "mi", "明": "ming", "魔": "mo",
    "莫": "mo", "墨": "mo", "木": "mu", "娜": "na", "哪": "na", "牛": "niu", "女": "nv",
    "诺": "nuo", "盘": "pan", "裴": "pei", "颇": "po", "七": "qi", "奇": "qi", "启": "qi",
    "乔": "qiao", "擒": "qin", "权": "quan", "鹊": "que", "仁": "ren", "人": "ren", "桑": "sang",
    "瑟": "se", "山": "shan", "尚": "shang", "上": "shang", "少": "shao", "射": "she", "沈": "shen",
    "师": "shi", "施": "shi", "世": "shi", "守": "shou", "手": "shou", "司": "si", "思": "si",
    "苏": "su", "孙": "sun", "太": "tai", "坦": "tan", "特": "te", "天": "tian", "铁": "tie",
    "婉": "wan", "王": "wang", "韦": "wei", "维": "wei", "文": "wen", "娲": "wa", "悟空": "wukong",
    "悟": "wu", "武": "wu", "舞": "wu", "西": "xi", "夏": "xia", "香": "xiang", "项": "xiang",
    "小": "xiao", "邪": "xie", "心": "xin", "信": "xin", "星": "xing", "玄": "xuan", "雅": "ya",
    "亚": "ya", "娅": "ya", "牙": "ya", "言": "yan", "杨": "yang", "瑶": "yao", "曜": "yao",
    "咬": "yao", "一": "yi", "乙": "yi", "弈": "yi", "羿": "yi", "隐": "yin", "嬴": "ying",
    "影": "ying", "缨": "ying", "右": "you", "虞": "yu", "玉": "yu", "禹": "yu", "羽": "yu",
    "元": "yuan", "缘": "yuan", "月": "yue", "云": "yun", "约": "yue", "赞": "zan", "则": "ze",
    "吒": "zha", "张": "zhang", "昭": "zhao", "赵": "zhao", "真": "zhen", "甄": "zhen", "震": "zhen",
    "政": "zheng", "之": "zhi", "知": "zhi", "钟": "zhong", "中": "zhong", "忠": "zhong", "周": "zhou",
    "庄": "zhuang", "猪": "zhu", "诸": "zhu", "子": "zi", "宗": "zong", "馗": "kui", "溪": "xi",
    "莱": "lai", "狄": "di", "奥": "ao", "犽": "ya", "恬": "tian", "晟": "sheng", "惇": "dun"
}

def to_pinyin(name):
    full = []
    abbr = []
    for ch in name:
        py = CHAR_PINYIN.get(ch)
        if py:
            full.append(py)
            abbr.append(py[0])
    return "".join(full), "".join(abbr)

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
    # 包含 100段、300段（沈梦溪等）、500~650段全英雄
    candidate_ids = list(range(105, 210)) + list(range(300, 400)) + list(range(500, 650))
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
                    vs_map[key] = [round(h["winRate"] * 10000), m]
                    vs_raw[key] = (h["winRate"], m)

        for lane in data.get("synergyLanes", []):
            l_pos = lane.get("position")
            for h in lane.get("heroes", []):
                m = h.get("totalMatches", 0)
                if m >= 100:
                    with_map[f"{h['heroName']}|{l_pos}"] = [round(h["winRate"] * 10000), m]

        if len(vs_map) + len(with_map) < 5:
            continue

        records.append({
            "id": hid,
            "pos": pos,
            "base": round(data.get("baselineWinRate", 0.5) * 10000),
            "vs": vs_map,
            "with": with_map,
            "vs_raw": vs_raw,
        })

    votes = {}
    for r in records:
        hid_a, pos_a = r["id"], r["pos"]
        votes.setdefault(hid_a, {})
        for other in records:
            hid_b, pos_b = other["id"], other["pos"]
            if hid_a == hid_b and pos_a == pos_b:
                continue
            for k_b, (wr_a, m_a) in r["vs_raw"].items():
                name_b, lp_b = k_b.split("|")
                if int(lp_b) != pos_b:
                    continue
                for k_a, (wr_b, m_b) in other["vs_raw"].items():
                    name_a, lp_a = k_a.split("|")
                    if int(lp_a) == pos_a and m_a == m_b and abs((wr_a + wr_b) - 1.0) <= 0.002:
                        votes[hid_a][name_a] = votes[hid_a].get(name_a, 0) + 1

    id_to_name = {}
    for hid, name_counts in votes.items():
        if name_counts:
            id_to_name[hid] = max(name_counts.items(), key=lambda x: x[1])[0]

    final_heroes = []
    for r in records:
        name = id_to_name.get(r["id"], f"英雄_{r['id']}")
        py_full, py_abbr = to_pinyin(name)
        final_heroes.append({
            "name": name,
            "py": py_full,
            "abbr": py_abbr,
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

if __name__ == "__main__":
    main()
