"""Đoạn tóm tắt tập trước ở đầu mỗi tập, từ tập 2 trở đi, để người dùng khỏi phải tự dặn AI."""
import re

from app.schemas.film import FilmEpisode, FilmProject

# Người dùng ghi rõ trong ý tưởng là không muốn thì thôi
REFUSED = re.compile(r"(?:không|khỏi|đừng|(?<!đừng )(?<!không )bỏ)\s+(?:cần\s+|phải\s+|có\s+|phần\s+|đoạn\s+)*(?:tóm tắt|nhắc lại)", re.I)


def seconds(minutes: float) -> int:
    """Nhiều nhất nửa phút: nhắc cho nhớ rồi vào chuyện ngay, không kể lại cả phim."""
    return int(min(30, max(15, round(minutes * 6 / 5) * 5)))


def too_long(scenes) -> int:
    """Số cảnh chỉ có lời kể ở đầu tập, khi nhiều hơn một cảnh hay hơn bốn câu thì đoạn tóm tắt đang kể lại cả cốt truyện."""
    head = []
    for s in scenes:
        said = [b for b in s.beats if b.type != "wait"]
        if not said or any(b.type != "narrate" for b in said):
            break
        head.append(len(said))
    return len(head) if len(head) > 1 or sum(head) > 4 else 0


def guide(project: FilmProject, episode: FilmEpisode, idea: str, minutes: float) -> str:
    k = next((i for i, e in enumerate(project.episodes) if e.id == episode.id), 0)
    if not any(e.scenes or e.summary.strip() for e in project.episodes[:k]) or episode.source.strip() or REFUSED.search(idea):
        return ""
    long = seconds(minutes)
    words = round(long * 3.3 / 10) * 10
    return f"""MỞ ĐẦU BẰNG TÓM TẮT TẬP TRƯỚC (bắt buộc, tính trong độ dài tập):
- Đúng MỘT cảnh, 3–4 câu Kể, khoảng {long} giây, chừng {words} tiếng, chỉ có lời kể và hình minh hoạ, không có ai nói hay hành động. Dòng Chữ hiện ghi "Tập trước", câu đầu mở bằng "Ở tập trước," để người xem biết ngay đây là phần nhắc lại.
- Chỉ nhắc chuyện của TẬP NGAY TRƯỚC, không kể lại phim từ đầu, không giới thiệu lại nhân vật, thế giới hay mục đích cả chuyến đi. Chuyện của tập xa hơn chỉ được nhắc khi thiếu nó thì không hiểu tập này, và chỉ bằng nửa câu.
- Không thuật lại từng việc theo thứ tự. Chọn đúng ba điều: biến cố lớn nhất; kết cục và cái giá phải trả; điều còn bỏ ngỏ dẫn thẳng vào tập này. Việc nào bỏ đi mà người xem vẫn hiểu tập này thì bỏ.
- Dở (kể lại cốt truyện): "Tiểu An cùng bạn đi khắp nơi tìm cha. Họ vào rừng, gặp cướp, đánh nhau, rồi chạy tới bến sông. Sau đó họ gặp ông lái đò..." Được (nhắc cho nhớ): "Ở tập trước, Tiểu An giành lại được tấm bản đồ, nhưng người bạn thân đã nằm lại bên sông. Trên bản đồ có nét chữ của cha, mới viết đêm qua."
- Chỉ nhắc điều đã thật sự xảy ra, không thêm chuyện mới, không nói trước điều tập này sẽ xảy ra. Không chép lại câu tóm tắt của tập cũ. Sau đoạn này nhân vật không nhắc lại những điều vừa kể.
"""+"\n"
