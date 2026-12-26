"""
Bài thử phần phổ nhạc: khung tiết tấu, điền cao độ, sửa dấu, câu móc. Không gọi Gemini thật.
Chạy từ thư mục backend: python -m unittest tests.test_sheet
"""
import asyncio
import functools
import logging
import random
import re
import unittest
from unittest import mock

from app.schemas.music import ComposeSheetRequest, MusicStyleSelection, SheetNote, SongSheet
from app.services.music import harmony as hm
from app.services.music import rhythm as rh
from app.services.music import sheet as sh
from app.services.music import sheet_writer as w
from app.services.music.lyrics_writer import GeminiBusy, LyricsError

LYRICS = """[Intro]

[Verse]
Đường về nhà em có hàng cây xanh
Chiều rơi trên vai, gió khẽ qua mành
Anh đứng nơi này
Nghe lòng mình bỗng lung linh những điều chưa nói

[Chorus]
Ở lại đây thêm một phút thôi
Dù ngoài kia mưa đã rơi rồi
Ở lại đây nghe anh hát câu này
Đừng để mùa sau mình phải chia đôi

[Verse]
Cà phê đã nguội tay vẫn còn chờ
Đèn vàng soi nghiêng, bóng ai hững hờ
Em khẽ mỉm cười
Bao ngày mình cứ quanh co giấu điều muốn nói

[Chorus]
Ở lại đây thêm một phút thôi
Dù ngoài kia mưa đã rơi rồi
Ở lại đây nghe anh hát câu này
Đừng để mùa sau mình phải chia đôi

[Outro]"""
logging.disable(logging.INFO)
TABLE = re.compile(r"^(\d+) \| (\S+) \| (\d+) \| ([^|]+) \| ([^|\n]+)", re.M)


