"""Tư thế tung chiêu: mỗi cách ra chiêu có hai bộ dáng riêng, từ lúc tụ lực tới lúc phóng ra. Dáng ghi như bảng DANG trong motion.py."""

SHAPES = {
    # chưởng: dồn khí bên hông rồi đẩy cả hai tay ra; hoặc khoanh một vòng tròn rồi đẩy một chưởng
    "beam_gather": ((-30, 122), -6, 6, (14, -66), (-34, -60), (46, 13, 0), (-70, 5, 0)),
    "beam_push": ((30, 114), 22, 2, (92, -2), (90, -20), (98, 12, 0), (-84, 10, -20)),
    "ring_high": ((-6, 150), -2, 2, (52, 66), (-46, -52), (46, 13, 0), (-42, 5, 0)),
    "ring_low": ((-22, 132), 2, 4, (66, -58), (-56, 48), (50, 13, 0), (-62, 5, 0)),
    "one_palm": ((22, 126), 14, 0, (-72, -34), (97, 4), (86, 12, 0), (-76, 10, -18)),
    # tia: một tay chỉ thẳng lên trời gọi sét rồi vung xuống; hoặc kéo tay ra sau như giương cung rồi điểm tới
    "point_sky": ((-2, 169), -5, -14, (34, -44), (14, 97), (18, 12, 0), (-18, 5, 0)),
    "point_foe": ((16, 142), 12, 2, (-74, 20), (97, 6), (64, 12, 0), (-58, 7, -8)),
    "bow_draw": ((-26, 134), -6, 2, (96, 8), (-44, 6), (52, 13, 0), (-68, 5, 0)),
    "bow_loose": ((24, 124), 16, 2, (-34, -56), (98, 0), (88, 12, 0), (-78, 10, -18)),
    # ném cầu: nâng bằng hai tay quá đầu rồi giáng xuống; hoặc đứng một chân, một tay nâng, một tay ngắm
    "lift_both": ((-10, 158), -14, -16, (36, 88), (-6, 94), (34, 13, 0), (-40, 5, 0)),
    "hurl_both": ((30, 116), 32, 6, (84, -34), (92, -14), (98, 12, 0), (-84, 10, -20)),
    "lift_one": ((-6, 158), -10, -6, (92, 16), (-40, 82), (36, 92, -50), (-6, 5, 0)),
    "hurl_one": ((26, 122), 26, 2, (-64, -44), (94, -22), (92, 12, 0), (-80, 10, -20)),
    # chém: bổ, hất, quét ngang, xoay chuyển qua lại theo từng làn sóng
    "blade_up": ((-14, 152), -10, -2, (22, 82), (-22, 90), (40, 13, 0), (-48, 5, 0)),
    "blade_down": ((26, 116), 28, 4, (54, -72), (78, -58), (94, 12, 0), (-82, 10, -20)),
    "blade_rise": ((8, 150), -6, -6, (-56, -44), (66, 72), (60, 13, 0), (-52, 6, -6)),
    "blade_back": ((-30, 116), 10, -2, (72, -12), (-84, -48), (44, 13, 0), (-76, 5, 0)),
    "blade_across": ((22, 126), 14, 0, (-76, 0), (98, -8), (86, 12, 0), (-76, 10, -18)),
    # gọi trời: một ngón chỉ trời, tay kia bắt quyết; hoặc dang rộng hai tay đón
    "call_one": ((0, 170), -4, -20, (38, -26), (6, 98), (14, 12, 0), (-14, 5, 0)),
    "call_wide": ((-4, 160), -12, -24, (74, 64), (-78, 58), (38, 13, 0), (-38, 5, 0)),
    "command_down": ((20, 128), 22, 10, (-60, 34), (88, -44), (82, 12, 0), (-74, 10, -16)),
    "slam_both": ((14, 112), 36, 12, (74, -62), (66, -70), (72, 12, 0), (-70, 9, -14)),
    # mưa: vẽ một vòng cung qua đầu rồi phẩy xuống; hoặc hai tay lần lượt phất như tung hoa
    "arc_back": ((-18, 146), -8, -10, (30, -36), (-78, 56), (44, 13, 0), (-56, 5, 0)),
    "arc_top": ((-2, 162), -6, -16, (34, -32), (20, 97), (32, 13, 0), (-32, 5, 0)),
    "arc_front": ((14, 142), 12, 6, (-50, -40), (94, 28), (62, 12, 0), (-54, 7, -8)),
    "wings": ((0, 158), 0, -6, (90, 38), (-90, 36), (34, 94, -50), (0, 5, 0)),
    "flick_near": ((12, 146), 10, 2, (-70, 30), (94, 22), (60, 12, 0), (-54, 7, -8)),
    "flick_far": ((12, 146), 6, 2, (94, 24), (-66, 26), (60, 12, 0), (-54, 7, -8)),
    # gai đất: quỳ đập bàn tay xuống đất; hoặc giậm chân rồi hất nắm tay lên
    "palm_high": ((-6, 140), -8, 8, (52, -30), (-24, 90), (44, 13, 0), (-54, 5, 0)),
    "palm_earth": ((8, 68), 50, 6, (-46, 48), (60, -78), (56, 11, 0), (-78, 14, -62)),
    "stomp_up": ((-8, 160), -8, 4, (58, -10), (-34, -20), (46, 104, -20), (-14, 5, 0)),
    "stomp_down": ((10, 104), 20, 10, (58, -66), (14, -78), (70, 11, 0), (-72, 6, 0)),
    "uproot": ((4, 146), -8, -8, (46, 62), (72, 66), (54, 12, 0), (-52, 6, -6)),
    # trói: hai tay cắm xuống như vuốt rồi siết kéo lên; hoặc bắt quyết trước mặt rồi vặn cổ tay
    "claw": ((-14, 108), 26, 2, (72, -58), (44, -70), (62, 13, 0), (-72, 6, 0)),
    "clench": ((-20, 134), -4, 0, (68, 6), (46, -8), (52, 13, 0), (-64, 5, 0)),
    "seal": ((0, 164), 4, 12, (40, -14), (36, -20), (20, 12, 0), (-20, 5, 0)),
    "twist": ((14, 138), 10, 2, (34, -16), (96, -10), (64, 12, 0), (-56, 7, -8)),
    "wring": ((-6, 144), -4, 2, (34, -16), (56, 26), (52, 13, 0), (-52, 5, 0)),
    # lốc: hai tay quay như chong chóng; hoặc dang ngang rồi xúc ngược lên
    "mill_a": ((-4, 146), 2, 0, (30, 88), (-20, -86), (46, 13, 0), (-46, 5, 0)),
    "mill_b": ((4, 140), 8, 2, (-60, -40), (70, 60), (52, 13, 0), (-50, 5, 0)),
    "mill_c": ((6, 136), 10, 2, (84, -30), (-54, 66), (56, 13, 0), (-54, 6, 0)),
    "spread": ((-8, 140), -4, -4, (96, -4), (-96, -2), (56, 13, 0), (-60, 5, 0)),
    "scoop": ((-4, 104), 26, 6, (30, -64), (-10, -88), (62, 13, 0), (-70, 6, 0)),
    "whirl_up": ((10, 152), -10, -12, (-70, -30), (70, 72), (54, 12, 0), (-46, 6, -6)),
    # sóng: hạ thấp vốc nước từ phía sau rồi hất tới; hoặc nâng dần hai tay như thuỷ triều rồi ấn xuống
    "dip_back": ((-34, 100), 18, 0, (-30, -78), (-78, -52), (52, 13, 0), (-86, 6, 0)),
    "surge": ((32, 118), 18, -2, (92, 26), (94, 6), (100, 12, 0), (-84, 10, -20)),
    "tide_low": ((0, 146), 6, 10, (62, -62), (-60, -62), (36, 13, 0), (-36, 5, 0)),
    "tide_high": ((0, 164), -4, -10, (84, 46), (-84, 44), (32, 13, 0), (-32, 5, 0)),
    # triệu hồi: áp bàn tay xuống đất mở cổng; hoặc vung tay vẽ vòng rồi chỉ thẳng ra lệnh
    "vow": ((0, 158), 10, 20, (30, -30), (44, 2), (26, 13, 0), (-26, 5, 0)),
    "unleash": ((18, 134), 14, -4, (-70, 44), (96, 24), (74, 12, 0), (-66, 9, -14)),
    "gate_up": ((-10, 150), -14, -12, (60, 76), (-56, 78), (42, 13, 0), (-48, 5, 0)),
    # vật khổng lồ: hai tay đỡ cả bầu trời rồi kéo sập xuống; hoặc nắm tay giơ cao rồi giật xuống
    "bear_sky": ((-2, 148), -8, -22, (48, 84), (-40, 86), (52, 13, 0), (-52, 5, 0)),
    "fist_high": ((-10, 156), -8, -12, (52, -36), (-4, 96), (44, 13, 0), (-50, 5, 0)),
    "drag_down": ((8, 108), 30, 14, (50, -76), (40, -82), (72, 12, 0), (-68, 8, -8)),
    # phân thân: bắt chéo hai tay kết ấn; hoặc hai ngón tay dựng trước mặt
    "cross_seal": ((0, 156), 4, 8, (34, 2), (42, -8), (34, 13, 0), (-34, 5, 0)),
    "two_fingers": ((0, 168), 0, 4, (-34, -62), (40, 16), (16, 12, 0), (-16, 5, 0)),
    "send_out": ((14, 140), 10, 0, (88, 30), (94, -24), (64, 12, 0), (-58, 7, -8)),
    # trận pháp: vẽ một nét trên không rồi ấn xuống; hoặc xoay hai tay như xoay thái cực rồi khép lại
    "draw_line": ((-6, 156), -2, 0, (36, -44), (82, 60), (36, 13, 0), (-42, 5, 0)),
    "taiji": ((-6, 138), 4, 4, (70, 26), (30, -62), (56, 13, 0), (-58, 5, 0)),
    "seal_down": ((12, 120), 24, 10, (76, -54), (84, -40), (74, 12, 0), (-68, 9, -12)),
    "close_fist": ((-4, 146), 0, 2, (44, -20), (50, 30), (48, 13, 0), (-48, 5, 0)),
    "press_down": ((22, 118), 26, 6, (90, -36), (82, -48), (86, 12, 0), (-76, 10, -18)),
}

