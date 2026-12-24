"""Âm thanh của phim: tiếng động + lời thoại từng cảnh, rồi nhạc nền khi ghép cả tập."""
from functools import lru_cache
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, fftconvolve, sosfilt

from .motion import ASSETS

SR = 44100
MUSIC_LEVEL = {"sad": .085, "tense": .075, "battle": .12, "memory": .08, "epic": .115, "hope": .09}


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

    def effect(self, name, t, g, pan):
        vary = lambda x, a=.05: _speed(x, 1 + self.rng.uniform(-a, a))
        put, pick, D = self.put, self.pick, self.S.N / 30
        if name == "gun":
            put("big", vary(pick("gun"), .04), t, .85 * g, pan)
            put("fx", vary(pick("metal")), t + .55, .10, pan)
        elif name in ("rain", "fire", "waves"):
            put("bed", _loop(_sound(name), D, .5), 0, g * (1 if name == "rain" else .8), pan)
        elif name == "wind":
            k = np.arange(int(D * SR)) / SR
            put("bed", _bp(self.noise(D), 180, 900)[:len(k)] * (.5 + .5 * np.sin(k * .8) ** 2), 0, .05 * g)
        elif name == "thunder":
            put("fx", pick("thunder"), t, .55 * g, pan)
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
            put("fx", vary(pick("step"), .08), t, .55 * g, pan)
        elif name == "drum":
            put("big", self._drum(), t, .8 * g)
        elif name == "clang":
            put("big", vary(pick("clash"), .04), t, .6 * g, pan)
        elif name == "slash":
            put("big", _lay((pick("sword"), 1), (pick("swish"), .5)), t, .55 * g, pan)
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
            put("big", _lay((_speed(pick("hit"), .8), 1), (pick("meat"), .7), (_lp(_sound("cannon"), 300), .6)), x, .95, p)
        elif kind == "slash":
            put("big", _lay((pick("sword"), .9), (pick("meat"), .7)), x, .8, p)
        else:
            put("big", _lay((_sound("boom"), .9), (_speed(pick("sword"), .7), .9), (_speed(pick("hit"), .7), 1.)), x, 1.)

    def render(self):
        """Trả về (tiếng cảnh chưa có nhạc, đường nhường tiếng dùng cho nhạc nền)."""
        S = self.S
        real = lambda q: S.real(q) / 30
        duck, hush = np.ones(self.n + SR * 8), np.ones(self.n + SR * 8)
        for t, name, g, pan in S.sfx:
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
        duck, hush = _smooth(duck, .35)[:, None], _smooth(hush, .25)[:, None]
        ir = _lp(self.noise(1.5) * np.exp(-np.arange(int(1.5 * SR)) / SR * 4.2), 4500)
        ir /= np.sqrt((ir ** 2).sum())
        wet = lambda b, g: self.bus[b] + g * np.stack([fftconvolve(self.bus[b][:, c], np.roll(ir, c * 431))[:len(self.bus[b])] for c in (0, 1)], 1)
        mix = self.bus["bed"] * (.2 + .8 * duck) * hush + wet("fx", .10) * (.35 + .65 * duck) + wet("big", .14) * .92 + wet("voice", .03) * 1.75
        loud = np.abs(self.bus["big"]).max(1)
        block = np.maximum.reduceat(loud, np.arange(0, len(loud), 441))
        decay = np.exp(-np.arange(40) / 12)
        env = np.array([(block[max(0, i - 39):i + 1][::-1] * decay[:min(40, i + 1)]).max() for i in range(len(block))])
        side = np.interp(np.arange(len(duck)), np.arange(len(env)) * 441, 1 - .45 * np.clip(env, 0, 1))[:, None]
        return mix[:self.n], (duck * side * hush)[:self.n, 0]


def scene_audio(scene, voices, wav_path: Path, duck_path: Path):
    mix, duck = SceneMixer(scene, voices).render()
    sf.write(str(wav_path), mix.astype(np.float32), SR, subtype="FLOAT")
    np.save(str(duck_path), duck[::441].astype(np.float32))


def episode_audio(parts: list[dict], out: Path):
    """parts: [{wav, duck, music, frames}] theo thứ tự; cảnh liền nhau cùng loại nhạc thì nhạc chạy liền."""
    mixes, ducks, spans, at = [], [], [], 0
    for p in parts:
        n = int(round(p["frames"] / 30 * SR))
        x, _ = sf.read(p["wav"], always_2d=True)
        x = np.pad(x, ((0, max(0, n - len(x))), (0, 0)))[:n]
        d = np.load(p["duck"])
        mixes.append(x)
        ducks.append(np.interp(np.arange(n), np.arange(len(d)) * 441, d))
        cue = p.get("music") or "none"
        if spans and spans[-1][0] == cue:
            spans[-1][2] = at + n
        else:
            spans.append([cue, at, at + n])
        at += n
    mix, duck = np.concatenate(mixes), np.concatenate(ducks)[:, None]
    music, used = np.zeros_like(mix), {}
    for cue, a, b in spans:
        path = ASSETS / "music" / f"{cue}.ogg"
        if cue == "none" or not path.is_file():
            continue
        y, rate = sf.read(str(path), always_2d=True)
        y = np.stack([_resample(y[:, c], rate) for c in range(2)], 1) if y.shape[1] > 1 else np.repeat(_resample(y[:, 0], rate)[:, None], 2, 1)
        need, tail = b - a, min(int(1.0 * SR), len(mix) - b)
        need += tail
        loop = np.stack([_loop(y[:, c], (need + used.get(cue, 0)) / SR + 1, 1.5) for c in range(2)], 1)[used.get(cue, 0):][:need]
        used[cue] = (used.get(cue, 0) + need) % max(1, len(y) - 2 * SR)
        loop = loop / (np.sqrt((loop ** 2).mean()) + 1e-9) * MUSIC_LEVEL.get(cue, .09)
        fi, fo = min(int(.5 * SR), need // 3), min(int(1.3 * SR), need // 2)
        loop[:fi] *= np.linspace(0, 1, fi)[:, None]
        loop[-fo:] *= np.linspace(1, 0, fo)[:, None] ** 1.4
        music[a:a + len(loop)] += loop
    sf.write(str(out), (np.tanh((mix + music * duck) * 1.15) * .95).astype(np.float32), SR, subtype="FLOAT")


def preview_mix(wav_path: Path, out: Path):
    x, rate = sf.read(str(wav_path), always_2d=True)
    sf.write(str(out), np.tanh(x * 1.15) * .95, rate, subtype="PCM_16")
