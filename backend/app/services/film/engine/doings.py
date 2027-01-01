"""Việc nhỏ nhân vật làm trong cảnh ngoài đánh nhau: để phim luôn có chuyện diễn ra, không chỉ đứng nói."""
import re

# id: (tên hành động trong kịch bản, các cách gọi khác không dấu, giải thích cho AI)
DOINGS = {
    "look": ("Nhìn quanh", "canh giac|quan sat|nghe ngong|dao mat", "ngó trước sau, cảnh giác"),
    "search": ("Xem dấu vết", "cui xem|xem xet|kiem tra|tim dau vet|tim kiem|luc tim|do dau", "bước tới, quỳ xuống xem thứ dưới đất"),
    "tend": ("Băng bó", "chua thuong|chua tri|van cong tri thuong|truyen chan khi|truyen noi luc|bang vet thuong|tri thuong|xem vet thuong|cham soc|boi thuoc", "tới bên target chữa thương: truyện kiếm hiệp, cổ tích thì máy vẽ vận công truyền chân khí từ hai lòng bàn tay, truyện khác hoặc lời thoại có nói băng, thuốc thì băng bó; xong là lành hẳn vết thương thường"),
    "lift": ("Đỡ dậy", "diu day|keo day|do len|diu", "tới đỡ target đang quỳ hay nằm đứng dậy"),
    "ready": ("Thủ thế", "rut kiem|rut vu khi|tuot kiem|vao the", "rút vũ khí, sẵn sàng"),
    "bow": ("Cúi chào", "om quyen|hanh le|cui dau|chao|bai ta|ta on", "ôm quyền cúi chào target"),
    "walk": ("Đi tiếp", "di bo|cung di|buoc di|tien buoc|len duong", "cả nhóm cùng bước đi một đoạn, máy quay đi theo"),
    "shield": ("Che chắn", "chan truoc|dung chan|bao ve|che cho", "bước lên đứng chắn trước target, đối mặt kẻ địch"),
    "touch": ("Vỗ vai", "dat tay len vai|nam tay|an ui|tran an|dong vien", "đặt bàn tay lên vai target"),
    "soak": ("Nhúng tay xuống nước", "ngam tay|nhung tay|rua tay|rua vet thuong|vuc nuoc|cham tay xuong nuoc", "quỳ bên mép nước, nhúng hẳn bàn tay xuống; chỉ dùng ở nơi có suối, sông, bờ nước"),
    "tremble": ("Run sợ", "run|run ray|run so|run lay bay|so hai|co ro|khiep so|lui lai run", "co người lại, lùi nửa bước, tay chân run lẩy bẩy trước kẻ mạnh hay chuyện đáng sợ; câu nói ngay sau cũng còn run"),
    "hide": ("Nấp sau lưng", "tron sau lung|nup sau lung|nup sau|nap sau|tron sau|chay ra sau lung", "rụt lại nấp sau lưng target, ló đầu ra nhìn, người vẫn run"),
    "clench": ("Siết chặt tay", "nam chat tay|siet nam tay|siet tay|nen gian|nghien rang|kim nen", "cúi đầu, hai nắm tay siết lại run lên vì giận hay vì cố nén"),
    "droop": ("Cúi gằm mặt", "that than|guc dau|buong thong tay|buon ba|lang nguoi|cui dau im lang", "vai chùng xuống, hai tay buông, cúi mặt: hối hận, thất vọng, mất mát"),
}
FELT = ("tremble", "hide", "clench", "droop")  # tâm trạng thấy bằng mắt
OFFERED = {k: v for k, v in DOINGS.items() if k != "touch"}  # vỗ vai: tập nào AI cũng dùng, người xem chán; kịch bản cũ có thì vẫn diễn, nhưng không mời dùng nữa
PAIRED = ("tend", "lift", "shield", "touch", "hide")  # phải có người thứ hai
GUIDE = ('- {"type":"act","who","target","doing":"' + "|".join(OFFERED) + '"}  việc nhỏ nhân vật làm cho người xem thấy, xen vào giữa các câu nói: '
         + "; ".join(f"{k} = {v[2]}" for k, v in OFFERED.items()) + f". walk mặc định đi tiếp theo hướng của cả chuyến; chỉ khi quay đầu đi về mới thêm \"way\":\"left\", đi tới lại thì \"way\":\"right\". target chỉ cần cho {', '.join(k for k in PAIRED if k in OFFERED)}, bow.")


def called(text: str):
    """Tên viết trong kịch bản, đã bỏ dấu -> việc nào."""
    return next((k for k, (_, words, _) in DOINGS.items() if re.fullmatch(words, text.strip())), None)