# mỗi bộ: (dáng lúc tụ lực kèm phần đã trôi qua của thời gian tụ lực 0..1), (dáng lúc ra chiêu kèm số nhịp tính từ lúc ra chiêu)
CASTS = {
    "beam": ((((("beam_gather", .35),), (("beam_push", 1),))), ((("ring_high", .35), ("ring_low", .75)), (("one_palm", 1),))),
    "bolt": (((("point_sky", .40),), (("point_foe", 1),)), ((("bow_draw", .40),), (("bow_loose", 1),))),
    "ball": (((("lift_both", .40),), (("hurl_both", 3),)), ((("lift_one", .45),), (("hurl_one", 3),))),
    "slash": (((("blade_up", .45),), (("blade_down", 2), ("blade_rise", 13), ("blade_across", 25), ("blade_up", 30), ("blade_down", 36))),
              ((("blade_back", .45),), (("blade_across", 2), ("blade_down", 13), ("blade_rise", 25), ("blade_back", 30), ("blade_across", 36)))),
    "sky": (((("seal", .30), ("call_one", .65)), (("call_one", 26), ("command_down", 35))), ((("tide_low", .25), ("call_wide", .70)), (("call_wide", 26), ("slam_both", 35)))),
    "rain": (((("arc_back", .35), ("arc_top", .75)), (("arc_front", 4), ("arc_top", 15), ("command_down", 22))),
             ((("wings", .45),), (("flick_near", 3), ("flick_far", 14), ("flick_near", 26)))),
    "spikes": (((("palm_high", .45),), (("palm_earth", 0),)), ((("stomp_up", .60),), (("stomp_down", 0), ("stomp_down", 20), ("uproot", 32)))),
    "bind": (((("claw", .45),), (("claw", 12), ("clench", 20))), ((("seal", .40),), (("twist", 2), ("twist", 14), ("wring", 22)))),
    "tornado": (((("mill_a", .25), ("mill_c", .50), ("mill_b", .75)), (("mill_a", 3), ("mill_c", 11), ("mill_b", 19), ("whirl_up", 27))),
                ((("spread", .35), ("scoop", .80)), (("whirl_up", 3),))),
    "summon": (((("vow", .30), ("palm_high", .62), ("vow", .80)), (("palm_earth", 0), ("palm_earth", 14), ("unleash", 22))),
               ((("tide_low", .25), ("gate_up", .70)), (("unleash", 2),))),
    "drop": (((("tide_low", .25), ("bear_sky", .75)), (("bear_sky", 26), ("drag_down", 37))), ((("fist_high", .45),), (("fist_high", 27), ("drag_down", 36)))),
    "clone": (((("cross_seal", .35),), (("cross_seal", 4), ("send_out", 12))), ((("two_fingers", .40),), (("two_fingers", 6), ("send_out", 14)))),
    "array": (((("draw_line", .30), ("mill_b", .55), ("draw_line", .82)), (("seal_down", 2), ("seal_down", 32), ("close_fist", 42))),
              ((("taiji", .30), ("wring", .55), ("taiji", .85)), (("seal_down", 3), ("taiji", 18), ("seal_down", 30), ("close_fist", 42)))),
    "wave": (((("dip_back", .45),), (("surge", 4),)), ((("tide_low", .25), ("tide_high", .75)), (("press_down", 4),))),
}
SNAP = 5  # số nhịp vung từ dáng tụ lực sang dáng ra chiêu


def pick(look, who, form, move):
    """Bộ dáng nào: các chiêu cùng cách ra chiêu của một người lần lượt dùng bộ khác nhau; hai người khác nhau cũng hay khác nhau. Luôn cố định cho mỗi chiêu."""
    same = [m for m in (look.get("forms") or {}).values() if m["move"] == move]
    n = next((k for k, m in enumerate(same) if m is form or m == form), 0)
    return CASTS[move][(n + sum(map(ord, str(who)))) % len(CASTS[move])]


def keys(cast, c0, c1):
    """Chuỗi dáng cho Actor.act, bắt đầu từ c0."""
    gather, loose = cast
    spots = [("guard", 0.)] + [(name, u * (c1 - c0)) for name, u in gather]
    spots.append((gather[-1][0], c1 - c0 + loose[0][1] - SNAP))  # giữ dáng tụ lực tới sát lúc ra chiêu
    spots += [(name, c1 - c0 + at) for name, at in loose]
    return [(name, t - (spots[k - 1][1] if k else 0)) for k, (name, t) in enumerate(spots)]
