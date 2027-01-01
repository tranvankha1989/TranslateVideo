"""Lời tả tiếng Anh cho máy vẽ khi kịch bản không ghi Khung vẽ. Mỗi mục là một khung: (người làm, người kia, điều diễn ra quanh họ, góc máy, chuyển động, giây, tiếng động)."""
import re

SAY = {
    "normal": "talking, mouth open, one hand raised in a natural gesture, relaxed face",
    "calm": "speaking in a low steady voice, mouth slightly open, calm serious eyes, arms relaxed",
    "angry": "shouting, mouth wide open, brows tightly furrowed, one fist clenched in front of the chest",
    "sad": "speaking with difficulty, mouth slightly open, wet downcast eyes, shoulders lowered",
    "scared": "speaking in fear, mouth trembling, eyes wide open, body pulled back, hands raised",
    "surprised": "gasping in surprise, mouth open, eyebrows raised, dry eyes wide open, body leaning back",
}
SALUTE = "right hand closed into a fist, left hand open and flat with straight fingers pointing up, the right knuckles pressed against the left open palm in front of the chest, both elbows out, head slightly bowed"
# Cử chỉ theo việc mà câu nói đang làm, xét từ trên xuống. Không khớp mục nào thì theo cảm xúc (SAY).
GESTURE = (
    (r"suỵt|khẽ thôi|đừng lên tiếng|nói nhỏ", "one finger held upright in front of the lips, shoulders hunched, eyes looking sideways"),
    (r"^(đứng|dừng) lại|dừng tay|không ai được|cấm (bước|vào|lại)|lui (lại|ra)|tránh ra", "legs wide apart, one arm stretched straight out with the open palm raised to stop the other person"),
    (r"(chạy|đi) (mau|ngay|đi)\b|mau (chạy|đi|rời)|nhanh lên", "body turned halfway, one arm swept out to the side urging the other person to go, leaning forward"),
    (r"bước qua xác|(thắng|đánh bại) (được )?(ta|thanh|cây)|tiếp chiêu|xem chiêu|rút (kiếm|đao|vũ khí)|nộp mạng|dám (đấu|đánh)", "chin raised, chest forward, one arm stretched out pointing straight at the opponent, the other hand behind the back"),
    (r"\bxin (phép|các hạ|tiền bối|sư|người|huynh|cô nương|chỉ giáo|cáo từ|nhường|được|thứ lỗi)|bái kiến|đa tạ|cáo từ|thất lễ|đắc tội|thỉnh giáo|chỉ giáo|hân hạnh|tại hạ|nhường đường", SALUTE),
    (r"(ta|con|tôi|đệ|muội|huynh) (xin )?thề|nhất định sẽ", "standing straight, right fist pressed on the own chest, looking straight ahead"),
    (r"nhìn kìa|đằng kia|phía kia|trên kia|ở kia|kìa[!.]", "one arm raised pointing into the distance, body turned toward that direction, head looking there"),
    (r"chẳng lẽ|lẽ nào|ho[áà] ra|hóa ra", "one hand half raised toward the other person, body frozen, eyebrows raised"),
    (r"yên tâm|đừng (lo|sợ)|có ta (đây|ở đây)", "one palm resting on the own chest, head tilted slightly, a gentle nod"),
    (r"không thể(?! (nào|tin))|không được|đừng (đi|làm|tới)|ta (từ chối|không đồng ý|không nhận)", "head turned slightly away, one palm held forward at chest height in refusal"),
)
FACE = {"normal": "mouth open speaking, relaxed face", "calm": "mouth slightly open speaking, calm serious eyes", "angry": "mouth wide open shouting, brows tightly furrowed", "sad": "mouth slightly open, wet downcast eyes",
        "scared": "mouth trembling, eyes wide open", "surprised": "mouth open, eyebrows raised, eyes wide open"}


def speaking(line: str, emotion: str) -> str:
    """Dáng người đang nói: cử chỉ phải hợp với câu nói, vẻ mặt theo cảm xúc."""
    said = " ".join(line.lower().split())
    pose = next((p for rule, p in GESTURE if re.search(rule, said)), "")
    return f"{pose}, {FACE.get(emotion, FACE['normal'])}" if pose else SAY.get(emotion, SAY["normal"])


HEAR = {
    "normal": "listening with the mouth closed, looking at the speaker, arms relaxed",
    "calm": "listening quietly with the mouth closed, attentive eyes, arms relaxed",
    "angry": "tense, mouth pressed shut, brows lowered, looking straight at the speaker",
    "sad": "mouth closed, sorrowful eyes, head slightly lowered",
    "scared": "mouth closed, worried eyes, looking around",
    "surprised": "mouth closed, eyebrows raised, turning toward the speaker",
}
STAND = "standing upright with a natural posture, mouth closed, watching"
POSES = {"down": "lying weakly on the ground, propped up on one elbow, wounded and exhausted", "kneel": "down on one knee, one hand on the ground, exhausted", "ice": "frozen solid inside a block of clear ice, not moving"}

