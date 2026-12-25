"""
Bài thử phần phổ nhạc: khung tiết tấu, điền cao độ, sửa dấu, câu móc. Không gọi Gemini thật.
Chạy từ thư mục backend: python -m unittest tests.test_sheet
"""
import asyncio
import logging
import random
import re
import unittest
from unittest import mock

from app.schemas.music import ComposeSheetRequest, MusicStyleSelection, SheetNote, SongSheet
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
                step = self.rng.choice((-2, -1, 1, 1, -1, 2))
                if self.obey and move.strip() == "không thấp hơn":
                    step = abs(step)
                elif self.obey and move.strip() == "không cao hơn":
                    step = -abs(step)
                at = max(1, min(len(notes) - 3, at + step + (at < mid - 2) * (move.strip() == "tùy ý") - (at > mid + 2) * (move.strip() == "tùy ý")))
                items.append({"i": int(i), "t": word, "p": sh.spell(notes[at], "C")})
            if peak:
                up = [k for k, r in enumerate(rows) if r[4].strip() != "không cao hơn" and (k + 1 == len(rows) or rows[k + 1][4].strip() != "không thấp hơn")]
                if up:
                    items[up[-1]]["p"] = sh.spell(notes[-2], "C")
            lines.append({"n": n, "notes": items})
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
        found = rh.candidates(6, 1, "4/4", "pop", True, random.Random(1))
        self.assertIn(rh.Pattern((2, 2), (), (3, 3, 2)), found)

    def test_moi_so_tieng_deu_co_mau(self):
        for family in rh.PROFILE:
            for meter in rh.UNIT:
                for bpm in (60, 100, 140):
                    for n in (*range(1, 17), 22, 30):
                        bars = rh.line_bars([n], meter, bpm)[0]
                        found = rh.candidates(n, bars, meter, family, rh.PROFILE[family]["fine"] and bpm <= 112, random.Random(n))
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
                    self.assertGreaterEqual(row.slots[-1].d, 4)
                    before += 2  # chỗ lấy hơi
                    keys.append((row.pattern.lengths, row.pattern.rest))
                if part.name == "Verse":
                    self.assertTrue(all(a != b for a, b in zip(keys, keys[1:])))
                self.assertGreaterEqual(len(sizes), 3)
                self.assertGreaterEqual(sync, 1, (meter, genre, keys))
                self.assertGreaterEqual(sum(bool(x.pattern.pickup) for x in part.lines) * 2, len(part.lines))

    def test_ban_nhac_du_phach_du_tieng(self):
        for meter in rh.UNIT:
            made, _ = compose(fake=FakeGemini(plan={"meter": meter}), seed=5)
            self.assertTrue(all(sum(x["d"] for x in b) == sh.BAR[meter] for b in sh._bars(made.sheet)))
            words = [x for row in LYRICS.split("\n") if not sh.TAG.fullmatch(row) for x in sh.lyric_words(row)]
            self.assertEqual([n.w for n in made.sheet.notes if n.w], words)
            self.assertEqual([n.c for n in made.sheet.notes if n.c][-1], "Am")
            sh.model_abc(sh.transpose(made.sheet, 3))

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


if __name__ == "__main__":
    unittest.main()
