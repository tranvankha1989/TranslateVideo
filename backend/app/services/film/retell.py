"""Đoạn tóm tắt tập trước ở đầu mỗi tập, từ tập 2 trở đi, để người dùng khỏi phải tự dặn AI."""
import re

from app.schemas.film import FilmEpisode, FilmProject

# Người dùng ghi rõ trong ý tưởng là không muốn thì thôi
REFUSED = re.compile(r"(?:không|khỏi|đừng|(?<!đừng )(?<!không )bỏ)\s+(?:cần\s+|phải\s+|có\s+|phần\s+|đoạn\s+)*(?:tóm tắt|nhắc lại)", re.I)


def seconds(minutes: float) -> int:
    """Khoảng 1 phút; tập ngắn thì chỉ chiếm một phần năm tập, ít nhất 15 giây."""
    return int(min(60, max(15, round(minutes * 12 / 5) * 5)))


def guide(project: FilmProject, episode: FilmEpisode, idea: str, minutes: float) -> str:
    k = next((i for i, e in enumerate(project.episodes) if e.id == episode.id), 0)
    if not any(e.scenes or e.summary.strip() for e in project.episodes[:k]) or episode.source.strip() or REFUSED.search(idea):
        return ""
    long = seconds(minutes)
    words = round(long * 3.3 / 10) * 10
    parts = "2–3 cảnh" if long >= 45 else "1 cảnh"
    return f"""MỞ ĐẦU BẰNG TÓM TẮT TẬP TRƯỚC (bắt buộc, tính trong độ dài tập):
- Người kể chuyện nhắc lại chuyện đã qua trong khoảng {long} giây, chừng {words} tiếng, chia {parts} chỉ có lời kể và hình minh hoạ, không có ai nói hay hành động. Người chưa xem tập nào vẫn hiểu.
- Đủ bốn ý: nhân vật chính là ai và đang muốn gì; vì sao ra nông nỗi này; tập ngay trước xảy ra biến cố gì, ai bị thương, ai mất, được gì; điều đang treo lơ lửng. Tập xa hơn chỉ nhắc một hai câu, phần lớn dành cho tập ngay trước.
- Kể thành một câu chuyện liền mạch, câu sau là hậu quả của câu trước, giọng hợp thể loại. Không liệt kê "tập 1, tập 2", không mở bằng "ở tập trước".
- Chỉ kể điều đã thật sự xảy ra ở các tập trước, không thêm chuyện mới, không nói trước điều tập này sẽ xảy ra. Người, nơi mới của tập này chưa được nhắc.
- Câu cuối dừng đúng tại cảnh cuối của tập trước rồi dẫn thẳng vào cảnh diễn ra đầu tiên. Sau đoạn này nhân vật không nhắc lại những điều vừa kể.
"""+"\n"
