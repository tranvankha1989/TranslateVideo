"""Âm thanh của phim: tiếng động + lời thoại từng cảnh, rồi nhạc nền khi ghép cả tập."""
from functools import lru_cache
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, fftconvolve, sosfilt

from . import noises, thunder
from .backgrounds import base
from .motion import ASSETS

SR = 44100
MUSIC_LEVEL = {"sad": .068, "tense": .06, "battle": .09, "memory": .064, "epic": .088, "hope": .072, "love": .085, "intro": .095}
UNDER = .4  # nhạc dưới lời đọc: số càng nhỏ nhạc càng to; chỗ lặng hẳn (0) và chỗ không ai nói (1) giữ nguyên


def _lp(x, f):
    return sosfilt(butter(2, f, "low", fs=SR, output="sos"), x)


def _bp(x, a, b):
    return sosfilt(butter(2, [a, b], "band", fs=SR, output="sos"), x)


def _norm(x, p=.9):
    return x * p / (np.abs(x).max() + 1e-9)


def _resample(x, rate):
    if rate == SR:
        return x
    n = int(len(x) * SR / rate)
    return np.interp(np.arange(n) * rate / SR, np.arange(len(x)), x)


def read_mono(path) -> np.ndarray:
    x, rate = sf.read(str(path), dtype="float64", always_2d=True)
    return _resample(x.mean(1), rate)


@lru_cache(maxsize=128)
def _sound(name):
    return read_mono(ASSETS / "sfx" / f"{name}.ogg")


@lru_cache(maxsize=1)
def _heart():
    x = np.arange(int(SR * .62)) / SR
    beat = lambda at, k: k * np.sin(2 * np.pi * 52 * (x - at) + 5 * np.exp(-(x - at).clip(0) * 28)) * np.exp(-(x - at).clip(0) * 17) * (x >= at) * np.clip((x - at) * 160, 0, 1)
    return (beat(0, .9) + beat(.23, .62)).astype(np.float32)


@lru_cache(maxsize=32)
def _group(prefix):
    return sorted(p.stem for p in (ASSETS / "sfx").glob(f"{prefix}_[0-9][0-9].ogg"))


def _speed(x, k):
    return np.interp(np.arange(0, len(x) - 1, k), np.arange(len(x)), x)


def _lay(*parts):
    out = np.zeros(max(len(x) for x, _ in parts))
    for x, g in parts:
        out[:len(x)] += x * g
    return _norm(np.tanh(out * 1.2))


