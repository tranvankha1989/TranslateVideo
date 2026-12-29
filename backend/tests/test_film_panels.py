import json
import tempfile
import unittest
from pathlib import Path

from app.schemas.film import FilmBeat, FilmScene
from app.services.film import store


class Panels(unittest.TestCase):
    def test_a_scene_with_a_missing_picture_is_drawn_again_only_once(self):
        scene = FilmScene(beats=[FilmBeat(type="act", who="aa", doing="bow"), FilmBeat(type="say", who="aa", text="Đa tạ.")])
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.assertFalse(store.pictured(folder, scene))
            (folder / "panels.json").write_text(json.dumps({scene.beats[1].id: {}}), encoding="utf-8")
            self.assertFalse(store.pictured(folder, scene))
            (folder / "du.txt").touch()
            self.assertTrue(store.pictured(folder, scene))
            (folder / "du.txt").unlink()
            (folder / "panels.json").write_text(json.dumps({b.id: {} for b in scene.beats}), encoding="utf-8")
            self.assertTrue(store.pictured(folder, scene))


if __name__ == "__main__":
    unittest.main()
