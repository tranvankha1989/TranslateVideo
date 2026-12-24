"""Dự án mẫu: Tập 1 "Chiếc nón của sư phụ", để người dùng xem cách làm và viết tiếp Tập 2."""
from app.schemas.film import FilmBeat, FilmCharacter, FilmEpisode, FilmLook, FilmProject, FilmScene, FilmVoice

from .store import approval_hash

KHACH, BE, THAY, MA = "nv_kiemkhach", "nv_cau_be", "nv_suphu", "nv_madau"


def _b(kind, who=None, text="", target=None, **more):
    return FilmBeat(type=kind, who=who, target=target, text=text, **more)


def sample_project(male: str) -> FilmProject:
    voice = lambda pitch, speed=1.0: FilmVoice(voice_id=male, pitch=pitch, speed=speed)
    people = [
        FilmCharacter(id=KHACH, name="Kiếm khách", weapon="sword", personality="Nóng nảy, giữ lời, thương sư phụ",
                      address="Xưng ta, gọi kẻ thù là ngươi; với sư phụ xưng con", status="Còn sống, kiếm đã gãy",
                      look=FilmLook(color="#181c32", hat=True, scarf="#c23a3a"), voice=voice(-1)),
        FilmCharacter(id=BE, name="Cậu bé", personality="Kiếm khách lúc nhỏ, ngoan, sợ hãi", address="Xưng con, gọi sư phụ",
                      status="Chỉ có trong hồi ức, là Kiếm khách mười năm trước", look=FilmLook(color="#4a60a0", size="child"), voice=voice(4, 1.05)),
        FilmCharacter(id=THAY, name="Sư phụ", weapon="staff", personality="Hiền, ít nói", address="Xưng ta, gọi học trò là con",
                      status="Bị bắn mười năm trước; Ma Đầu nói vẫn còn sống",
                      look=FilmLook(color="#ced0da", hair="white", hair_color="#f0f0f4", beard=True), voice=voice(-3, .92)),
        FilmCharacter(id=MA, name="Ma Đầu", personality="Tàn nhẫn, giết nhiều người nên không nhớ", address="Xưng ta, gọi người khác là ngươi",
                      status="Còn sống, đã thua Kiếm khách", look=FilmLook(color="#521468", hair="fire"), voice=voice(-4.5, .95)),
    ]
    scenes = [
        FilmScene(title="Đêm chùa cháy", context="Đêm mưa mười năm trước. Chùa cháy, sư phụ đưa cậu bé ra bến thuyền.", background="harbor",
                  rain=True, prop="burning_temple", music="sad", beats=[
                      _b("narrate", text="Mười năm trước, Ma Đầu đốt cháy ngôi chùa của tôi."),
                      _b("say", THAY, "Con phải sống cho tốt. Đừng quay lại.", BE, emotion="sad"),
                      _b("say", BE, "Sư phụ ơi!", THAY, emotion="scared"),
                      _b("enter", MA, side="left"),
                      _b("shoot", MA, target=THAY, shots=1, result="hit"),
                      _b("say", BE, "Không!", THAY, emotion="scared")]),
        FilmScene(title="Gặp lại kẻ thù", context="Kiếm khách tìm được Ma Đầu bên vịnh đá lúc hoàng hôn.", background="sunset",
                  caption="Mười năm sau", music="tense", beats=[
                      _b("say", KHACH, "Ta đã tìm ngươi suốt mười năm.", MA, emotion="angry"),
                      _b("say", MA, "Ngươi là ai?", KHACH),
                      _b("say", KHACH, "Cái nón này, ngươi quên rồi sao?", MA),
                      _b("say", MA, "Ta giết quá nhiều người. Làm sao ta nhớ hết.", KHACH),
                      _b("say", KHACH, "Vậy thì hôm nay ngươi phải nhớ!", MA, emotion="angry")]),
        FilmScene(title="Trận đầu, kiếm gãy", context="Vì tức giận nên Kiếm khách thua, kiếm bị gãy.", background="sunset", music="battle", beats=[
                      _b("fight", KHACH, target=MA),
                      _b("shoot", MA, target=KHACH, shots=6, result="miss"),
                      _b("break_weapon", KHACH),
                      _b("fight", MA, target=KHACH),
                      _b("say", MA, "Kiếm gãy rồi. Ngươi thua rồi.", KHACH)]),
        FilmScene(title="Lời dạy năm xưa", context="Kiếm khách nhớ lại lời sư phụ dạy trong rừng trúc.", background="bamboo", music="memory", beats=[
                      _b("say", THAY, "Con đang tức giận. Càng tức giận, kiếm càng nặng.", BE, emotion="calm"),
                      _b("say", THAY, "Bình tĩnh lại, rồi hãy đánh.", BE, emotion="calm"),
                      _b("say", BE, "Dạ, con nhớ rồi.", THAY)]),
        FilmScene(title="Trận cuối", context="Kiếm khách bình tĩnh lại, dùng thanh kiếm gãy thắng Ma Đầu.", background="sunset", music="epic", beats=[
                      _b("say", KHACH, "Sư phụ, con hiểu rồi.", emotion="calm"),
                      _b("special", MA, target=KHACH, result="block"),
                      _b("fight", KHACH, target=MA, length="long"),
                      _b("finish", KHACH, target=MA)]),
        FilmScene(title="Không giết", context="Kiếm khách tha cho Ma Đầu và biết tin sư phụ còn sống.", background="dawn", music="hope", beats=[
                      _b("kneel", MA),
                      _b("say", MA, "Ta thua rồi. Giết ta đi.", KHACH, emotion="sad"),
                      _b("say", KHACH, "Sư phụ bảo ta phải sống cho tốt.", MA, emotion="calm"),
                      _b("say", KHACH, "Sư phụ không bảo ta giết ngươi.", MA, emotion="calm"),
                      _b("say", MA, "Khoan đã. Sư phụ của ngươi, vẫn còn sống.", KHACH),
                      _b("say", KHACH, "Sư phụ ơi, con nhất định sẽ tìm được người.", emotion="sad")]),
    ]
    for s in scenes:
        s.approved_hash = approval_hash(s)
    first = FilmEpisode(title="Lời hứa", scenes=scenes, idea="Kiếm khách tìm Ma Đầu trả thù cho sư phụ.",
                        summary="Mười năm trước Ma Đầu đốt chùa, sư phụ đưa cậu bé ra bến thuyền rồi trúng đạn. Lớn lên, cậu tìm Ma Đầu "
                                "trả thù. Vì tức giận nên thua, kiếm gãy. Nhớ lời sư phụ, cậu bình tĩnh lại và thắng, nhưng không giết. "
                                "Ma Đầu nói sư phụ vẫn còn sống.")
    return FilmProject(name="Chiếc nón của sư phụ", narrator=voice(0), characters=people, episodes=[first],
                       story="Kiếm khách trẻ đi tìm người thầy bị bắt mười năm trước và học cách buông thù hận.",
                       threads=["Sư phụ đang ở đâu, ai giữ người?", "Vì sao Ma Đầu đốt chùa?", "Kiếm khách cần một thanh kiếm mới"])
