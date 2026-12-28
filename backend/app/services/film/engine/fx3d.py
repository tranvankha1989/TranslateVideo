"""Hiệu ứng 3D của chiêu thức.

Ba bước: (1) `export` ghi máy quay, tay, kiếm, chỗ đứng của từng khung hình ra JSON; (2) vỏ Electron chạy ẩn vẽ bằng card hình
thành hai lớp trong suốt, lớp nằm sau người và lớp nằm trước người (mã ở frontend/fx3d/skill.js); (3) `attach` ghép hai lớp đó
vào cảnh lúc vẽ và hắt ánh sáng của chiêu lên người, cây, mặt đất.

Máy không có card hình hay vỏ Electron cũ thì không có lớp nào: `attach` không làm gì và cảnh vẫn dùng hiệu ứng phẳng.
"""
import colorsys
import json
import os
import subprocess
import threading
import time
from pathlib import Path

import cv2
import numpy as np

from . import stage
from .motion import ASSETS, CHEST
from .stage import OX, Ht, W, last

PAGE = ASSETS / "fx3d" / "index.html"
AFTER = 78  # hiệu ứng còn vương lại bao nhiêu khung sau khi trúng đích
QUIET = 90  # giây: card hình im lặng quá lâu là treo
# màu đã chỉnh bằng mắt cho năm hệ chính; chiêu có màu gần đó thì dùng luôn
TUNED = {"lightning": ((53, 224, 255), (.13, .62, 1.)), "fire": ((255, 122, 30), (1., .34, .05)), "wind": ((94, 242, 184), (.12, .95, .55)),
         "ice": ((59, 130, 246), (.16, .5, 1.)), "light": ((255, 214, 51), (1., .66, .12))}


def _tint(form):
    """Màu của chiêu dưới dạng ánh sáng: đậm và rực, vì ánh sáng cộng dồn lên nhau sẽ trắng dần."""
    b, g, r = (k / 255 for k in form["col"])
    near = TUNED.get(form["kind"])
    if near:
        h0, h1 = (colorsys.rgb_to_hsv(*c)[0] for c in ((r, g, b), tuple(k / 255 for k in near[0])))
        if min(abs(h0 - h1), 1 - abs(h0 - h1)) < .05:
            return list(near[1])
    top = max(r, g, b, .01)
    return [round(max(.05, (k / top) ** 1.8), 3) for k in (r, g, b)]


def exe():
    """Lệnh mở vỏ ẩn, None khi máy này không có. Vỏ bản cũ không báo FILM_FX_SHELL nên không bị gọi nhầm."""
    shell = os.environ.get("FILM_FX_SHELL")
    repo = Path(__file__).resolve().parents[5] / "frontend"
    if shell and Path(shell).is_file() and Path(shell).name.lower() != "electron.exe":
        return [shell]
    dev, host = repo / "node_modules" / "electron" / "dist" / "electron.exe", repo / "electron" / "fx_host.cjs"
    return [str(dev), str(host)] if dev.is_file() and host.is_file() else None


def export(S, spell, ffmpeg, out: Path, frames=None) -> dict:
    """Mọi điều bộ vẽ 3D cần biết về một chiêu."""
    a, v, form, c0, c1, c2 = (spell[k] for k in ("a", "v", "form", "c0", "c1", "c2"))
    hill = S.hill or (lambda x: 0.)
    spot = lambda p: [round(float(p[0]), 2), round(float(p[1] + hill(p[0])), 2)]
    shots = []
    for i in range(max(0, S.real(c0) - 2), min(S.N, S.real(c2) + AFTER)):
        if frames is not None and i not in frames:
            continue
        q, w = S.CLK[i], stage.view(S, i)
        hand, tip = a.sword(q)[:2] if last(a.wpn, q) and a.out(q) else (a.at(q)[stage.RH],) * 2
        shots.append({"i": i, "q": float(q), "cx": float(w.cx), "cy": float(w.cy), "z": float(w.z), "dx": float(w.dx), "dy": float(w.dy),
                      "tay": spot(hand), "mui": spot(tip), "nguoi": spot(a.at(q)[CHEST]), "dich": spot(v.at(min(q, c2))[CHEST])})
    d = float(a.f(c0 + 1))
    return {"loai": spell["move"], "he": form["kind"], "mau": _tint(form), "chan": bool(spell["blocked"]), "W": W, "H": Ht, "OY": stage.OY, "c0": c0, "c1": c1, "c2": c2, "d": d,
            "x0": float(a.x(c1)), "X": float(v.x(c1)), "dat": [[x, float(hill(x))] for x in range(-3000, 3001, 25)], "khung": shots,
            "ffmpeg": ffmpeg, "ra": str(out)}


