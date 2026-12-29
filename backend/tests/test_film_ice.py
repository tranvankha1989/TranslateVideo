"""Hang đóng băng không phải người bị đóng băng; quỳ thú nhận thì quỳ thật. Chạy: python -m tests.test_film_ice"""
from app.services.film import flow
from app.services.film.engine import director

NAMES = {"Lam": "a", "Hỏa": "b", "Mặc": "c"}
CASES = [
    ("Trong hang đá đóng băng, Mặc đứng cuối hang", []),
    ("Mặc đứng bên phải, ngay trước cánh cửa đá bị băng xanh bịt kín", []),
    ("Băng phủ kín vách hang, Hỏa đứng giữa", []),
    ("Hỏa đứng trên mặt hồ đóng băng", []),
    ("Trong hang dưới chân núi đóng băng, Hỏa đứng giữa", []),
    ("Hỏa bị băng khoá chân giữa hang", ["b"]),
    ("Trong hang đá, băng leo kín chân Hỏa", ["b"]),
    ("Lam đứng nhìn Hỏa bị đóng băng", ["b"]),
    ("Lam nhìn băng leo kín chân Hỏa", ["b"]),
    ("Hỏa bị đông cứng bên vách đá", ["b"]),
    ("Hỏa kẹt trong băng, Lam chạy tới", ["b"]),
    ("Hỏa bị đóng băng và Lam đứng cạnh", ["b"]),
    ("Băng bám đầy người Lam", ["a"]),
]


def test_ice():
    for text, want in CASES:
        assert flow.roles(text, NAMES)[1] == want, text


def kneels(line: str, lift: bool) -> bool:
    beats = [{"type": "kneel", "who": "b", "target": "a"}, {"type": "say", "who": "b", "target": "a", "text": line}]
    if lift:
        beats.append({"type": "act", "doing": "lift", "who": "a", "target": "b"})
    out = director._meaning(beats, {}, {"cast": ["a", "b"]}, set())
    return out[0]["type"] == "kneel"


def test_kneel():
    assert kneels("Vì tôi sợ chết.", False)
    assert kneels("Tôi không xứng đi cùng cậu.", True)
    assert not kneels("Hôm nay trời đẹp quá.", False)


if __name__ == "__main__":
    test_ice()
    test_kneel()
    print("OK")
