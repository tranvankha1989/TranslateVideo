"""Trận đánh và chiêu thức diễn bằng người có khớp với hiệu ứng vẽ tay (frames/act.py), chen vào sân khấu thường. Không cần máy vẽ.

Đạo diễn vẫn tính ai ngã, ai bị thương, đứng đâu sau đó như trước; ở đây chỉ thay hình và tiếng của đúng đoạn ấy.
"""
from zlib import crc32

from . import arms, situation, vfx
from .backgrounds import INSIDE, base
from .draw import TALL, Ht, W
from .motion import RH

TRACES = ("HIT", "stop", "shk", "flash", "gh", "gush", "blood", "dust", "roll", "shots", "pre", "mid", "post", "spells", "dim", "bolts", "inserts", "sfx")  # những thứ đạo diễn ghi vào sân khấu cho một đoạn đánh
LONG, SHORT = {"comeback": 9}, {"comeback": 5, "crush": 4}  # số hiệp theo tình thế, còn lại là 10 và 5
NEAR = 400 if TALL else 520  # xong trận thì đứng cách nhau chừng này
CAM = 1.3 if TALL else 1.15


def _whole(D, *people) -> bool:
    """Có hình cả người mới có khớp để diễn; đang bị đóng băng thì không cử động được."""
    return all(c.look.get("body_image") and c.id not in D.dead and not (c.ice and c.ice[1] > D.t) for c in people)


def _use(D, who):
    arm = arms.ARMS.get(D.weapons.get(who))
    return arm.use if arm else ""


def duel_fits(D, b, a, v) -> bool:
    return _whole(D, a, v) and all(D.state[c.id] == "stand" and _use(D, c.id) != "bow" for c in (a, v)) and b.get("mood") not in situation.GENTLE


def skill_fits(D, b, a, v) -> bool:
    guard = b.get("shield") in D.cast and b.get("shield") not in (a.id, v.id) and b.get("result") != "block"
    return _whole(D, a, v) and D.state[a.id] == "stand" and not D.ward and not guard and not (b.get("area") and b.get("result") != "block")


def _colour(look, own=None) -> str:
    form = own or next(iter(look["forms"].values()), None)
    b, g, r = form["col"] if form else (255, 212, 127)
    return f"#{int(r):02x}{int(g):02x}{int(b):02x}"


def _spec(D, b, a, v, t, **more):
    from ..frames.rig import held

    return {"kind": b["type"], "move": "", "element": "", "result": b.get("result") or "hit", "final": False, "down": "", "mood": b.get("mood") or "even", "kneels": bool(b.get("kneels")), "rounds": 0,
            "seed": crc32(str(b.get("id")).encode()), "left": bool(a.x(t) <= v.x(t)), "inside": base(D.scene.get("background") or "sunset") in INSIDE, "colour": _colour(a.look), "foe_colour": _colour(v.look), "armed": [held(D.weapons.get(c.id)) is not None for c in (a, v)], **more}


def _play(D, spec, a, v, t0, t1):
    """Ghi đoạn diễn từ t0 tới t1 và các tiếng của nó."""
    from ..frames import act, moves

    S, long = D.S, act.seconds(spec)
    at = lambda s: t0 + s / long * (t1 - t0)
    for name, s in moves.sounds(spec):
        if name.startswith("hit:"):
            S.HIT.append((at(s), name[4:], a, v, RH))
        elif name.startswith("skill:"):  # tên có kèm lúc tung và lúc trúng, tính bằng khung
            *head, go, hit = name.split(":")
            S.sfx.append((at(s), ":".join([*head, *(f"{float(x) * (t1 - t0) / 30 / long:.1f}" for x in (go, hit))]), 1., 0))
        else:
            S.sfx.append((at(s), name, 1., 0))
    S.acts.append({"t0": t0, "t1": t1, "spec": spec, "mid": (a.x(t0) + v.x(t0)) / 2, "who": [(c.look, D.weapons.get(c.id)) for c in (a, v)], "peak": at(moves.peak(spec) / moves.BEAT)})


def _gather(a, v, t):
    """Đánh nhau thì đã áp sát: xong trận hai người vẫn đứng gần, khỏi phải lùi máy ra thật xa mới thấy đủ."""
    gap = v.x(t) - a.x(t)
    if abs(gap) > NEAR:
        v.move(t + 2, t + 20, a.x(t) + NEAR * (1 if gap > 0 else -1), "s")