# doing của bước [act]
DOING = {
    "look": "turning the head and looking around carefully, eyes narrowed, one foot stepping forward",
    "search": "crouching down, one hand brushing the ground, examining it closely",
    "tend": "kneeling beside the other person, carefully wrapping a bandage around their arm",
    "lift": "bending down and helping the other person up, one arm around their back",
    "ready": "drawing back into a guarded fighting stance, knees bent, eyes locked forward",
    "bow": "bowing the upper body forward, " + SALUTE,
    "walk": "walking steadily along the path, one leg stepping forward, clothes swaying",
    "shield": "standing in front of the other person with both arms spread wide to protect them",
    "touch": "leaning toward the other person with concern, one hand held out",
    "tremble": "shrinking back half a step in fear, knees bent, both hands pulled up in front of the chest, shoulders hunched, small shake lines around the body, sweat drops on the face",
    "hide": "crouching behind a friend's back, holding on to the friend's sleeve, only half of the face peeking out, wide frightened eyes",
    "clench": "head lowered, both fists clenched tightly at the sides, teeth gritted, holding back anger",
    "droop": "shoulders slumped, arms hanging loose, head hanging low, eyes to the ground",
    "soak": "kneeling at the water edge, dipping one hand into the clear water, ripples spreading",
}
HELPED = {"tend": "sitting on the ground, holding out the wounded arm, mouth closed", "lift": "rising from the ground with effort, leaning on the other person", "shield": "standing right behind, half hidden, worried"}
ITEMS = {"shard": "a glowing crystal shard", "letter": "a folded letter", "scroll": "a paper scroll", "book": "an old book", "medicine": "a small medicine bottle", "token": "a metal token",
         "stone": "a smooth stone", "key": "an old key", "food": "a wrapped bun", "water": "a gourd of water", "coin": "a string of coins", "box": "a small wooden box", "pouch": "a cloth pouch"}
COME = {"sword": "gliding in through the air standing on a flying sword, clothes streaming behind", "sky": "descending from the sky, robes and hair lifted by the wind, toes about to touch the ground",
        "blink": "appearing out of a swirl of glowing light particles, half the body still dissolving in light", "leap": "leaping in lightly through the air, one knee raised, arms spread for balance"}
GO = {"sword": "flying away into the distance standing on a flying sword, seen from behind", "sky": "rising up into the sky, seen from below and behind", "blink": "vanishing into a swirl of glowing light particles, body half dissolved",
      "leap": "leaping away through the air, seen from behind, sleeves spread"}

ELEMENT = {"lightning": "crackling lightning", "fire": "roaring flames", "wind": "whirling wind blades", "water": "surging water", "earth": "rising rock and dust", "ice": "sharp ice crystals", "poison": "toxic mist",
           "light": "radiant light", "dark": "swirling dark energy", "custom": "glowing energy"}
MOVE = {
    "beam": "a thick straight beam of {e} shoots across the frame into the target", "bolt": "long jagged bolts of {e} shoot across the frame into the target", "ball": "a huge sphere of {e} flies across the frame into the target",
    "bind": "pillars of {e} burst out of the ground and lock around the target", "sky": "a giant pillar of {e} crashes down from the sky onto the target", "rain": "a rain of {e} pours down from the sky onto the target",
    "spikes": "a row of sharp spikes of {e} erupts from the ground toward the target", "tornado": "a tall spinning tornado of {e} swallows the target", "wave": "a huge wave of {e} rolls across the ground onto the target",
    "slash": "a giant crescent slash of {e} flies across the frame into the target", "summon": "a gigantic spirit beast made of {e} rises behind the caster and charges at the target", "drop": "a colossal weapon made of {e} falls from the sky onto the target",
    "clone": "several translucent glowing copies of the caster made of {e} attack the target from all sides", "array": "a huge glowing circular formation of {e} spreads over the ground with many blades of light rising from it",
}
HURT = "body folded at the waist, thrown backward, eyes squeezed shut, teeth clenched in pain[, {w} still gripped in the right hand]"
BLOCK = "blocking with {w}[ gripped in the right hand] held upright across the chest, left hand empty, feet sliding back on the ground, teeth clenched"
DODGE = "leaning far to one side to dodge, eyes focused, clothes whipping"
FLASH, DUST = "a bright white impact flash and flying dust between them", "dust and small stones burst from the ground"

