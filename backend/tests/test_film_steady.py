"""Nói chuyện bình thường thì máy ở yên và người đứng yên; vào trận thì lướt tới chứ không chạy bộ."""
import unittest
from pathlib import Path

from app.schemas.film import FilmBeat, FilmCharacter, FilmLook, FilmScene
from app.services.film.engine import camera
from app.services.film.engine.director import FOE, Director


def scene(beats, cast="abx", genre="wuxia"):
    people = [FilmCharacter(id=c, name=c.upper(), weapon="sword", look=FilmLook()).model_dump() for c in cast]
    s = FilmScene(background="river", beats=[FilmBeat(**b) for b in beats])
    d = Director(s.model_dump(), people, {c: "sword" for c in cast} | {"x" + FOE: 1}, {}, {}, Path("."), genre=genre)
    return d.build()


def say(who, target, emotion="calm", text="Đêm nay trăng sáng quá nhỉ."):
    return {"type": "say", "who": who, "target": target, "emotion": emotion, "text": text}


class Steady(unittest.TestCase):
    def test_calm_talk_never_cuts(self):
        S = scene([say("a", "b"), say("b", "a"), say("a", "b"), say("b", "a")], "ab")
        self.assertLessEqual(sum(c[1] == "cat" for c in S.cams), 2)  # mở cảnh và kết cảnh
        self.assertEqual(S.inserts, [])

    def test_close_up_only_with_a_reason(self):
        calm = camera.plan([say("a", "b"), say("b", "a"), say("a", "b")], set())
        self.assertEqual([s.kind for s in calm.values()][1:], ["hold", "hold"])
        hot = camera.plan([say("a", "b"), say("b", "a"), say("a", "b", "angry")], set())
        self.assertEqual(hot[2].kind, "key")

    def test_nobody_walks_while_talking(self):
        S = scene([say("a", "x"), say("b", "x", "angry"), say("a", "x", "scared"), say("x", "b"), say("b", "x", "angry")])
        start = S.nv and max(c.xk[0][0] for c in S.nv)
        for c in S.nv:
            spots = [c.x(q) for q in range(int(start) + 1, int(S.cams[-1][0]), 6)]
            self.assertLess(max(spots) - min(spots), 40, c.id)

    def test_friends_leave_together(self):
        S = scene([say("a", "b"), {"type": "leave", "who": "a"}, {"type": "leave", "who": "b"}], "ab")
        a, b = S.nv
        self.assertEqual(a.vis[-1], b.vis[-1])
        self.assertLess(abs(a.xk[-1][0] - b.xk[-1][0]), 1)
        S = scene([say("a", "x"), {"type": "leave", "who": "a"}, {"type": "leave", "who": "x"}], "ax")
        self.assertNotEqual(S.nv[0].vis[-1], S.nv[1].vis[-1])  # kẻ địch thì không đi chung

    def test_fight_opens_with_gliding(self):
        beats = [{"type": "fight", "who": "a", "target": "x"}]
        self.assertGreater(len(scene(beats, "ax").gh), 1)
        self.assertGreater(len(scene(beats, "ax").gh), len(scene(beats, "ax", "school").gh))


if __name__ == "__main__":
    unittest.main()