def render(S, ffmpeg, folder: Path, frames=None) -> int:
    """Vẽ lớp 3D cho mọi chiêu của cảnh. Trả về số chiêu vẽ được; hỏng thì thôi, cảnh vẫn dựng bằng hiệu ứng phẳng."""
    cmd = exe() if S.spells else None
    if not cmd or not PAGE.is_file():
        return 0
    files = []
    for n, spell in enumerate(S.spells):
        data = export(S, spell, ffmpeg, folder / f"fx{n}", frames)
        if data["khung"]:
            (folder / f"fx{n}.json").write_text(json.dumps(data), encoding="utf-8")
            files.append(n)
    job = folder / "fx.json"
    job.write_text(json.dumps({"trang": str(PAGE), "cha": os.getpid(), "viec": [str(folder / f"fx{n}.json") for n in files]}), encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "ELECTRON_RUN_AS_NODE"} | {"ELECTRON_DISABLE_SECURITY_WARNINGS": "1"}
    p = subprocess.Popen([*cmd, f"--film-fx={job}"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", env=env,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    beat, over = [time.monotonic()], threading.Event()

    def watch():
        while not over.wait(1):
            if time.monotonic() - beat[0] > QUIET:
                p.kill()

    threading.Thread(target=watch, daemon=True).start()
    good = []
    for line in p.stdout:
        beat[0] = time.monotonic()
        line = line.strip()
        if line.startswith("XONG "):
            good.append(files[int(line.split()[1])])
        elif line:
            print(line if line == "FX" else f"3D: {line}", flush=True)
    p.wait()
    over.set()
    for n in range(len(S.spells)):  # tệp của chiêu hỏng thì bỏ, để các tiến trình vẽ cùng thấy một kết quả
        if n not in good:
            for f in folder.glob(f"fx{n}*"):
                f.unlink(missing_ok=True)
    return len(good)


class _Reel:
    """Đọc lần lượt các khung của một lớp; chỉ mở khi cần tới."""

    def __init__(self, path, ffmpeg):
        self.path, self.ffmpeg, self.p, self.n, self.img = path, ffmpeg, None, -1, None

    def get(self, n):
        if self.p is None or n < self.n:
            self.close()
            self.p = subprocess.Popen([self.ffmpeg, "-loglevel", "error", "-threads", "2", "-i", str(self.path), "-vf", f"select=gte(n\\,{n})", "-fps_mode", "passthrough",
                                       "-f", "rawvideo", "-pix_fmt", "bgra", "-"], stdout=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self.n = n - 1
        while self.n < n:
            raw = self.p.stdout.read(W * Ht * 4)
            if len(raw) < W * Ht * 4:
                raise RuntimeError("Lớp hiệu ứng 3D bị thiếu khung")
            self.img, self.n = np.frombuffer(raw, np.uint8).reshape(Ht, W, 4), self.n + 1
        return self.img

    def close(self):
        if self.p:
            self.p.stdout.close()
            self.p.kill()
            self.p.wait()
            self.p = None


def _lamps(D, k, q, i):
    """Các nguồn sáng của chiêu lúc này: (x, y, z, tầm, sức)."""
    move, d, c0, c1, c2 = D["loai"], D["d"], D["c0"], D["c1"], D["c2"]
    if q < c0:
        return []
    me, foe, tip, X, x0 = k["nguoi"], k["dich"], k["mui"], D["X"], D["x0"] + D["d"] * 90
    shake, s, out = .85 + .15 * np.sin(i * 2.7), q - c1, []
    span = c2 - c1
    go = lambda u, y=170, z=140, far=300, p=1.1: out.append((x0 + (X - x0) * float(np.clip(u, 0, 1)), y, z, far, p * shake))
    if q < c1:
        g = (q - c0) / (c1 - c0)
        g = g * g * (3 - 2 * g)
        hit = 1.9 if move in ("bolt", "sky") and D["he"] == "lightning" and 0 <= q - (c1 - 11) < 5 else 0
        at = tip if move in ("bolt", "sky", "beam") else (me[0], me[1] + 215) if move == "ball" else (me[0] + d * 70, me[1] - 20)
        out.append((*at, 70, 190 + 130 * g, (.75 * g + hit) * shake))
    elif q < c2 + 2:
        if move == "ball":
            u = float(np.clip((s - 4) / (span - 4), 0, 1)) ** 1.5
            out.append((me[0] * (1 - u) + X * u, (me[1] + 190) * (1 - u) + 170 * u + 90 * np.sin(np.pi * u), 110, 330, 1.9 * shake))
        elif move == "tornado":
            go(min(1, s / 26) ** .8, p=.95)
        elif move == "slash":
            for t in (0, 12, 24, 34):
                u = (s - t) / 13
                if 0 <= u < 1.5:
                    go(u, z=100, far=240, p=1.3 * (1 if u < 1 else 3 - 2 * u))
        elif move in ("sky", "rain"):
            out.append((X, 430 if move == "sky" else 320, 130, 430, (.35 + .9 * min(1, s / 40)) * shake))
        elif move == "bind":
            go(s / 14, 90, p=.6 + .5 * min(1, s / 20))
        elif move == "spikes":
            go(s / (span - 5), 90)
        elif move == "wave":
            go(s / span, 200, 170, 360, 1.2)
        elif move == "summon":
            go(s / 22, 260, p=.9)
        elif move in ("drop", "clone", "array"):
            out.append((X, 300, 140, 380, (.4 + .7 * min(1, s / 40)) * shake))
        else:  # bolt, beam
            last_beat = 0 if move == "beam" else min(s - t for t in (0, 14, 28, 41) if s >= t)
            m = max(.45, 1 - last_beat / 12) * shake
            out += [(*tip, 80, 230, 1.05 * m), (foe[0] - d * 50, foe[1], 90, 300, 1.5 * m)]
    if q >= c2:
        out.append((foe[0], foe[1] - 30, 120, 520, 2.4 * (.6 if D["chan"] else 1) * max(0, 1 - (q - c2) / 26) ** 1.6))
    return out


def _cast(f, w, lamps, tint, mask=None):
    """Hắt sáng. Có mặt nạ người thì phồng mặt nạ thành khối tròn để có phía sáng phía tối; không có thì hắt lên nền."""
    if not lamps:
        return f
    s = 4
    X, Y = np.meshgrid((np.arange(0, W, s, np.float32) - OX - w.dx) / w.z + w.cx, w.cy - (np.arange(0, Ht, s, np.float32) - stage.OY - w.dy) / w.z)
    T = np.zeros(X.shape, np.float32)
    if mask is not None:
        m = cv2.resize(mask, (X.shape[1], X.shape[0]), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
        h = sum(cv2.GaussianBlur(m, (0, 0), r) * r for r in (1.5, 3, 6, 11))
        gx, gy = cv2.Sobel(h, 5, 1, 0, scale=.125) * 3.2, -cv2.Sobel(h, 5, 0, 1, scale=.125) * 3.2
        n = np.sqrt(gx * gx + gy * gy + 1)
        nx, ny, nz = -gx / n, -gy / n, 1 / n
    for x, y, z, far, p in lamps:
        dx, dy = x - X, y - Y
        r2 = dx * dx + dy * dy + z * z
        fall = p / (1 + r2 / (far * far)) ** 1.5
        T += (fall * (np.clip((nx * dx + ny * dy + nz * z) / np.sqrt(r2), 0, 1) ** 1.2 * 1.5 + .1 if mask is not None else .55)).astype(np.float32)
    T = cv2.resize(T, (W, Ht), interpolation=cv2.INTER_LINEAR)
    if mask is not None:
        T *= mask.astype(np.float32) / 255
    T = cv2.merge([T * c for c in tint])
    return cv2.add(f, cv2.multiply(cv2.add(f, (62 if mask is not None else 26) / 1.5 * np.ones(4), dtype=cv2.CV_32F), T, scale=1.5), dtype=cv2.CV_8U)


def _lay(f, E):
    """Chồng một lớp 3D: phần đặc che nền như thường, phần phát sáng cộng ánh sáng và toả quầng."""
    if not E.any():
        return f
    b, g, r, a = cv2.split(E)
    rgb, al = cv2.merge([b, g, r]), cv2.merge([a, a, a])
    solid = cv2.multiply(rgb, al, scale=1 / 255)
    shine = cv2.subtract(rgb, solid)  # phần phát sáng, không che nền
    small = [cv2.resize(k, (W // 4, Ht // 4), interpolation=cv2.INTER_AREA).astype(np.float32) for k in (shine, solid)]
    small = cv2.max(small[0] + small[1] * .45 - 60, 0)
    glow = sum(cv2.GaussianBlur(small, (0, 0), k) * n for k, n in ((3, .42), (10, .34), (34, .42)))
    dark = cv2.bitwise_not(cv2.add(cv2.multiply(f, cv2.bitwise_not(al), scale=1 / 255), solid))
    keep = cv2.exp(cv2.add(cv2.resize(glow, (W, Ht)), shine, dtype=cv2.CV_32F) * np.float32(-1.12 / 255))
    return cv2.bitwise_not(cv2.multiply(dark, keep, dtype=cv2.CV_8U))


def attach(S, ffmpeg, folder: Path) -> bool:
    """Gắn các lớp đã vẽ vào cảnh. Phải gọi giống nhau ở mọi tiến trình vẽ của cảnh."""
    used = False
    for n, spell in enumerate(S.spells):
        data, back, front = folder / f"fx{n}.json", folder / f"fx{n}_sau.mkv", folder / f"fx{n}_truoc.mkv"
        if not (data.is_file() and back.is_file() and front.is_file()):
            continue
        D = json.loads(data.read_text(encoding="utf-8"))
        _wire(S, spell, D, _Reel(back, ffmpeg), _Reel(front, ffmpeg))
        used = True
    return used


def _wire(S, spell, D, back, front):
    at = {k["i"]: n for n, k in enumerate(D["khung"])}
    end, c2 = max(at), D["c2"]
    tint = D["mau"][::-1]
    lamps = lambda q, i: _lamps(D, D["khung"][at[i]], q, i)

    def behind(f, fx, w, q, i):
        if i not in at:
            return f
        return _lay(_cast(f, w, lamps(q, i), tint), back.get(at[i]))

    def before(f, fx, w, q, i):
        if i in at:
            lights = lamps(q, i)
            if lights:
                mask = np.zeros((Ht, W, 3), np.uint8)
                for c in S.nv:
                    if last(c.vis, q):
                        stage.man(mask, stage.beside(w, c, q), c, c.at(q), i, q, mono=(255, 255, 255))
                f = _cast(f, w, lights, tint, mask[..., 0])
            if spell.get("middle"):  # linh thú, phân thân, trận: hiện cùng lớp 3D
                f = spell["middle"](f, fx, w, q, i)
            f = _lay(f, front.get(at[i]))
            fx *= .25  # ánh sáng 2D sẵn có nhường cho ánh sáng của chiêu
            if i == end:
                back.close()
                front.close()
        return spell["guard"](f, fx, w, q, i)

    S.mid.append(behind)
    spell["draw"] = before
    # bụi và chớp trắng phẳng đã có bản 3D thay
    S.flash = [k for k in S.flash if k[0] != c2 - 2]
    S.dust = [k for k in S.dust if abs(k[0] - c2) > 3]
    S.dim = [(a, b, .62 if (a, b) == (D["c0"], c2) else k) for a, b, k in S.dim]
