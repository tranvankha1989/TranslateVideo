"""Nhạc nền: nghe được dưới lời kể, đủ loại nhạc, kịch bản ghi gì thì dùng đúng bài đó."""
import tempfile
import unittest
from pathlib import Path
from typing import get_args

import numpy as np
import soundfile as sf

from app.schemas.film import FilmCharacter, FilmEpisode, FilmProject, Music
from app.services.film import script_form
from app.services.film.engine import mixer

SR = mixer.SR


def loud(x):
    return 20 * np.log10(np.sqrt(np.mean(np.square(x))) + 1e-9)


class FilmMusicTests(unittest.TestCase):
    def test_every_mood_has_a_name_a_level_and_a_track(self):
        moods = set(get_args(Music))
        self.assertEqual(set(script_form.TUNES), moods)
        for mood in moods - {"none"}:
            self.assertIn(mood, mixer.MUSIC_LEVEL)
            self.assertTrue((mixer.ASSETS / "music" / f"{mood}.ogg").is_file(), mood)

    def test_script_words(self):
        p = FilmProject(name="Phim", genre="wuxia", characters=[FilmCharacter(id="a", name="An"), FilmCharacter(id="b", name="Bình")])
        p.episodes.append(FilmEpisode(title="Một"))
        for text, want in {"lãng mạn": "love", "mở đầu": "intro", "nhạc giới thiệu nhân vật": "intro", "tình cảm, dịu dàng": "love", "hy vọng": "hope", "buồn": "sad", "không nhạc": "none"}.items():
            got = script_form.read("\n".join(["TÊN TẬP: X", "", "CẢNH 1: Bờ suối", "Nơi chốn: bờ sông", "Đứng từ trái sang phải: An, Bình", f"Nhạc: {text}", "An (bình thường): Chào huynh."]), p, p.episodes[0])
            self.assertEqual(got["scenes"][0]["music"], want, text)

    def test_music_is_heard_under_steady_narration_but_silence_stays_silent(self):
        frames, n = 360, 12 * SR
        calm = {"frames": frames, "beats": [[11.5, .3]], "drops": []}
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            sf.write(str(d / "x.wav"), np.zeros((n, 2), np.float32), SR, subtype="FLOAT")
            duck = np.full(n // 441 + 1, .2, np.float32)
            duck[800:] = 0  # bốn giây cuối là chỗ lặng hẳn
            np.save(d / "duck.npy", duck)
            for mood in ("intro", "love", "memory", "sad"):
                mixer.episode_audio([{"wav": str(d / "x.wav"), "duck": str(d / "duck.npy"), "frames": frames, "cues": calm, "music": mood}], d / "mix.wav")
                y, _ = sf.read(str(d / "mix.wav"))
                # giọng kể trong phim to khoảng -17: nhạc kém 10 tới 18 là vừa nghe
                self.assertTrue(-36 < loud(y[2 * SR:7 * SR]) < -26, (mood, loud(y[2 * SR:7 * SR])))
                self.assertLess(loud(y[9 * SR:11 * SR]), -80, mood)


if __name__ == "__main__":
    unittest.main()