def fight(D, b, a, v):
    """a thắng hiệp này."""
    from ..frames import act

    S, t0 = D.S, D._past(a, v, D.t)
    D._bars(0)
    for c, o in ((a, v), (v, a)):
        D._face(c, o, t0)
    D.loser, D.fights = v, D.fights + 1
    D.log.append("")
    _gather(a, v, t0)
    long = b.get("length") == "long"
    spec = _spec(D, b, a, v, t0, rounds=(LONG if long else SHORT).get(b.get("mood"), 10 if long else 5))
    end = t0 + act.seconds(spec) * 30
    D._hurt(v.id, 1, end - 30, a.f(t0), 0)
    for c in (a, v):
        c.eye += [(t0, "angry"), (end, "normal")]
        D._ready(c, t0 + 2, end + 30)
        D._idle(c.id, end + 30, 12)
    if b.get("kneels"):  # bước sau còn quỳ
        v.act(end - 12, ("kneel", 0), bl=1)
        D.state[v.id] = "kneel"
    _play(D, spec, a, v, t0, end)
    D._cam_fight(end, a, v)
    D.last_speaker, D.t = None, end + 8


def skill(D, b, a, v, form, handler):
    """form: chiêu đang dùng. handler: cách diễn cũ, chạy để có kết cục (ai ngã, ai bị thương) rồi bỏ hình và tiếng của nó."""
    from ..frames import act

    S, t0 = D.S, D.t
    fire = D.looks[a.id]["hair"] == "fire"
    pose = {"stand": ""}.get(D.state[v.id], D.state[v.id])
    spec = _spec(D, b, a, v, t0, move=form["move"] if form else "beam", element=form["kind"] if form else "fire" if fire else "light", down=pose if pose in ("kneel", "down") else "",
                 final=b.get("id") == D.scene.get("finale") and b.get("result") != "block", **({"colour": _colour(a.look, form)} if form else {}))
    need, before = act.seconds(spec) * 30, {k: len(getattr(S, k)) for k in TRACES}
    if spec["result"] == "block":  # đỡ được thì không ai ngã, ai đứng đâu vẫn đứng đó
        D._bars(0)
        for c, o in ((a, v), (v, a)):
            D._face(c, o, t0)
            c.eye += [(t0, "angry"), (t0 + need, "normal")]
            D._ready(c, t0 + 2, t0 + need + 30)
            D._idle(c.id, t0 + need + 20, 12)
        _gather(a, v, t0)
        D.last_speaker, D.t = None, t0 + need
    else:
        handler(b)
    for k, n in before.items():
        new = getattr(S, k)[n:]
        del getattr(S, k)[n:]
        if k == "post":  # băng bám chân còn đó tới khi đứng dậy được
            S.post += [f for f in new if getattr(f, "__qualname__", "").startswith(vfx.frozen.__name__)]
        elif k == "sfx":
            S.sfx += [x for x in new if x[1] == "unsheathe"]
    end = max(D.t, t0 + need)
    _play(D, spec, a, v, t0, end)
    if spec["final"]:
        S.drops.append((max(0, S.acts[-1]["peak"] - 18), S.acts[-1]["peak"], .8))
    for who, at in D.late.items():
        if at > t0:
            D.late[who] = max(at, end + 4)
    D._cam_fight(end, a, v)
    D.t = max(D.t, end + 8)


def active(S, q):
    return next((w for w in S.acts if w["t0"] <= q < w["t1"]), None)


def picture(S, i, now):
    """Khung thứ i của đoạn diễn, chưa có mưa gió. Nền là chính sân khấu ấy lúc không có ai."""
    from ..frames import act, moves
    from .stage import _stage, view

    spec = now["spec"]
    if "stage" not in now:
        kept, crew, bare = S.CAM[i].copy(), S.nv, {k: getattr(S, k) for k in ("rain", "air", "HIT", "flash", "shk", "bolts", "blood", "gush", "dust", "gh", "shots", "post", "rides", "veil")}
        way, ring = S.GOC[i], S.arenas
        try:
            for k, x in bare.items():
                setattr(S, k, 0 if k == "rain" else [])
            S.nv, S.arenas, S.GOC[i] = [], [], 0
            S.CAM[i] = now["mid"], 172, CAM
            floor = Ht * (.86 if TALL else .93)
            low = view(S, i).p(now["mid"], S.hill(now["mid"]) if S.hill else 0)[1]
            S.CAM[i] = now["mid"], 172 + (floor - low) / CAM, CAM
            if "deep" in S.art:
                S.CAM[i][1] = S.art["deep"].level(CAM, now["mid"], S.CAM[i][1])
            foot = view(S, i).p(now["mid"], S.hill(now["mid"]) if S.hill else 0)[1] / Ht
            place = _stage(S, i)
        finally:
            for k, x in bare.items():
                setattr(S, k, x)
            S.nv, S.arenas, S.GOC[i], S.CAM[i] = crew, ring, way, kept
        now["stage"] = act.Stage(spec, not TALL, *now["who"], place, foot)
    t = (S.CLK[i] - now["t0"]) / (now["t1"] - now["t0"]) * act.seconds(spec) * moves.BEAT
    return act.frame(now["stage"], t, W, Ht)
