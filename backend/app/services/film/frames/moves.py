"""Nhịp của trận đánh và chiêu thức: lúc nào lấy đà, lúc nào trúng, tiếng gì kêu lúc nào.

Thời gian tính bằng nhịp, 24 nhịp một giây. Phần vẽ nằm ở act.py; hai bên cùng đọc bảng này nên hình và tiếng luôn khớp.
"""
import random

BEAT = 24
RELEASE = 29                 # nhịp tung chiêu, sau khi gom lực
TRAVEL = {"slash": 9, "beam": 5, "bolt": 4, "ball": 12, "sky": 8, "rain": 12, "spikes": 11, "tornado": 14, "wave": 12, "bind": 9, "clone": 9, "array": 14, "drop": 10, "summon": 13}
LASTS = {"beam": 14, "bolt": 12, "rain": 26, "tornado": 24, "bind": 20, "clone": 34, "array": 20}  # chiêu còn đánh tiếp sau lần trúng đầu
SPIRIT, HUSH, BLOW, CALM, OVER = 14, 38, 51, 82, 124  # đòn quyết định: linh ảnh hiện, lặng đi, chém xuống, trời sáng lại, hết
GETUP = 44                   # trúng đòn cuối thì ngã, rồi gượng dậy
ROUND, CONTACT = 20, 10      # mỗi hiệp giao đấu và nhịp trúng trong hiệp
WAYS = ("down", "cross", "rise", "leap")

def skill(move: str, final: bool = False, result: str = "hit") -> dict:
    """Các mốc của một chiêu; hits là những lần trúng."""
    if final:
        return {"release": BLOW - 6, "hit": BLOW, "hits": [BLOW], "end": OVER}
    hit = RELEASE + TRAVEL[move]
    more = {"clone": [hit + 8 * k for k in range(1, 5)], "rain": [hit + 9, hit + 18], "array": [hit + 7, hit + 14]}.get(move, [])
    return {"release": RELEASE, "hit": hit, "hits": [hit, *more], "end": hit + LASTS.get(move, 0) + 34 - 14 * (result == "block")}