def _loop(x, seconds, fade=.5):
    k = min(int(fade * SR), len(x) // 3)
    n = int(seconds * SR)
    out, w, i = np.zeros(n + len(x) + k), x.copy(), 0
    w[:k] *= np.linspace(0, 1, k)
    w[-k:] *= np.linspace(1, 0, k)
    while i < n:
        out[i:i + len(w)] += w
        i += len(w) - k
    return out[:n]


def _smooth(x, seconds):
    k = np.hanning(int(seconds * SR))
    return fftconvolve(x - 1, k / k.sum(), "same") + 1


class SceneMixer:
    def __init__(self, scene, voices: dict[str, str]):
        self.S, self.voices = scene, voices
        self.n = int(scene.N / 30 * SR)
        self.rng = np.random.default_rng(3)
        self.count: dict[str, int] = {}
        self.bus = {k: np.zeros((self.n + SR * 8, 2)) for k in ("bed", "fx", "big", "voice")}

    def pick(self, prefix):
        names = _group(prefix)
        k = self.count.get(prefix, -1) + 1
        self.count[prefix] = k
        return _sound(names[(k * 7 + 3) % len(names)])

    def put(self, bus, x, t, g=1.0, pan=0.0):
        i = int(max(0, t) * SR)
        y = self.bus[bus]
        x = x[:max(0, len(y) - i)] * g
        y[i:i + len(x), 0] += x * (1 - max(0, pan))
        y[i:i + len(x), 1] += x * (1 + min(0, pan))

    def noise(self, d):
        return self.rng.standard_normal(int(d * SR))

    def _rise(self, d, f0=90, f1=600):
        u = np.arange(int(d * SR)) / SR / d
        tone = np.sin(2 * np.pi * np.cumsum(f0 + (f1 - f0) * u ** 2) / SR) * u ** 1.5 * .5
        return _norm(tone + _bp(self.noise(d), 400, 4200) * u ** 2 * .7 + _lp(self.noise(d), 260) * u * 2)

    def _drum(self):
        t = np.arange(int(1.6 * SR)) / SR
        x = np.sin(2 * np.pi * np.cumsum(44 + 70 * np.exp(-t * 30)) / SR) * np.exp(-t * 3.2)
        return _norm(x + _bp(self.noise(1.6), 200, 1200) * np.exp(-t * 40) * .4)

    def _pluck(self, f):
        t = np.arange(int(1.5 * SR)) / SR
        return sum(np.sin(2 * np.pi * f * k * (1 + .0004 * k * k) * t * (1 + .004 * np.exp(-t * 9))) * np.exp(-t * (2.2 + 1.5 * k)) * np.sin(k * .7) / k for k in range(1, 9)) * np.minimum(1, t * 900)

    def _flute(self):
        t = np.arange(int(.9 * SR)) / SR
        f = np.interp(t, [0, .06, .4, .5, .9], [720, 784, 784, 880, 880]) * (1 + .008 * np.sin(2 * np.pi * 5.5 * t) * np.clip(t * 4, 0, 1))
        ph = 2 * np.pi * np.cumsum(f) / SR
        x = np.sin(ph) + .3 * np.sin(2 * ph) + .1 * np.sin(3 * ph) + .05 * _bp(self.noise(1.), 1500, 6000)[:len(t)]
        return _norm(x * np.minimum(1, t / .05) * np.clip((.9 - t) / .25, 0, 1))

    def effect(self, name, t, g, pan):
        vary = lambda x, a=.05: _speed(x, 1 + self.rng.uniform(-a, a))
        put, pick, D = self.put, self.pick, self.S.N / 30
        story = getattr(self.S, "closing", None)
        if name == "gun":
            put("big", vary(pick("gun"), .04), t, .85 * g, pan)
            put("fx", vary(pick("metal")), t + .55, .10, pan)
        elif name.startswith("bed_"):  # tiếng nền suốt cảnh
            if name == "bed_spooky":  # tiếng ma vọng rất trầm, chậm
                x = _lp(_speed(_sound("ghost_04"), .5), 1500) * .5
            else:
                x = _sound("fire") * .5 if name == "bed_fire" else _sound(name)
            i = ((story[0] if story else int(self.S.N)) * 7919) % len(x)  # mỗi cảnh vào từ một chỗ khác
            put("bed", _loop(np.roll(x, -i) if len(x) > 4 * SR else x, D, 1.), 0, .8 * g, pan)
        elif name in noises.POINTS and noises.POINTS[name][2]:
            _, _, files, loud, speed, _ = noises.POINTS[name]
            x = _speed(pick(files), speed * (1 + self.rng.uniform(-.04, .04)))
            if name in ("roar", "zombie", "growl"):  # thêm một lớp trầm cho to xác
                low = _speed(x, .72)
                x = _lay((x, 1), (np.pad(low, (int(.03 * SR), 0)), .8))
            if name == "zombie":  # cả bầy, không chỉ một con
                y = _speed(pick(files), speed * .9)
                x = _lay((x, 1), (np.pad(y, (int(.55 * SR), 0)), .7))
            put("fx" if g < .5 else "big", x, t, loud * g, pan)
        elif name == "loose":  # dây cung bật
            put("fx", _lay((_norm(pick("bow")), 1), (_speed(pick("swish"), 1.3), .5)), t, .75 * g, pan)
        elif name == "thud":
            put("big", _lay((_norm(pick("thud")), 1), (pick("meat"), .4)), t, .7 * g, pan)
        elif name == "crack":
            put("big", _lay((_norm(pick("whip")), 1), (_speed(pick("whip"), .8), .5)), t, .75 * g, pan)
        elif name == "zither":  # gảy mấy dây liền nhau, âm giai năm cung
            put("fx", _lay(*[(np.pad(self._pluck(f), (int(.07 * SR * k), 0)), 1 - .15 * k) for k, f in enumerate(self.rng.permutation([293.7, 329.6, 392., 440., 523.3, 587.3])[:3])]), t, .5 * g, pan)
        elif name == "flute":
            put("fx", self._flute(), t, .4 * g, pan)
        elif name in ("rain", "fire", "waves"):
            put("bed", _loop(_sound(name), D, .5), 0, g * (1 if name == "rain" else .8), pan)
        elif ":" in name or name == "cough":
            from . import spells
            kind = name.split(":")[0]
            put("fx" if kind in ("cast", "cough") else "big", spells.play(name), t, {"cast": .55, "go": .62, "strike": 1., "wake": .95, "cough": .8}[kind] * g, pan)
        elif name == "drone":  # tiếng nền trầm rờn rợn suốt cảnh
            k = np.arange(int(D * SR)) / SR
            put("bed", (np.sin(2 * np.pi * 49 * k) + .7 * np.sin(2 * np.pi * 51.7 * k) + .35 * np.sin(2 * np.pi * 98.6 * k) + _lp(self.noise(D), 160)[:len(k)] * 1.5) * (.6 + .4 * np.sin(k * .5)), 0, .055 * g)
        elif name == "wind":
            put("bed", _loop(_sound("bed_breeze"), D, 1.), 0, .6 * g)
        elif name == "gale":  # gió rít từng cơn
            k = np.arange(int(D * SR)) / SR
            gust = (.35 + .65 * (.5 + .5 * np.sin(k * .9 + 1)) ** 2) * (.8 + .2 * np.sin(k * 3.1))
            put("bed", _loop(_sound("bed_gale"), D, 1.)[:len(k)] * gust, 0, 1.1 * g)
        elif name == "gust":  # một cơn gió mạnh thổi qua rồi lặng
            x = _loop(_sound("bed_gale"), 3.4, .5)
            k = np.linspace(0, 1, len(x)).reshape(-1, *[1] * (x.ndim - 1))
            put("fx", x * np.minimum(1, k * 6) * np.minimum(1, (1 - k) * 2.4), t, 1.5 * g, pan)
        elif name == "thunder":
            k = self.count["sét"] = self.count.get("sét", -1) + 1
            near = g >= .5  # nhỏ là sấm ở xa: chỉ rền, không có tiếng xé
            x = _lay((thunder.clap(k % 3, near), 1), (_norm(pick("thunder")), .55))
            head = np.interp(np.arange(len(x)) / SR, [.9, 1.6], [1, 0])  # tiếng nổ nghe trọn, phần rền phía sau nhường lời thoại
            put("big", x * head, t, (1.15 if near else 1.) * g, pan)
            put("fx", x * (1 - head), t, (1.15 if near else 1.) * g, pan)
        elif name == "blaze":  # lửa bùng lên một lúc
            x = _sound("fire")
            x = x[:min(len(x), int(1.6 * SR))]
            put("fx", x * np.linspace(1, 0, len(x)).reshape(-1, *[1] * (x.ndim - 1)), t, .9 * g, pan)
        elif name == "splash":
            put("fx", _lay((_sound("splash"), 1), (_speed(_sound("splash"), .7), .7)), t, .8 * g, pan)
        elif name == "rock":
            put("big", _lay((_sound("stone"), 1), (_speed(_sound("stone"), .6), .8), (_sound("crack"), .3)), t, .8 * g, pan)
        elif name == "cloth":
            put("fx", _lay((vary(pick("cloth")), 1), (pick("swish"), .3)), t, .5 * g, pan)
        elif name == "step":
            ground = {"snow": "snow", "forest": "leaf", "bamboo": "leaf"}.get(base(self.S.nen or ""))  # đi trên tuyết, trên lá khô nghe khác
            put("fx", _lay((vary(pick("step"), .08), .5 if ground else 1), *([(_norm(pick(ground)), .8)] if ground else [])), t, .55 * g, pan)
        elif name == "drum":
            put("big", self._drum(), t, .8 * g)
        elif name == "clang":
            put("big", vary(pick("clash"), .04), t, .6 * g, pan)
        elif name == "heart":  # hai nhịp tim trầm
            put("big", _heart(), t, 1.1 * g, pan)
        elif name == "tear":  # da thịt toạc ra
            put("fx", _lay((_speed(pick("meat"), 1.25), .8), (_speed(pick("cloth"), 1.4), .6)), t, .6 * g, pan)
        elif name == "unsheathe":  # lưỡi kiếm trượt khỏi vỏ rồi ngân
            put("fx", _lay((_speed(pick("sword"), 1.3), 1), (_speed(pick("metal"), 1.5), .35)), t, .5 * g, pan)
        elif name == "sheathe":
            put("fx", _lay((_speed(pick("swish"), .8), .5), (_speed(pick("metal"), .9), .8)), t, .35 * g, pan)
        elif name == "slash":
            put("big", _lay((pick("sword"), 1), (pick("swish"), .5)), t, .55 * g, pan)
        elif name == "smash_wood":  # gỗ gãy: tiếng nứt giòn đè lên tiếng đổ nặng
            put("big", _lay((_norm(_sound("crack")), 1), (_norm(_sound("wood")), .8), (_speed(_norm(pick("thud")), .8), .8), (_lp(_sound("stone"), 1800), .5)), t, .9 * g, pan)
        elif name == "smash_jar":  # sành vỡ
            put("big", _lay((_speed(_norm(_sound("glass")), .72), 1), (_norm(_sound("crack")), .4), (_speed(_norm(_sound("stone")), 1.3), .4)), t, .85 * g, pan)
        elif name == "break":
            put("big", _lay((pick("metal"), 1), (_sound("glass"), .6), (_sound("crack"), .5), (pick("clash"), .6)), t, .95 * g, pan)
        elif name == "cock":
            put("fx", _lay((pick("metal"), 1.), (_speed(pick("metal"), 1.7), .5)), t, .5 * g, pan)
        elif name == "hit":
            put("big", _lay((pick("hit"), 1), (pick("meat"), .6)), t, .8 * g, pan)
        elif name == "fall":
            put("fx", _lay((_speed(pick("hit"), .75), 1), (pick("step"), .6), (_lp(_sound("stone"), 700), .7)), t, .8 * g, pan)
        elif name == "swoosh":
            put("fx", pick("swoosh"), t, .75 * g, pan)
        elif name == "charge":
            put("fx", self._rise(1.55), t, .55 * g, pan)
        elif name == "beam":
            k = np.arange(int(1.75 * SR)) / SR
            x = _lp(self.noise(1.75), 420) * 1.6 + _bp(self.noise(1.75), 900, 5000) * (.2 + .12 * np.sin(55 * k))
            put("big", _norm(x[:len(k)]) * np.minimum(1, (1.75 - k) / .1), t, .6 * g)
            put("big", _lp(_sound("boom"), 900), t, .6)
        elif name == "boom":
            put("big", _sound("boom"), t, .9 * g, pan)

    def impact(self, kind, x, p):
        put, pick = self.put, self.pick
        if kind == "miss":
            put("fx", _speed(pick("swish"), .9), x - .12, .7, p)
            put("fx", pick("swoosh"), x - .15, .3, p)
            return
        put("fx", pick("swish"), x - .14, .5, p)
        if kind == "punch":
            put("big", _lay((pick("hit"), 1), (pick("meat"), .7)), x, .8, p)
        elif kind == "kick":
            put("big", _lay((_speed(pick("hit"), .8), 1), (pick("meat"), .7), (_lp(_sound("cannon"), 300), .6)), x, .95 * self.S.genre.dub, p)
        elif kind == "slash":
            put("big", _lay((pick("sword"), .9), (pick("meat"), .7)), x, .8, p)
        else:
            put("big", _lay((_sound("boom"), .9), (_speed(pick("sword"), .7), .9), (_speed(pick("hit"), .7), 1.)), x, 1.)

    def render(self):
        """Trả về (tiếng cảnh chưa có nhạc, đường nhường tiếng dùng cho nhạc nền)."""
        S = self.S
        real = lambda q: S.real(q) / 30
        duck, hush, calm = (np.ones(self.n + SR * 8) for _ in range(3))
        for t, name, g, pan in S.sfx:
            if name.startswith("skill:"):  # tiếng của chiêu là một bản liền: nền và nhạc nhỏ lại cho nghe rõ
                from .skill_sounds import track

                _, el, move, result, side, go, end = name.split(":")
                a, b = (round(real(t + k) - real(t), 3) for k in (float(go), float(end)))
                y = track(el, move, a, b, result == "block")
                i = int(real(t) * SR)
                y = (y if side == "-1" else y[:, ::-1])[:max(0, len(self.bus["big"]) - i)]
                self.bus["big"][i:i + len(y)] += y * g
                calm[i:i + int((b + 1.4) * SR)] = .4
                continue
            self.effect(name, real(t), g, float(pan))
        for t, kind, a, v, j in S.HIT:
            x = real(t)
            self.impact(kind, x, float(np.clip(v.x(t) / 1800, -.35, .35)))
            if kind == "final":
                hush[int(max(0, x - .9) * SR):int(max(0, x - .02) * SR)] = .06
        for t, key, who, _ in S.say:
            if key not in self.voices:
                continue
            y, i = read_mono(self.voices[key]), int(real(t) * SR)
            actor = next((c for c in S.nv if c.id == who), None)
            cam = S.CAM[min(S.N - 1, S.real(t))][0]
            pan = float(np.clip((actor.x(t) - cam) / 2600, -.16, .16)) if actor else 0
            self.put("voice", y, i / SR, .62, pan)
            duck[max(0, i - 3000):i + len(y) + 5000] = .2
        duck, hush, calm = _smooth(duck, .35)[:, None], _smooth(hush, .25)[:, None], _smooth(calm, .5)[:, None]
        ir = _lp(self.noise(1.5) * np.exp(-np.arange(int(1.5 * SR)) / SR * 4.2), 4500)
        ir /= np.sqrt((ir ** 2).sum())
        wet = lambda b, g: self.bus[b] + g * np.stack([fftconvolve(self.bus[b][:, c], np.roll(ir, c * 431))[:len(self.bus[b])] for c in (0, 1)], 1)
        mix = self.bus["bed"] * (.2 + .8 * duck) * hush * calm * .7 + wet("fx", .10) * (.35 + .65 * duck) + wet("big", .14) * .92 + wet("voice", .03) * 1.75
        loud = np.abs(self.bus["big"]).max(1)
        block = np.maximum.reduceat(loud, np.arange(0, len(loud), 441))
        decay = np.exp(-np.arange(40) / 12)
        env = np.array([(block[max(0, i - 39):i + 1][::-1] * decay[:min(40, i + 1)]).max() for i in range(len(block))])
        side = np.interp(np.arange(len(duck)), np.arange(len(env)) * 441, 1 - .45 * np.clip(env, 0, 1))[:, None]
        return mix[:self.n], (duck * side * hush * (.4 + .6 * calm))[:self.n, 0]


def sample(name, out: Path):
    """Một tiếng nghe thử, giống hệt tiếng sẽ nghe trong phim."""
    from types import SimpleNamespace
    m = SceneMixer(SimpleNamespace(N=210 if name.startswith("bed_") else 150, nen=None, genre=SimpleNamespace(dub=1)), {})
    from .cues import SOUND
    m.effect(SOUND.get(name, name), 0, 1., 0.)
    x = sum(m.bus.values())[:m.n]
    x = x / (np.abs(x).max() + 1e-9) * .7
    k = np.where(np.abs(x).max(1) > .004)[0]
    sf.write(str(out), x[:k[-1] + 1], SR, subtype="PCM_16")


def scene_audio(scene, voices, wav_path: Path, duck_path: Path):
    mix, duck = SceneMixer(scene, voices).render()
    a = scene.closing[0] * SR // 30 if scene.closing else 0  # đoạn khép tập: chỉ lấy phần sau khi cảnh cuối đã hết
    mix, duck = mix[a:], duck[a:]
    sf.write(str(wav_path), mix.astype(np.float32), SR, subtype="FLOAT")
    np.save(str(duck_path), duck[::441].astype(np.float32))


# ── Nhạc nền bám diễn biến ──────────────────────────────────────────────────
BEAT = {"miss": .45, "punch": .6, "kick": .7, "slash": .75, "final": 1., "gun": .6, "clang": .55, "beam": .9, "boom": .9, "break": .9, "go": .55, "strike": 1., "wake": 1.}
STEP = 441  # đường âm lượng ghi 100 điểm mỗi giây


def cue_sheet(S) -> dict:
    """Mốc đánh nhau và mốc lặng/bùng của cảnh, tính bằng giây trên phim."""
    real = lambda q: round(S.real(q) / 30, 3)
    beats = [(real(t), BEAT[k.split(":")[0]]) for t, k, *_ in [*S.HIT, *S.sfx] if k.split(":")[0] in BEAT]
    for t, k, *_ in S.sfx:
        if k.startswith("skill:"):
            go, end = map(float, k.split(":")[-2:])
            beats += [(real(t + go), BEAT["go"]), (real(t + end), BEAT["strike"])]
    return {"frames": int(S.N), "beats": sorted(beats), "drops": sorted([real(a), real(b), p] for a, b, p in S.drops)}


def _tension(n, beats):
    """Độ căng 0..1: dâng dần 2,5 giây trước mỗi đòn, sau đó dịu xuống từ từ."""
    t, calm = np.arange(n) / 100, np.ones(n)
    for at, w in beats:
        d = t - at
        calm *= 1 - .7 * w * np.where(d < 0, np.clip(1 + d / 2.5, 0, 1) ** 1.5, np.exp(-np.maximum(d, 0) / 2.2))
    return 1 - calm


def _soft(x, seconds):
    """Làm mượt một đường 100 điểm/giây, hai đầu không bị tụt."""
    k = int(seconds * 100) | 1
    w = np.hanning(k + 2)[1:-1]
    return np.convolve(np.pad(x, k // 2, "edge"), w / w.sum(), "valid")


def _peaks(y, count=4):
    """Những chỗ bài nhạc bùng lên mạnh nhất (giây), để ghép đúng vào đòn quyết định."""
    x = np.abs(y).mean(1)
    e = np.sqrt(np.add.reduceat(x ** 2, np.arange(0, len(x), 2205)) / 2205)  # 20 điểm mỗi giây
    if len(e) < 160:
        return [0.]
    c = np.concatenate([[0], np.cumsum(e)])
    i = np.arange(20, len(e) - 80)
    after, before = (c[i + 80] - c[i]) / 80, (c[i] - c[i - 20]) / 20
    jump = np.maximum(0, e[i] - e[i - 1]) + np.maximum(0, e[i + 1] - e[i])
    score, out = after / e.mean() + .5 * (after - before) / e.mean() + .8 * jump / (jump.max() + 1e-9), []
    while len(out) < count and score.max() > 0:
        k = int(score.argmax())
        out.append(i[k] / 20)
        score[max(0, k - 120):k + 120] = 0
    return out


@lru_cache(maxsize=4)
def _track(path, level):
    """Bản nhạc nối vòng được, đã đưa về độ to `level`."""
    y, rate = sf.read(path, dtype="float32", always_2d=True)
    y = np.stack([_resample(y[:, min(c, y.shape[1] - 1)], rate) for c in range(2)], 1).astype(np.float32)
    y *= level / (np.sqrt((y ** 2).mean()) + 1e-9)
    k = min(int(1.5 * SR), len(y) // 3)
    up = np.linspace(0, 1, k, dtype=np.float32)[:, None]
    loop = y[:len(y) - k].copy()
    loop[:k] = loop[:k] * up + y[len(y) - k:] * (1 - up)
    return loop, _peaks(loop)


def _source(p):
    own = p.get("music_file")
    if own and Path(own).is_file():
        return str(own), .08
    cue = p.get("music") or "none"
    path = ASSETS / "music" / f"{cue}.ogg"
    return (str(path), MUSIC_LEVEL.get(cue, .07)) if path.is_file() else None


def _score(parts, total):
    """Nhạc nền cho cả chuỗi cảnh; cảnh liền nhau cùng bài thì nhạc chạy liền."""
    music, used, spans, at = np.zeros((total, 2), np.float32), {}, [], 0
    points = total // STEP + 2
    gain, bright, drops = np.ones(points), np.ones(points), []
    for p in parts:
        n = int(round(p["frames"] / 30 * SR))
        a, b = at // STEP, min(points, (at + n) // STEP + 1)
        cues = p.get("cues") if p.get("music_follow", True) else None
        if cues and (cues["beats"] or cues["drops"]):
            level = _tension(b - a, cues["beats"])
            gain[a:b], bright[a:b] = .8 + .4 * level, np.clip(.6 + .7 * level, 0, 1)
            drops += [(at + int(x * SR), at + int(y * SR), w) for x, y, w in cues["drops"]]
        gain[a:b] *= p.get("music_volume", 1)
        if p.get("closing"):  # hết lời thì nhạc dâng lên một nhịp rồi tắt dần cùng hình
            u = np.linspace(0, 1, b - a)
            gain[a:b] *= np.interp(u, [0, .25, .55, 1], [1, 1.45, 1.3, 0])
        source = _source(p)
        if spans and spans[-1][0] == source:
            spans[-1][2] = at + n
        else:
            spans.append([source, at, at + n])
        at += n
    gain, bright = _soft(gain, .8), _soft(bright, .8)
    for a, b, w in drops:
        i, j = a // STEP, b // STEP
        t = np.arange(points - j) / 100
        gain[j:] *= 1 + .55 * w * np.minimum(1, np.exp(-(t - 1.5) / 1.8))
        bright[j:] = np.maximum(bright[j:], w * np.minimum(1, np.exp(-(t - 3) / 2)))
        hole = np.interp(np.arange(i, j), [i, i + min(30, (j - i) / 2)], [1, 0])  # tắt dần trong 0,3 giây, bùng lại thì tức thì
        gain[i:j] *= hole if w >= .8 else 1 - (1 - hole) * .75
    for source, a, b in spans:
        if source is None:
            continue
        y, peaks = _track(*source)
        end = b + min(SR, total - b)
        cuts = [(a, used.get(source, 0))]  # (từ mẫu nào trên phim, đọc từ đâu trong bài)
        hits = [t for _, t, w in drops if a <= t < end and w >= .8]
        cuts += [(t, int(peaks[k % len(peaks)] * SR)) for k, t in enumerate(hits)]
        out = np.zeros((end - a, 2), np.float32)
        for k, (t, start) in enumerate(cuts):
            stop = cuts[k + 1][0] if k + 1 < len(cuts) else end
            out[t - a:stop - a] = y[(start + np.arange(stop - t)) % len(y)]
            used[source] = (start + stop - t) % len(y)
        at100 = np.arange(a, end) / STEP
        open_ = np.interp(at100, np.arange(points), bright).astype(np.float32)[:, None]
        if open_.min() < .99:  # lúc yên thì nhạc nghe ở xa, càng căng càng rõ
            dull = np.stack([_lp(out[:, c], 1100) for c in range(2)], 1).astype(np.float32)
            out = dull * (1 - open_) + out * open_
        out *= np.interp(at100, np.arange(points), gain).astype(np.float32)[:, None]
        fi, fo = min(int(.5 * SR), len(out) // 3), min(int(1.3 * SR), len(out) // 2)
        out[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)[:, None]
        out[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)[:, None] ** 1.4
        music[a:end] += out
    return music


def episode_audio(parts: list[dict], out: Path):
    """parts theo thứ tự: {wav, duck, frames, cues, music, music_file, music_volume, music_follow}."""
    mixes, ducks = [], []
    for p, after in zip(parts, [*parts[1:], {}]):
        n = int(round(p["frames"] / 30 * SR))
        x, _ = sf.read(p["wav"], dtype="float32", always_2d=True)
        d = np.load(p["duck"])
        x = np.pad(x, ((0, max(0, n - len(x))), (0, 0)))[:n]
        a, b = min(SR // 20, n // 4), min(int(.35 * SR), n // 4)  # tiếng gió, tiếng sóng không bị cắt ngang ở chỗ nối
        if not p.get("closing"):  # đoạn khép tập nối liền tiếng với cảnh cuối
            x[:a] *= np.linspace(0, 1, a, dtype=np.float32)[:, None]
        if p.get("closing"):
            b = min(int(1.4 * SR), n // 2)
        if not after.get("closing"):
            x[n - b:] *= np.linspace(1, 0, b, dtype=np.float32)[:, None]
        mixes.append(x)
        ducks.append(np.interp(np.arange(n), np.arange(len(d)) * 441, d).astype(np.float32))
    mix = np.concatenate(mixes)
    mix += _score(parts, len(mix)) * np.concatenate(ducks)[:, None] ** UNDER
    sf.write(str(out), np.tanh(mix * 1.15) * .95, SR, subtype="FLOAT")


def preview_mix(wav_path: Path, out: Path):
    x, rate = sf.read(str(wav_path), always_2d=True)
    sf.write(str(out), np.tanh(x * 1.15) * .95, rate, subtype="PCM_16")