# Hiệp ngắn lấy một chùm, trận dài lấy hai chùm; mỗi chùm: lấy đà, ra đòn, trúng.
FIGHT = (
    (("crouched low, weight on the back leg, {w}[ gripped in the right hand] held low beside the right hip[, tip pointing down behind the body], left hand empty in front of the chest, eyes narrowed", "guarded stance, knees bent, {w}[ gripped in the right hand] held upright in front of the chest, eyes locked forward", "", "toàn thân", "in", 1.0, ()),
     ("lunging far forward, front knee bent, right arm fully stretched, {w}[ gripped in the right hand] pointing straight at the opponent, left arm swept back, mouth open shouting", BLOCK, "motion lines, " + DUST, "toàn thân", "rush", .7, (("swoosh", 0),)),
     ("following through after the strike, {w}[ gripped in the right hand] stretched out low to the side, left hand empty, body low", HURT, FLASH, "nửa người", "hit", 1.0, (("*", 0),))),
    (("leaping high in the air, {w}[ gripped in the right hand] raised high above the head, left hand empty, clothes flying up", "looking up in alarm, {w}[ gripped in the right hand] raised in front of the face, stepping back", "", "toàn cảnh", "up", .9, (("cloth", 0),)),
     ("coming down hard, right arm swinging {w} downward with full force, face fierce", "blocking with {w} held level above the head, knees bending under the weight", FLASH + ", the ground cracks", "toàn thân", "hit", .9, (("clang", 0),)),
     ("landed on one knee, {w}[ gripped in the right hand] pointing down at the ground, left palm on the ground, looking back over the shoulder", "staggering backward, one hand on the chest, breathing hard", DUST, "toàn thân", "still", 1.1, (("step", 0),))),
    (("spinning on one foot, {w} drawing a circle at waist height, hair and clothes swirling", DODGE, "curved motion lines", "toàn thân", "left", .8, (("swoosh", 0),)),
     ("pushing forward with the shoulder, face to face with the opponent, {w} pressed against them, teeth clenched", "pushing back with {w}, face to face, brows furrowed", "sparks fly between them", "nửa người", "shake", 1.0, (("clang", 0),)),
     ("kicking straight forward, one leg fully stretched into the opponent, {w}[ gripped in the right hand] held low behind the body", HURT, FLASH, "toàn thân", "hit", 1.0, (("kick", 0),))),
)
ROW = ("Close-up of the face and shoulders", "Medium shot from the waist up", "Full body shot", "Wide shot, small full-body figures inside the large landscape")
CAMERA = {"cận mặt": ROW[0], "nửa người": ROW[1], "toàn thân": ROW[2], "toàn cảnh": ROW[3]}

SIGN = {
    "demon": "a gigantic horned demon shadow with glowing red eyes rising behind the mountains", "army": "a vast ancient army with torn banners marching across the land, seen from far away", "seal": "a huge glowing ancient seal circle floating in the air",
    "village": "peaceful village houses with cooking smoke and tiny villagers far away", "burning": "wooden houses burning at night, black smoke and flying embers", "sect": "a majestic mountain sect with stone stairs and tiled temples in the clouds",
    "dragon": "a colossal dragon coiling through the clouds", "rift": "a jagged glowing crack torn open in the sky", "relic": "an ancient glowing relic floating above a stone altar", "war": "two ancient armies clashing on the battlefield, seen from far away",
    "omen": "a blood-red moon behind black clouds, crows flying",
}
ACT = {
    "heroes": ("standing side by side facing the viewer, determined, clothes blowing in the wind",) * 2, "faceoff": ("standing in a tense fighting stance, staring at the opponent",) * 2,
    "duel": ("lunging forward with an attack, mouth open shouting", "raising both arms to block, clenched teeth"), "spell": ("thrusting one palm forward, glowing energy bursting from the hand", "thrown backward by the blast, eyes squeezed shut"),
    "power": ("standing with fists clenched while glowing energy swirls around the whole body", STAND), "journey": ("walking along the path, seen from behind at an angle",) * 2, "fly": ("flying through the air standing on a flying sword",) * 2,
    "train": ("practising a martial arts move, one leg back, both arms extended",) * 2, "wounded": ("down on one knee, holding the ribs, sweating, exhausted", "kneeling beside, supporting with one arm, worried"),
    "mourn": ("kneeling with the head lowered, tears in the eyes",) * 2, "stand": ("standing still, looking into the distance, clothes swaying in the wind",) * 2,
}
AIR = {"wind": "strong wind", "snow": "falling snow", "leaves": "leaves drifting in the air", "petals": "flower petals drifting in the air", "fog": "thin fog near the ground", "thunder": "dark storm clouds", "embers": "glowing embers in the air",
       "fireflies": "fireflies glowing in the air", "dust": "dust in the air"}
HOUR = {"day": "Clear daytime light.", "dusk": "Late dusk light: warm orange horizon, long shadows.", "night": "Night: deep blue sky, cool moonlight, still easy to see."}
WEAPON = {
    "kiem": "sword", "dao": "broad saber", "thuong": "long spear", "con": "long staff", "amkhi": "throwing blades", "cung": "bow", "phapbao": "glowing magic treasure", "phapsu": "magic staff", "dacbiet": "chain weapon", "khac": "weapon",
}
STYLE = "2D anime cel shading, bold clean black ink outlines, crisp details, correct anatomy with two arms and two hands per person, cinematic composition, no text, no letters, no watermark, no border."