def fight(seed: int, count: int, result: str, mood: str = "even") -> dict:
    """Các hiệp giao đấu theo tình thế. by 0 là người thắng, luôn có đòn cuối; long: hiệp ấy dài mấy nhịp; back: ra đòn xong lùi mấy bước."""
    r, ways, rounds, at = random.Random(seed), [], [], 6
    while len(ways) < count:
        more = r.sample(WAYS, 4)
        ways += more if not ways or more[0] != ways[-1] else more[::-1]
    for n in range(count):
        last, by = n == count - 1, (count - 1 - n) % 2
        by = {"crush": int(not last), "guard": 1 if n < count // 2 else by, "fury": 0}.get(mood, by)  # áp đảo, che chở: để đối thủ đánh trước; căm hận: đánh dồn
        end = "dodge" if n % 3 == 1 and mood != "guard" else "block"
        if mood == "comeback" and by and n >= count // 2 and all(x["end"] != "hit" for x in rounds):  # người thắng bị đánh ngã một lần rồi mới xoay được thế
            end = "hit"
        if last:
            end = {"miss": "dodge"}.get(result, result)
        long = ROUND + (GETUP - 10 if end == "hit" and not last else 0)
        rounds.append({"at": at, "by": by, "way": "down" if last and ways[n] == "rise" else ways[n], "end": end, "long": long, "back": 30})
        at += long
    for a, b in zip(rounds, rounds[1:]):  # cùng một người ra đòn tiếp thì lùi lấy đà
        a["back"] = 150 if a["by"] == b["by"] else 30
    return {"rounds": rounds, "end": at + (GETUP if result == "hit" else 22)}


SOLO = 10, 16                # mỗi người xông lên: nhịp vũ khí chạm nhau, nhịp bị đánh trả
MOB_IN, STEP, SWEEP = 26, 24, 22   # đánh cả toán: họ kéo vào, mỗi người xông lên cách nhau, từ lúc cả tốp cùng xông tới lúc bị quét văng


def mob(count: int, form: bool = False, move: str = "", far: bool = False) -> dict:
    """Một người đánh cả toán: từng người xông lên bị hạ (solos: lúc bắt đầu của mỗi người), rồi tốp cuối cùng xông vào một lượt (rest) và bị quét văng ở nhịp blow.
    form: đòn cuối là chiêu thức có tên, bắt đầu gom lực ở nhịp cast. far: đánh từ xa, không để ai tới gần, cả toán cùng trúng chiêu."""
    rest = count if far else min(3, (count + 1) // 2)
    solos = [MOB_IN + STEP * n for n in range(count - rest)]
    cast = MOB_IN + STEP * len(solos) + 4 * bool(solos)
    m = skill(move) if form else None
    blow = cast + (m["hit"] if m else SWEEP)
    return {"solos": solos, "rest": rest, "cast": cast, "blow": blow, "hits": [cast + x for x in m["hits"]] if m else [blow], "end": cast + m["end"] + 8 if m else blow + 40}


def clash(seed: int, count: int) -> dict:
    """Hai toán lính giáp lá cà: mỗi cặp một kế hoạch giao đấu riêng, vào trận lệch nhau vài nhịp."""
    pairs = []
    for n in range(min(3, max(2, count))):
        plan = fight(seed + 31 * n, 4, "hit")
        pairs.append({"from": MOB_IN + 7 * n, "stay": True, **plan})
    return {"pairs": pairs, "end": max(p["from"] + p["end"] for p in pairs) - 14}


def crowd_of(act: dict) -> dict:
    return clash(act["seed"], act["rounds"]) if act["kind"] == "clash" else mob(act["rounds"], bool(act["move"]), act["move"], act.get("far", False))


def length(act: dict) -> float:
    """Cả đoạn dài mấy nhịp."""
    return (crowd_of(act) if act["kind"] in ("mob", "clash") else rounds_of(act) if act["kind"] == "fight" else skill(act["move"], act["final"], act["result"]))["end"]


def _blows(rounds, armed, blows, at=0) -> list[list]:
    out = []
    for r in rounds:
        t = at + r["at"] + CONTACT
        out.append(["swoosh", (t - 4) / BEAT])
        if r["end"] != "dodge":
            out.append(["clang" if r["end"] == "block" and all(armed) else "thud" if r["end"] == "block" else blows[r["by"]], t / BEAT])
        if r["end"] == "hit":
            out.append(["fall", (t + 14) / BEAT])
    return out


def rounds_of(act: dict) -> dict:
    return fight(act["seed"], act["rounds"], act["result"], act.get("mood") or "even")


def peak(act: dict) -> float:
    """Nhịp đẹp nhất của đoạn: ngay sau đòn quyết định."""
    if act["kind"] == "mob":
        return crowd_of(act)["blow"] + 3
    if act["kind"] == "clash":
        return MOB_IN + CONTACT + 2
    return (rounds_of(act)["rounds"][-1]["at"] + CONTACT if act["kind"] == "fight" else skill(act["move"], act["final"], act["result"])["hit"]) + 2


def sounds(act: dict) -> list[list]:
    """[tên tiếng, giây] tính từ đầu đoạn. armed: người ra đòn, đối thủ có cầm vũ khí không."""
    blows = ["hit:slash" if x else "hit:punch" for x in act["armed"]]
    if act["kind"] == "fight":
        return _blows(rounds_of(act)["rounds"], act["armed"], blows)
    if act["kind"] == "clash":
        return [["step", x / BEAT] for x in range(4, MOB_IN, 5)] + sorted((x for p in crowd_of(act)["pairs"] for x in _blows(p["rounds"], act["armed"], blows, p["from"])), key=lambda x: x[1])
    if act["kind"] == "mob":
        m = crowd_of(act)
        out = [["step", x / BEAT] for x in range(4, MOB_IN, 5)]
        for n, t in enumerate(m["solos"]):
            if n % 3 == 0:
                out.append(["clang" if all(act["armed"]) else "thud", (t + SOLO[0]) / BEAT])
            out += [["swoosh", (t + SOLO[1] - 4) / BEAT], [blows[0], (t + SOLO[1]) / BEAT], ["fall", (t + SOLO[1] + 14) / BEAT]]
        if act["move"]:
            k = skill(act["move"])
            out += [[f"skill:{act['element']}:{act['move']}:hit:{1 if act['left'] else -1}:{k['release'] / BEAT * 30:.1f}:{k['hit'] / BEAT * 30:.1f}", m["cast"] / BEAT], *[[blows[0], t / BEAT] for t in m["hits"][:3]]]
        else:
            out += [["charge", m["cast"] / BEAT], ["swoosh", (m["blow"] - 5) / BEAT], [blows[0], m["blow"] / BEAT], ["boom", m["blow"] / BEAT]]
        return sorted([*out, ["fall", (max(m["hits"]) + 15) / BEAT]], key=lambda x: x[1])
    blow = "hit:final" if act["final"] else blows[0]
    m = skill(act["move"], act["final"], act["result"])
    kind = f"skill:{act['element']}:{act['move']}:{'block' if act['result'] == 'block' else 'hit'}:{1 if act['left'] else -1}:{m['release'] / BEAT * 30:.1f}:{m['hit'] / BEAT * 30:.1f}"  # hai mốc cuối tính bằng khung, 30 khung một giây
    if act["final"]:
        return [["thunder", .1], ["charge", SPIRIT / BEAT], ["swoosh", (BLOW - 5) / BEAT], ["boom", BLOW / BEAT], ["thunder", BLOW / BEAT], [blow, BLOW / BEAT], ["fall", (BLOW + 15) / BEAT]]
    return [[kind, 0], *[["clang" if act["result"] == "block" else blow, t / BEAT] for t in m["hits"][:3] if act["result"] != "miss"]]