class FakeGemini:
    """Nhạc sĩ giả: đọc đúng bảng trong câu lệnh rồi điền nốt. `twist(lần, data, đoạn)` để cố ý làm sai."""

    def __init__(self, twist=None, seed=1, plan=None, obey=True):
        self.twist, self.rng, self.prompts, self.models, self.obey = twist, random.Random(seed), [], [], obey
        self.plan = {"key": "Am", "meter": "4/4", "bpm": 76, "chords": {}, **(plan or {})}

    async def __call__(self, client, keys, prompt, temperature, models=None, check=None, images=None):
        self.models.append(models)
        if "Chưa viết giai điệu" in prompt:
            names = re.findall(r'"([^"]+)": \["Dm"', prompt)
            data = {**self.plan, "chords": {n: ["Am", "F", "C", "E7"] for n in names}}
        else:
            self.prompts.append(prompt)
            data = self.fill(prompt)
            if self.twist:
                data = self.twist(len(self.prompts), data, prompt) or data
        check(data)
        return data, models[1]

    def fill(self, prompt):
        notes = [sh.midi(x) for x in re.search(r"chỉ dùng các nốt này: ([^.]+)\.", prompt)[1].split()]
        aim = re.search(r"trung bình quanh ([A-G][#b]?\d)", prompt)
        mid = min(range(len(notes)), key=lambda k: abs(notes[k] - (sh.midi(aim[1]) if aim else notes[len(notes) // 2 - 1])))
        lines = []
        for block in re.split(r"\n(?=Câu \d+, )", prompt.split("ĐOẠN CẦN ĐIỀN")[1].split("TẦM GIỌNG")[0])[1:]:
            n, peak = int(re.match(r"Câu (\d+)", block)[1]), "CÂU MÓC" in block.split("\n")[0]
            at, items = mid, []
            rows = TABLE.findall(block)
            for i, word, _, _, move in rows:
                move = move.replace("nên ", "")
                step = self.rng.choice((-2, -1, 1, 1, -1, 2))
                if self.obey and move.strip() == "không thấp hơn":
                    step = abs(step)
                elif self.obey and move.strip() == "không cao hơn":
                    step = -abs(step)
                at = max(1, min(len(notes) - 3, at + step + (at < mid - 2) * (move.strip() == "tùy ý") - (at > mid + 2) * (move.strip() == "tùy ý")))
                items.append({"i": int(i), "t": word, "p": sh.spell(notes[at], "C")})
            echo = re.search(r"tiếng 1 đến (\d+) câu (\d+)", block)
            source = next((x["notes"] for x in lines if echo and x["n"] == int(echo[2])), None)
            if peak and not source:
                up = [k for k, r in enumerate(rows) if r[4].strip() != "không cao hơn" and (k + 1 == len(rows) or rows[k + 1][4].strip() != "không thấp hơn")]
                if up:
                    items[up[-1]]["p"] = sh.spell(notes[-2], "C")
            for k, x in enumerate((source or [])[:int(echo[1])] if echo else []):
                items[k]["p"] = x["p"]
            lines.append({"n": n, "notes": items})
        for x in lines:  # câu nhắc lại đứng trước câu móc
            echo = re.search(rf"\nCâu {x['n']}, [^\n]*\nNHẮC LẠI[^\n]*tiếng 1 đến (\d+) câu (\d+)", prompt)
            if echo and int(echo[2]) > x["n"]:
                for k in range(int(echo[1])):
                    x["notes"][k]["p"] = next(y for y in lines if y["n"] == int(echo[2]))["notes"][k]["p"]
        home = re.search(r"đoạn là một trong các nốt ([^,]+),", prompt)
        if home:
            want, last = {sh.midi(x + "4") % 12 for x in home[1].split()}, lines[-1]["notes"][-1]
            last["p"] = sh.spell(min((v for v in notes if v % 12 in want), key=lambda v: abs(v - sh.midi(last["p"]))), "C")
        return {"lines": lines}


def compose(lyrics=LYRICS, fake=None, arc="slow_burn", genre="ballad", seed=3, **more):
    fake = fake or FakeGemini()
    with mock.patch.object(w, "_ask_gemini", fake):
        made = asyncio.run(w.compose(ComposeSheetRequest(
            lyrics=lyrics, style=MusicStyleSelection(genre=genre, arc=arc), title=more.pop("title", "Ở lại đây"), api_key="x", seed=seed, **more)))
    return made, fake


def merged(sheet):
    """Gộp nốt nối: [(lúc vào, độ dài, cao độ, tiếng, dòng, nhạc cụ)]."""
    out, at = [], 0
    for n in sheet.notes:
        if n.t and out:
            out[-1][1] += n.d
        else:
            out.append([at, n.d, n.p, n.w, n.r, n.i])
        at += n.d
    return out


def notes(*items, lyrics="[Verse]\na", key="C", hook=()):
    return SongSheet(key=key, lyrics=lyrics, hook=list(hook), notes=[SheetNote(**x) for x in items])


def slots(*items):
    """(tiếng, cao độ, độ dài, phách mạnh)"""
    out, at = [], 0
    for word, pitch, d, strong in items:
        out.append(rh.Slot(r=1, word=word, at=at, d=d, strong=strong, pickup=False, pitch=sh.midi(pitch)))
        at += d
    return out


class TenFaults(unittest.TestCase):
    """Mỗi lỗi trong KET_QUA_BUOC_1.md một bài thử."""

    def test_1_moi_not_hat_trong_tam_giong(self):
        for seed in range(12):
            made, _ = compose(seed=seed, fake=FakeGemini(seed=seed, obey=seed % 2 == 0), arc=("build", "energetic", "intimate")[seed % 3])
            for n in made.sheet.notes:
                if n.p and not n.i:
                    self.assertTrue(sh.LOW <= sh.midi(n.p) <= sh.HIGH, n)

    def test_1_doi_not_theo_dau_khong_ra_ngoai_tam(self):
        line = slots(("đã", "G4", 4, True), ("về", "A4", 8, True), ("tới", "A4", 4, True))
        sh.bend_tones(line, "C", 67, 69, 9)
        self.assertTrue(all(67 <= x.pitch <= 69 for x in line))

    def test_2_chinh_dau_xong_van_giu_do_chenh(self):
        for arc, (low, high) in w.LIFT.items():
            made, _ = compose(arc=arc)
            if not any("trung bình" in t for t in made.tips):
                self.assertTrue(low - 0.05 <= sh.chorus_lift(made.sheet) <= high + 0.05, (arc, sh.chorus_lift(made.sheet)))

    def test_2_sai_do_chenh_thi_soan_lai(self):
        def low_chorus(n, data, prompt):
            if "đoạn [Chorus]" in prompt and "LẦN TRƯỚC" not in prompt:
                for line in data["lines"]:
                    for x in line["notes"]:
                        x["p"] = "E4"
        made, fake = compose(fake=FakeGemini(low_chorus))
        self.assertTrue(any("Cao độ trung bình của đoạn" in p for p in fake.prompts))
        self.assertGreaterEqual(sh.chorus_lift(made.sheet), 4.5)

    def test_3_be_khong_qua_8_phan_tram(self):
        for seed in range(6):
            asked = []

            def keep(n, data, prompt):
                asked.append((prompt, data))
            made, _ = compose(seed=seed, fake=FakeGemini(keep, seed=seed, obey=False))
            wrote = {}
            for prompt, data in asked:
                section = re.search(r"đoạn \[([^\]]+)\]", prompt)[1] + str("phiên khúc sau" in prompt)
                wrote.setdefault(section, []).append([sh.midi(x["p"]) for line in data["lines"] for x in line["notes"]])
            parts, names = {}, sh._sections(made.sheet)
            for x in merged(made.sheet):
                if x[2] and not x[5]:
                    parts.setdefault(names[x[4]], []).append(sh.midi(x[2]))
            for section, final in zip(wrote, list(parts.values())):
                off = min(sum(a != b for a, b in zip(raw, final)) for raw in wrote[section])
                self.assertLessEqual(off, len(final) * 0.08)

    def test_4_khong_gap_rieng_tung_not(self):
        row = [dict(p=p, d=4, w=x, r=1) for p, x in zip(("A4", "C5", "E5", "A5", "C6", "A6"), "a b c d e f".split())]
        moved = sh.fit_range(notes(*row), keep_key=True)
        steps = lambda s: [sh.midi(b.p) - sh.midi(a.p) for a, b in zip(s.notes, s.notes[1:])]
        self.assertEqual(steps(moved), steps(notes(*row)))

    def test_4_ra_ngoai_tam_thi_tra_lai_khong_tu_va(self):
        def high(n, data, prompt):
            if n == 1:
                data["lines"][0]["notes"][2]["p"] = "A6"
        _, fake = compose(fake=FakeGemini(high))
        self.assertIn("A6 ra ngoài tầm", fake.prompts[1])

    def test_5_cau_moc_tim_tu_loi(self):
        text = LYRICS.split("\n")
        rows = sh.hook_rows(LYRICS, "Ở lại đây")
        self.assertEqual({text[r] for r in rows}, {"Ở lại đây thêm một phút thôi", "Ở lại đây nghe anh hát câu này"})
        rows = sh.hook_rows(LYRICS, "Tên không có trong bài", "Chuyện tình buồn. Câu chốt: đừng để mùa sau mình phải chia đôi")
        self.assertEqual({text[r] for r in rows}, {"Đừng để mùa sau mình phải chia đôi"})
        self.assertEqual({text[r] for r in sh.hook_rows(LYRICS)}, {"Đừng để mùa sau mình phải chia đôi"})
        self.assertEqual(sh.hook_rows("[Verse]\nMột hai ba"), [])

    def test_5_net_cau_moc_dai_1_den_2_o(self):
        made, _ = compose()
        for take in sh.hook(made.sheet)[:1]:
            self.assertIn(take[0][0].r, made.sheet.hook)
            self.assertTrue(16 <= sum(n.d for x in take for n in x) <= 32)

    def test_6_thieu_hoac_thua_tieng_thi_tra_lai(self):
        def short(n, data, prompt):
            if n == 1:
                data["lines"][0]["notes"].pop()
                data["lines"][1]["notes"].append({"i": 99, "t": "la", "p": "A3"})
            if n == 2:
                data["lines"].pop()
        _, fake = compose(fake=FakeGemini(short))
        self.assertIn("Câu 1 phải có đúng 8 mục, bạn viết 7", fake.prompts[1])
        self.assertIn("Câu 2 phải có đúng 8 mục, bạn viết 9", fake.prompts[1])
        self.assertIn("Thiếu cả câu 4", fake.prompts[2])

    def test_6_sai_mai_thi_bao_loi(self):
        with self.assertRaisesRegex(LyricsError, "4 lần"):
            compose(fake=FakeGemini(lambda n, data, prompt: data["lines"][0]["notes"].pop() and None))

    def test_7_doc_ten_giong(self):
        for raw, want in {"C Major": "C", "CM": "C", "Cm": "Cm", "c MINOR": "Cm", "F# Minor": "F#m", "Bb major": "Bb", "Rê": None}.items():
            if want:
                self.assertEqual(sh.clean_key(raw), want)
            else:
                self.assertRaises(sh.SheetError, sh.clean_key, raw)

    def test_8_dem_tieng(self):
        count = lambda x: len(sh.lyric_words(x))
        self.assertEqual(sh.lyric_words("Noel, cacao"), ["No-", "el,", "ca-", "cao"])
        self.assertEqual([count(x) for x in ("radio", "cafe", "baby", "love", "taxi", "Christmas")], [3, 2, 2, 1, 2, 2])
        every = "khuỷu nghiêng giếng quyết gì yêu ngoằn ngoèo xoong quốc giữa thuở huýt khuya ươm ưa uống oan ý ở ạ đường nguyễn hươu".split()
        self.assertEqual([x for x in every if count(x) != 1], [])

    def test_9_khong_nghi_dai_giua_cau(self):
        for seed in range(12):
            genre = ("ballad", "vpop", "bolero", "edm", "rnb", "kids")[seed % 6]
            made, _ = compose(seed=seed, genre=genre, fake=FakeGemini(seed=seed))
            self.check_rests(made.sheet)

    def check_rests(self, sheet):
        rows = {}
        for x in merged(sheet):
            rows.setdefault(x[4], []).append(x)
        for row in rows.values():
            sung = [k for k, x in enumerate(row) if x[2] and not x[5]]
            for a, b in zip(sung, sung[1:]):
                gap = row[b][0] - row[a][0] - row[a][1]
                self.assertTrue(gap <= 2 or row[a][3].endswith(","), row)

    def test_9_ban_chep_tu_anh_cung_khong_nghi_giua_cau(self):
        words = "Chẳng cần quà to".split()
        rows = [dict(r=1, words=["Một", "hai"], melody="C4:8 D4:8 |", part=1),
                dict(r=2, words=words, melody="r:2 G4:2 | C5:4 E5:4 D5:8 |", part=1)]
        sheet = sh.build_sheet(rows, "C", "4/4", 80, "[Verse]\nMột hai\nChẳng cần quà to")
        self.check_rests(sheet)
        self.assertEqual(sum(n.d for n in sheet.notes) % 16, 0)

    def test_10_cau_moc_cao_nhat_hoac_ngan_nhat(self):
        for seed in range(8):
            made, _ = compose(seed=seed, fake=FakeGemini(seed=seed), genre="vpop", arc="energetic")
            if any("Câu móc" in t or "cao nhất" in t for t in made.tips):
                continue
            names, rows = sh._sections(made.sheet), {}
            for x in merged(made.sheet):
                if x[2] and not x[5] and sh._is_chorus(names[x[4]][1]):
                    rows.setdefault(names[x[4]], {}).setdefault(x[4], []).append(x)
            for part in rows.values():
                every = [x for line in part.values() for x in line]
                top, longest = max(sh.midi(x[2]) for x in every), max(x[1] for x in every)
                for r in set(made.sheet.hook) & set(part):
                    self.assertTrue(any(sh.midi(x[2]) == top or x[1] == longest for x in part[r]))

    def test_10_cau_moc_roi_xuong_thap_thi_soan_lai(self):
        def sink(n, data, prompt):
            if "đoạn [Chorus]" in prompt and "LẦN TRƯỚC" not in prompt:
                data["lines"][2]["notes"][-1]["p"] = "E4"
                data["lines"][0]["notes"][0]["p"] = "E4"
        _, fake = compose(fake=FakeGemini(sink))
        self.assertTrue(any("thấp nhất điệp khúc" in p.split("CHƯA ĐẠT")[-1] for p in fake.prompts if "CHƯA ĐẠT" in p))


class NewWay(unittest.TestCase):
    def test_khung_vi_du_cua_nguoi_dung(self):
        found = rh.candidates(6, 1, "4/4", "pop", True)
        self.assertIn(rh.Pattern((2, 2), (), (3, 3, 2)), found)

    def test_moi_so_tieng_deu_co_mau(self):
        for family in rh.PROFILE:
            for meter in rh.UNIT:
                for bpm in (60, 100, 140):
                    for n in (*range(1, 17), 22, 30):
                        bars = rh.line_bars([n], meter, bpm)[0]
                        found = rh.candidates(n, bars, meter, family, rh.PROFILE[family]["fine"] and bpm <= 112)
                        self.assertTrue(found, (family, meter, bpm, n, bars))
                        self.assertTrue(all(len(p.lengths) == n - 1 for p in found))

    def test_khung_du_yeu_cau(self):
        rng = random.Random(4)
        text = "đêm về nhớ mãi người đã đi xa lạnh lẽo buồn ngủ hỏi sóng gió noel".split()
        for t in range(40):
            line = lambda: " ".join(rng.choices(text, k=rng.randint(4, 11)))
            chorus = "[Chorus]\n" + "\n".join(line() for _ in range(4))
            lyrics = "\n\n".join(["[Intro]", "[Verse]\n" + "\n".join(line() for _ in range(4)), chorus,
                                  "[Verse]\n" + "\n".join(line() for _ in range(4)), chorus, "[Outro]"][t % 2:])
            parts = w._parts(w._plan(lyrics), sh.hook_rows(lyrics))
            meter, genre = rng.choice(list(rh.UNIT)), rng.choice(list(rh.FAMILY))
            w._skeleton(parts, meter, rng.choice((66, 90, 128)), genre, rng)
            before = 0
            for part in parts:
                if not part.lines:
                    before = part.end - 16
                    continue
                keys, sizes, sync = [], set(), 0
                for row in part.lines:
                    self.assertEqual([x.word for x in row.slots], row.words)
                    for x in row.slots:
                        self.assertGreaterEqual(x.at, before, (meter, genre, row))
                        self.assertGreater(x.d, 0)
                        before = x.at + x.d
                        sizes.add(x.d)
                        sync += rh.syncopated(x.at, x.d, rh.BEAT[meter])
                    self.assertGreaterEqual(row.slots[-1].d, 2 if row.join else 4)
                    before += 0 if row.join else 2  # chỗ lấy hơi
                    keys.append((row.pattern.lengths, row.pattern.rest))
                if part.name == "Verse":
                    self.assertTrue(all(a != b for a, b in zip(keys, keys[1:])))
                self.assertGreaterEqual(len(sizes), 3, (meter, genre, keys, sizes))
                self.assertGreaterEqual(sync, 1, (meter, genre, keys))

    def test_ban_nhac_du_phach_du_tieng(self):
        for meter in rh.UNIT:
            made, _ = compose(fake=FakeGemini(plan={"meter": meter}), seed=5)
            self.assertTrue(all(sum(x["d"] for x in b) == sh.BAR[meter] for b in sh._bars(made.sheet)))
            words = [x for row in LYRICS.split("\n") if not sh.TAG.fullmatch(row) for x in sh.lyric_words(row)]
            self.assertEqual([n.w for n in made.sheet.notes if n.w], words)
            self.assertEqual([n.c for n in made.sheet.notes if n.c][-1], "Am")
            sh.model_abc(sh.transpose(made.sheet, 3))

    def test_ban_cho_may_hat_viet_dung_kieu_yue2(self):
        def note(p, d, c=None, i=False):
            return SheetNote(p=p, d=d, c=c, i=i)
        sheet = SongSheet(key="C", meter="4/4", bpm=100, lyrics="[Verse]\na", notes=[
            note(None, 3, "Cadd9"), note(None, 5), note(None, 8, "G"),  # lặng vụn: gộp, chỉ tách ở chỗ đổi hợp âm
            note(None, 6), note("C4", 10),  # ô có nốt mà không có hợp âm
            note(None, 16), note(None, 16)])  # hai ô trống không hợp âm: viết gọn
        vocal = sh.model_abc(sheet).split("V: Vocal\n")[1].split("\n")[0]
        self.assertEqual(vocal, '"C"z8"G"z8|z6C8-C2|Z2|')
        made, _ = compose()
        abc = sh.model_abc(made.sheet)
        self.assertNotIn("add9", abc)
        for a, b in re.findall(r"z(\d*)(?=z(\d*))", abc):  # chỉ tách khi không có dấu lặng nào dài đúng chừng đó
            self.assertNotIn(int(a or 1) + int(b or 1), (2, 3, 4, 6, 8, 12, 16))

    def test_khong_dung_model_nhe(self):
        _, fake = compose()
        self.assertTrue(all(models and not any("lite" in m for m in models) for models in fake.models))

    def test_het_luot_thi_bao_khong_ha_model(self):
        async def busy(*a, **k):
            raise GeminiBusy("hết lượt")
        with self.assertRaisesRegex(GeminiBusy, "không tự chuyển sang model nhẹ"):
            compose(fake=busy)

    def test_hop_am_nguoi_dung_giu_dung_tieng(self):
        made, _ = compose("[Verse]\n[Am]Đêm nay [F]gió về trên phố\nNgười [G]đi chưa [Am]thấy quay lại", title="")
        self.assertEqual([(n.w, n.c) for n in made.sheet.notes if n.c], [("Đêm", "Am"), ("gió", "F"), ("đi", "G"), ("thấy", "Am")])

    def test_chi_be_cho_lech_ro(self):
        light = slots(("ba", "G4", 4, True), ("đã", "E4", 2, False), ("xa", "G4", 2, False))
        self.assertEqual(len(sh.bend_tones(light, "C", 55, 79, 9)), 1)  # cặp đầu có phách mạnh
        light = slots(("ba", "G4", 2, False), ("đã", "E4", 2, False), ("xa", "G4", 2, False))
        self.assertEqual(sh.bend_tones(light, "C", 55, 79, 9), [])

    def test_doi_chu_giu_not(self):
        made, _ = compose()
        new = sh.reword(made.sheet, LYRICS.replace("hàng cây xanh", "hàng me xanh"))
        self.assertEqual([(n.p, n.d) for n in new.notes], [(n.p, n.d) for n in made.sheet.notes])
        self.assertRaises(sh.SheetError, sh.reword, made.sheet, LYRICS.replace("cây xanh", "cây rất xanh"))


class Step1C(unittest.TestCase):
    """Năm mục sửa khung của Bước 1C."""

    @property
    def songs(self):
        return self.make_songs()

    @staticmethod
    @functools.lru_cache(maxsize=1)
    def make_songs():
        """40 bài lời ngẫu nhiên, đủ dòng nhạc, nhịp và tốc độ."""
        rng = random.Random(11)
        text = "đêm về nhớ mãi người đã đi xa lạnh lẽo buồn ngủ hỏi sóng gió noel em anh mưa rơi bên hiên".split()
        songs = []
        for t in range(40):
            line = lambda: " ".join(rng.choices(text, k=rng.randint(5, 11)))
            block = lambda: "\n".join(line() for _ in range(4))
            chorus = "[Chorus]\n" + block()
            lyrics = "\n\n".join(["[Intro]", "[Verse]\n" + block(), chorus, "[Verse]\n" + block(), chorus, "[Outro]"][t % 2:])
            parts = w._parts(w._plan(lyrics), sh.hook_rows(lyrics))
            meter = ("4/4", "4/4", "3/4", "6/8", "2/4")[t % 5]
            w._skeleton(parts, meter, rng.choice((66, 90, 106, 128)), rng.choice(list(rh.FAMILY)), rng)
            songs.append((meter, [p for p in parts if p.lines]))
        return songs

    def test_1_ty_le_lay_da(self):
        for meter, parts in self.songs:
            lines = [x for p in parts for x in p.lines]
            share = sum(bool(x.pattern.pickup) for x in lines) / len(lines)
            self.assertTrue(0.4 <= share <= 0.65, (meter, share))
            for x in lines:  # mẫu chọn ra đúng kiểu vào đã định
                self.assertEqual(x.pattern.entry, x.entry)

    def test_1_moi_doan_hai_kieu_vao_hai_cho_ket(self):
        for meter, parts in self.songs:
            for p in parts:
                self.assertGreaterEqual(len({x.pattern.entry for x in p.lines}), 2, (meter, p.name))
                self.assertGreaterEqual(len({x.slots[-1].at % rh.UNIT[meter] for x in p.lines}), 2, (meter, p.name))

    def test_1_co_cho_pha_khuon_hai_o(self):
        for meter, parts in self.songs:
            lines = [x for p in parts for x in p.lines]
            mould = 4 if meter == "3/4" else 2
            self.assertTrue(any(x.join for x in lines) or any(x.bars > mould for x in lines), (meter, [(len(x.words), x.bars) for x in lines]))

    def test_1_hat_lien_hoi_chi_khi_bai_nhanh(self):
        joined = {70: 0, 140: 0}
        for bpm in joined:
            for seed in range(6):
                verse, chorus = "đêm về nhớ mãi người đi\n" * 4, "sóng gió đêm về nhớ mãi\n" * 3 + "người đã đi xa em ơi"
                parts = w._parts(w._plan(f"[Verse]\n{verse}\n[Chorus]\n{chorus}".replace("người đi\nđêm", "người đi\nanh", 1)), [])
                w._skeleton(parts, "6/8", bpm, "ballad", random.Random(seed))
                lines = [x for p in parts for x in p.lines]
                for a, b in zip(lines, lines[1:]):
                    if a.join:
                        joined[bpm] += 1
                        self.assertEqual(a.slots[-1].at + a.slots[-1].d, b.slots[0].at)
        self.assertEqual(joined[70], 0)
        self.assertGreater(joined[140], 0)

    def test_1_phien_khuc_diep_khuc_khac_mat_do(self):
        for _, parts in self.songs:
            verse, chorus = (rh.density(next(p.lines for p in parts if p.name == n)) for n in ("Verse", "Chorus"))
            self.assertGreaterEqual(abs(verse - chorus) / max(verse, chorus), rh.DENSITY_GAP)

    def test_5_phien_khuc_dung_gon(self):
        """Lỗi 1 của Bài 2: phiên khúc câu nào cũng ngân dài ở cuối."""
        for meter, parts in self.songs:
            verses = [p for p in parts if p.name == "Verse"]
            for p in verses:
                long = [x for x in p.lines if not x.join and x.slots[-1].d > max(rh.CRISP)]
                self.assertLessEqual(len(long), 1, (meter, [x.slots[-1].d for x in p.lines]))
            sung = [x.d for p in verses for x in p.slots]
            if meter == "4/4":  # nhịp ba vốn có nốt trắng giữa câu
                self.assertLess(sum(d for d in sung if d >= 8) / sum(sung), 0.12, meter)

    def test_5_khong_hat_lien_qua_lau(self):
        """Lỗi 2 của Bài 2: hát liền quá lâu mới có chỗ thở. Bài chậm thì phải thở giữa câu."""
        rng, words, cuts, natural = random.Random(3), "chiều nay mưa rơi trên con phố anh chờ em nhưng chẳng thấy bóng người qua".split(), 0, 0
        for bpm in (62, 70, 84, 106, 128):
            for _ in range(3):
                line = lambda: " ".join(rng.choices(words, k=rng.randint(6, 11)))
                block = lambda: "\n".join(line() for _ in range(4))
                lyrics = f"[Verse]\n{block()}\n\n[Chorus]\n{block()}"
                parts = w._parts(w._plan(lyrics), sh.hook_rows(lyrics))
                w._skeleton(parts, "4/4", bpm, "ballad", rng)
                slots = [(x, line) for p in parts for line in p.lines for x in line.slots]
                start = slots[0][0].at
                for (a, one), (b, two) in zip(slots, slots[1:] + [(rh.Slot(0, "", 10 ** 6, 1, False, False), None)]):
                    if b.at > a.at + a.d:
                        self.assertLessEqual((a.at + a.d - start) * 15 / bpm, 6.5, (bpm, one.words))
                        start = b.at
                        if one is two:
                            cuts += 1
                            natural += rh._new_thought(one.words, one.slots.index(a))
        self.assertGreater(cuts, 0)
        self.assertGreater(natural / cuts, 0.6)

    def test_5_cho_ngat_y(self):
        self.assertTrue(rh._new_thought("Giờ em sắp đi xa cùng người thương".split(), 4))
        self.assertTrue(rh._new_thought("Người ơi, mưa lạnh".split(), 1))
        for text, k in (("vỡ vụn mong manh", 0), ("anh trách chính mình", 2), ("nhìn người ta cười", 1), ("để rồi thôi", 0), ("mà anh cứ kể", 0)):
            self.assertFalse(rh._new_thought(text.split(), k), text)

    def test_1_cac_lan_diep_khuc_cung_giai_dieu(self):
        for seed in range(4):
            made, _ = compose(seed=seed, fake=FakeGemini(seed=seed), genre=("vpop", "ballad")[seed % 2])
            names, box = sh._sections(made.sheet), {}
            for x in merged(made.sheet):
                if x[2] and not x[5] and sh._is_chorus(names[x[4]][1]):
                    box.setdefault(names[x[4]][0], []).append(x)
            first, second = ([(x[0] - part[0][0], x[2], x[3]) for x in part] for part in box.values())
            self.assertEqual(first, second)

    def test_2_re_tren_la_bay(self):
        """Bài 3 bản 1B: các chữ "mai", "mong", "manh" ngân nốt Rê trên A7."""
        for word, before, d in (("mai", "A4", 4), ("mong", "C4", 4), ("manh", "F4", 6)):
            home = [hm.Note(0, 8, sh.midi("E4"), "a", 1), hm.Note(8, 4, sh.midi(before if before != "F4" else "E4"), "b", 1),
                    hm.Note(12, d, sh.midi("D4"), word, 1)]
            chords = [(0, "A7"), (16, "Dm")]
            self.assertEqual([x[0].word for x in hm.clashes(home, chords, 4)], [word])
            fixed = hm.settle(home, chords, "Dm", "4/4", 32)
            self.assertEqual(hm.clashes(home, fixed, 4), [])
            self.assertEqual(fixed[-1], (16, "Dm"))
            self.assertEqual(fixed[0], (0, "A7sus4"))  # giữ gốc La, chỉ đổi Đô thăng thành Rê

    def test_2_not_cua_hop_am_treo(self):
        names = lambda c: {sh.spell(60 + t, "C")[:-1] for t in sh._chord_tones(c)}
        self.assertEqual(names("A7sus4"), {"A", "D", "E", "G"})
        self.assertEqual(names("Dsus2"), {"D", "E", "A"})
        self.assertEqual(names("Cadd9"), {"C", "D", "E", "G"})
        self.assertEqual(names("Am9"), {"A", "B", "C", "E", "G"})
        self.assertEqual(names("F6"), {"F", "A", "C", "D"})

    def test_2_not_kip_giai_quyet_thi_khong_tinh(self):
        chords = [(0, "A7")]
        note = lambda at, d, p, r=1: hm.Note(at, d, sh.midi(p), "a", r)
        self.assertEqual(hm.clashes([note(0, 4, "D4"), note(4, 4, "C#4")], chords, 4), [])
        self.assertEqual(len(hm.clashes([note(0, 4, "D4"), note(4, 4, "A4")], chords, 4)), 1)      # nhảy đi chỗ khác
        self.assertEqual(len(hm.clashes([note(0, 4, "D4"), note(6, 4, "C#4")], chords, 4)), 1)     # nghỉ rồi mới tới
        self.assertEqual(len(hm.clashes([note(0, 4, "D4"), note(4, 4, "C#4", 2)], chords, 4)), 1)  # sang câu khác
        self.assertEqual(hm.clashes([note(0, 3, "D4"), note(3, 4, "A4")], chords, 4), [])          # nốt lướt
        self.assertEqual(hm.clashes([note(0, 8, "C5")], [(0, "Cmaj7")], 4), [])                    # nốt thuộc hợp âm

    def test_2_doi_hop_am_khong_be_not(self):
        rng, left, total = random.Random(5), 0, 0
        for key in ("Dm", "G", "Am", "Eb"):
            scale = [v for v in range(57, 77) if v % 12 in sh.scale_notes(key)]
            ring = {"Dm": ["Dm", "Gm7", "C", "A7"], "G": ["G", "Em7", "Cmaj7", "D7"], "Am": ["Am", "F", "G", "E7"], "Eb": ["Eb", "Cm", "Ab", "Bb7"]}[key]
            for _ in range(20):
                melody = [hm.Note(k * 4, 4, rng.choice(scale), "a", k // 8) for k in range(64)]
                chords = [(k * 16, ring[k % 4]) for k in range(16)]
                fixed = hm.settle(melody, chords, key, "4/4", 256)
                left += len(hm.clashes(melody, fixed, 4))
                total += len(hm.clashes(melody, chords, 4))
                self.assertEqual([t for t, _ in fixed], sorted({t for t, _ in fixed}))
        self.assertLess(left, total * 0.1)  # giai điệu ngẫu nhiên vẫn gỡ được gần hết

    def test_2_ca_bai_khong_con_not_choi(self):
        for seed in range(6):
            made, _ = compose(seed=seed, fake=FakeGemini(seed=seed), genre=("ballad", "vpop", "bolero")[seed % 3])
            told = sum("chỏi" in t for t in made.tips)
            chords, at, notes = [], 0, []
            for n in made.sheet.notes:
                if n.c:
                    chords.append((at, n.c))
                at += n.d
            notes = [hm.Note(a, d, sh.midi(p), word, r) for a, d, p, word, r, _ in merged(made.sheet) if p]
            self.assertEqual(len({x[0].word or "nhạc dạo" for x in hm.clashes(notes, chords, 4)}) > 0, told > 0)

    def test_2_hop_am_nguoi_dung_dat_thi_giu(self):
        made, fake = compose("[Verse]\n[A7]Đêm nay gió về trên [Dm]phố\nNgười đi chưa [A7]thấy quay [Dm]lại", title="")
        self.assertEqual([n.c for n in made.sheet.notes if n.c], ["A7", "Dm", "A7", "Dm"])

    def test_3_diep_khuc_cuoi_ve_hop_am_chu(self):
        for seed in range(6):
            made, _ = compose(seed=seed, fake=FakeGemini(seed=seed), genre=("ballad", "vpop")[seed % 2])
            self.assertFalse([t for t in made.tips if "hợp âm chủ" in t])
            names, at, now, ends = sh._sections(made.sheet), 0, None, {}
            for n in made.sheet.notes:
                now = n.c or now
                if n.p and not n.i and sh._is_chorus(names[n.r][1]):
                    ends[names[n.r][0]] = (n.p, now)
            pitch, chord = list(ends.values())[-1]
            self.assertEqual(chord, "Am")
            self.assertIn(sh.midi(pitch) % 12, hm.tonic_tones("Am"))

    def test_3_ket_not_ngoai_hop_am_chu_thi_soan_lai(self):
        def wrong(n, data, prompt):
            if "đoạn [Chorus]" in prompt and "LẦN TRƯỚC" not in prompt:
                data["lines"][-1]["notes"][-1]["p"] = "B4"
        _, fake = compose(fake=FakeGemini(wrong))
        self.assertTrue(any("để điệp khúc về được hợp âm chủ" in p for p in fake.prompts))

    def test_3_ket_lung_phai_giai_quyet(self):
        self.assertTrue(hm.leads_on("A7", "Dm", "Dm") and hm.leads_on("A7", "Bbmaj7", "Dm") and hm.leads_on("Dm", "F", "Dm"))
        self.assertFalse(hm.leads_on("A7", "Gm", "Dm"))

    def test_4_chon_cau_nhac_lai_net_moc(self):
        rows = [sh.lyric_words(x) for x in ("Người ơi mưa lạnh quán cũ giờ đây", "Bao nhiêu kỷ niệm cứ thế ùa về", "Đã mãi nhớ ngã")]
        h, o, count = sh.echo_line(rows, [0])
        self.assertEqual((h, o), (0, 1))
        self.assertGreaterEqual(count, 4)
        self.assertIsNone(sh.echo_line([["đã", "về", "đã", "về", "đã"], ["về", "đã", "về", "đã", "về"]], [0]))

    def test_4_cung_net(self):
        self.assertTrue(sh.echoes([60, 64, 65, 67, 64], [60, 64, 65, 67, 64]))
        self.assertTrue(sh.echoes([60, 64, 65, 67, 64], [62, 65, 67, 69, 65]))         # cao hơn một bậc
        self.assertTrue(sh.echoes([60, 64, 65, 67, 64], [60, 64, 60, 67, 64]))         # đổi một nốt
        self.assertFalse(sh.echoes([60, 64, 65, 67, 64], [60, 57, 60, 67, 64]))        # đổi hai nốt là quá với nét 5 tiếng
        self.assertFalse(sh.echoes([60, 64, 65, 67, 64], [67, 64, 62, 60, 64]))

    def test_4_net_moc_vang_hai_lan(self):
        for seed in range(6):
            made, _ = compose(seed=seed, fake=FakeGemini(seed=seed), genre=("ballad", "vpop", "edm")[seed % 3])
            if not any("nét câu móc" in t for t in made.tips):
                self.assertGreaterEqual(len(sh.hook(made.sheet)), 2)

    def test_4_khong_nhac_lai_thi_tra_lai(self):
        def flat(n, data, prompt):
            if "đoạn [Chorus]" in prompt and "LẦN TRƯỚC" not in prompt:
                again = int(re.search(r"Câu (\d+) NHẮC LẠI", prompt)[1])
                for k, x in enumerate(data["lines"][again - 1]["notes"][:8]):
                    x["p"] = ("E4", "A4")[k % 2]
                for x in data["lines"][int(re.search(r"nét của câu (\d+)", prompt)[1]) - 1]["notes"][:8]:
                    x["p"] = "C5"
        _, fake = compose(fake=FakeGemini(flat))
        self.assertTrue(any("chưa nhắc lại nét câu móc" in p for p in fake.prompts))

    def test_4_khong_co_cau_hop_thi_canh_bao(self):
        made, _ = compose("[Verse]\nđi về nhà thôi em\nmưa rơi trên phố dài\n\n[Chorus]\nđã về đã về đã về\nvề đã về đã về đã", title="")
        self.assertTrue(any("chỉ vang một lần" in t for t in made.tips))

    def judge(self, *items):
        """Chấm một câu phiên khúc: (tiếng, cao độ, độ dài, phách mạnh)."""
        line = rh.Line(r=1, words=[x[0] for x in items], text="a", slots=slots(*items))
        part = w.Part(name="Verse", r=0, lines=[line], end=64)
        return w._judge(part, [line], "C", 55, 79, None, (2, 5), [(0, "C")], "4/4", False)[0]

    def test_5_nguoc_dau_nhe_duoc_giu(self):
        """10 cặp tiếng, một cặp ngược dấu ở tiếng lướt: không dời, không trả lại."""
        items = [("ba", "G4", 2, k % 4 == 0) for k in range(8)] + [("đã", "E4", 2, False), ("xa", "E4", 2, False), ("ba", "G4", 4, True)]
        items[7] = ("ba", "G4", 2, False)
        self.assertEqual(self.judge(*items), [])

    def test_5_nguoc_dau_o_not_ngan_thi_tra_lai(self):
        items = [("ba", "G4", 2, False)] * 6 + [("đã", "E4", 8, True), ("ba", "G4", 8, True)]
        self.assertTrue(any("tiếng ngân hoặc phách mạnh" in t for _, t in self.judge(*items)))

    def test_5_qua_15_phan_tram_thi_tra_lai(self):
        items = [("ba", "G4", 2, False), ("đã", "E4", 2, False)] * 4
        self.assertTrue(any("Quá nhiều" in t for _, t in self.judge(*items)))


if __name__ == "__main__":
    unittest.main()
