import type { Background, BeatType, CharacterDraft, EffectStyle, Element, Emotion, FilmBeat, FilmCharacter, FilmForm, FilmScene, MusicCue, Weapon } from "./types";

export const BACKGROUNDS: Record<Background, string> = {
  sunset: "Vịnh đá hoàng hôn",
  dawn: "Bình minh trên vịnh",
  night: "Đêm trăng",
  harbor: "Bến thuyền đêm",
  bamboo: "Rừng trúc",
  snow: "Núi tuyết",
  red: "Trời đỏ máu",
};

/** Độ dài một tập phim, tính bằng phút. */
export const EPISODE_LENGTHS = [
  { value: "1", label: "Khoảng 1 phút" },
  { value: "2", label: "Khoảng 2 phút" },
  { value: "3", label: "Khoảng 3 phút" },
  { value: "5", label: "Khoảng 5 phút" },
];

export const MUSIC: Record<MusicCue, string> = {
  none: "Không nhạc",
  sad: "Buồn",
  tense: "Căng thẳng",
  battle: "Đánh nhau",
  memory: "Hồi ức",
  epic: "Hào hùng",
  hope: "Hy vọng",
};

export const WEAPONS: Record<Weapon, string> = {
  none: "Tay không",
  sword: "Kiếm",
  broken: "Kiếm gãy",
  staff: "Gậy",
  guns: "Hai súng",
};

/** Gợi ý vai trò; người dùng gõ vai khác cũng được. */
export const ROLE_IDEAS = [
  "Nhân vật chính", "Đồng đội", "Phản diện", "Nhân vật phụ", "Sư phụ", "Đệ tử", "Trùm cuối", "Đối thủ", "Người yêu",
  "Người thân", "Kẻ bí ẩn", "Kẻ phản bội", "Tay sai", "Người qua đường",
];
const OLD_ROLES: Record<string, string> = { main: "Nhân vật chính", ally: "Đồng đội", villain: "Phản diện", side: "Nhân vật phụ" };
export const roleName = (role: string) => OLD_ROLES[role] ?? role;

export const ELEMENTS: Record<Element, { label: string; color: string }> = {
  lightning: { label: "Lôi (sấm sét)", color: "#35e0ff" },
  fire: { label: "Hỏa (lửa)", color: "#ff7a1e" },
  wind: { label: "Phong (gió)", color: "#8cf0b4" },
  water: { label: "Thủy (nước)", color: "#3c8cff" },
  earth: { label: "Thổ (đất đá)", color: "#d0964a" },
  ice: { label: "Băng (tuyết)", color: "#96e2ff" },
  poison: { label: "Độc", color: "#7cd63c" },
  light: { label: "Quang (ánh sáng)", color: "#ffd65a" },
  dark: { label: "Ám (bóng tối)", color: "#8a4dff" },
  custom: { label: "Tự tạo", color: "#ffd54a" },
};
/** Kiểu hiệu ứng để chọn khi tự tạo kỹ năng. */
export const EFFECT_STYLES: Record<EffectStyle, string> = {
  lightning: "Tia chớp",
  fire: "Bốc cháy",
  wind: "Vòng xoáy",
  water: "Dòng chảy",
  earth: "Mảnh bay",
};
export const MAX_FORMS = 20;

const shortElement = (e: Element) => ELEMENTS[e].label.split(" (")[0];
export const formName = (f: FilmForm) => f.name.trim() || (f.element === "custom" ? "Kỹ năng riêng" : `Hệ ${shortElement(f.element)}`);

/** Tên hình thái của một người; không rõ id thì là hình thái đầu tiên, giống lúc dựng phim. */
export function formNameOf(c: FilmCharacter | undefined, id: string | null | undefined): string {
  const form = c?.look.forms.find((f) => f.id === id) ?? c?.look.forms[0];
  return form ? formName(form) : "";
}

export function newForm(have: FilmForm[]): FilmForm {
  const element = (Object.keys(ELEMENTS) as Element[]).find((e) => !have.some((f) => f.element === e)) ?? "custom";
  return { id: newId("ht"), name: "", element, style: element === "custom" ? "lightning" : null, color: ELEMENTS[element].color, image: null, icon: null };
}

/** Điền mục có trong file vào nhân vật đang sửa; mục file không nhắc tới giữ nguyên. */
export function fillCharacter(c: FilmCharacter, d: CharacterDraft): FilmCharacter {
  const same = (a: FilmForm, b: FilmForm) => a.element === b.element && a.name.toLowerCase() === b.name.toLowerCase();
  return {
    ...c,
    name: d.name,
    role: d.role || c.role,
    personality: d.personality || c.personality,
    address: d.address || c.address,
    status: d.status || c.status,
    weapon: d.weapon ?? c.weapon,
    look: {
      ...c.look,
      size: d.size || c.look.size,
      forms: [...c.look.forms, ...d.forms.filter((f) => !c.look.forms.some((o) => same(o, f)))].slice(0, MAX_FORMS),
    },
  };
}

/** Mẫu để đưa cho ChatGPT, Gemini… viết hồ sơ nhân vật mà app đọc được ngay. */
export const CHARACTER_PROMPT = `Viết hồ sơ nhân vật cho phim người que của tôi.
Cốt truyện: <dán cốt truyện vào đây>

Trả lời ĐÚNG mẫu dưới đây, mỗi nhân vật một khối, các khối cách nhau một dòng trống.
Giữ nguyên tên mục trước dấu hai chấm, mỗi mục viết trên một dòng (riêng Kỹ năng thì mỗi kỹ năng một dòng), không thêm mục khác.

Tên: (tối đa 60 ký tự)
Vai trò: (vài chữ, ví dụ: Nhân vật chính, Đồng đội, Phản diện, Sư phụ, Trùm cuối)
Giới tính: (Nam / Nữ)
Vóc dáng: (Người lớn / Trẻ em)
Tính cách: (1–2 câu, tối đa 600 ký tự)
Cách xưng hô: (với từng người, tối đa 600 ký tự)
Tình trạng hiện tại: (lúc đầu phim, tối đa 600 ký tự)
Vũ khí: (chọn một: Tay không / Kiếm / Kiếm gãy / Gậy / Hai súng)
Kỹ năng: (mỗi kỹ năng một dòng, theo thứ tự: Hệ - Tên gọi - Kiểu hiệu ứng - Màu. Không có thì ghi Không)
  Hệ: Lôi, Hỏa, Phong, Thủy, Thổ, Băng, Độc, Quang, Ám, hoặc hệ mới do bạn nghĩ ra (Hoa, Máu, Âm Thanh…).
  Tên gọi: tên chiêu nghe hay, hợp tính cách và cốt truyện, tối đa 40 ký tự.
  Kiểu hiệu ứng: chọn một trong Tia chớp / Bốc cháy / Vòng xoáy / Dòng chảy / Mảnh bay.
  Màu: mã màu dạng #rrggbb, mỗi kỹ năng một màu khác nhau.
  Thiết kế 2–5 kỹ năng cho nhân vật chính và phản diện chính, vai phụ thì 0–2.

Ví dụ:

Tên: Tiểu Lôi
Vai trò: Nhân vật chính
Giới tính: Nam
Vóc dáng: Người lớn
Tính cách: Chính trực, lì lợm, thương sư phụ, trọng bạn bè.
Cách xưng hô: Gọi Kiếm Tôn Vô Danh là sư phụ, xưng con. Với Tiểu Hỏa: xưng tôi, gọi cậu.
Tình trạng hiện tại: Khỏe mạnh, đang luyện kiếm trên đảo cùng sư phụ, chưa thức tỉnh.
Vũ khí: Kiếm
Kỹ năng:
Lôi - Lôi Long Trảm - Tia chớp - #35e0ff
Phong - Phong Ảnh Bộ - Vòng xoáy - #8cf0b4
Hoa - Vạn Hoa Kiếm Vũ - Mảnh bay - #ff8ac8
`;

export const EMOTIONS: Record<Emotion, string> = {
  normal: "Bình thường",
  calm: "Điềm tĩnh",
  angry: "Tức giận",
  sad: "Buồn",
  scared: "Sợ hãi",
  surprised: "Ngạc nhiên",
};

export const BEATS: Record<BeatType, { label: string; icon: string }> = {
  say: { label: "Lời thoại", icon: "chat_bubble" },
  narrate: { label: "Người kể chuyện", icon: "auto_stories" },
  enter: { label: "Bước vào", icon: "login" },
  leave: { label: "Rời đi", icon: "logout" },
  fight: { label: "Đánh nhau", icon: "swords" },
  shoot: { label: "Bắn súng", icon: "target" },
  special: { label: "Tung chưởng", icon: "bolt" },
  finish: { label: "Đòn quyết định", icon: "local_fire_department" },
  fall: { label: "Ngã xuống", icon: "arrow_downward" },
  get_up: { label: "Đứng dậy", icon: "arrow_upward" },
  kneel: { label: "Quỳ xuống", icon: "airline_seat_recline_normal" },
  break_weapon: { label: "Gãy kiếm", icon: "content_cut" },
  get_weapon: { label: "Nhận / cất vũ khí", icon: "back_hand" },
  awaken: { label: "Thức tỉnh / đổi hình thái", icon: "flare" },
  calm_down: { label: "Hết thức tỉnh", icon: "nightlight" },
  wait: { label: "Khoảng lặng", icon: "hourglass_empty" },
};

export const NEEDS_TARGET: BeatType[] = ["say", "fight", "shoot", "special", "finish"];
export const NO_ACTOR: BeatType[] = ["narrate", "wait"];

const newId = (prefix: string) => `${prefix}_${crypto.randomUUID().replace(/-/g, "").slice(0, 8)}`;

export function newBeat(type: BeatType, who: string | null, target: string | null): FilmBeat {
  return {
    id: newId("b"), type, text: "", emotion: "normal", side: "left", run: false, shots: 5, length: "short", seconds: 1.2, form: null, take: 0,
    who: NO_ACTOR.includes(type) ? null : who,
    target: NEEDS_TARGET.includes(type) ? target : null,
    weapon: type === "get_weapon" ? "sword" : "none",
    result: type === "shoot" ? "miss" : type === "special" ? "hit" : null,
  };
}

export function newScene(after?: FilmScene): FilmScene {
  return {
    id: newId("c"), title: "", context: "", background: after?.background ?? "sunset",
    background_image: after?.background_image ?? null, rain: after?.rain ?? false, prop: "none", caption: "",
    music: after?.music ?? "tense", beats: [], approved_hash: "",
  };
}

export function newCharacter(voiceId: string, index: number): FilmCharacter {
  const colors = ["#1c2032", "#5a1430", "#1f5a4a", "#6a4a1c", "#3a2f78", "#7a2f1c"];
  return {
    id: newId("nv"), name: "", personality: "", address: "", status: "", role: "", weapon: "none",
    look: {
      mode: "design", size: "adult", color: colors[index % colors.length], hat: false, hair: "none", hair_color: "#dedee6",
      beard: false, scarf: null, head_image: null, body_image: null,
      cape: null, awake_image: null, forms: [], joints: {},
    },
    voice: { voice_id: voiceId, pitch: 0, speed: 1 },
  };
}

/** Câu tả ngắn hành động của một bước, đặt dưới khung tranh. */
export function describeBeat(b: FilmBeat, name: (id: string | null) => string, form = ""): string {
  const a = name(b.who);
  const v = name(b.target);
  switch (b.type) {
    case "say": return b.target ? `${a} nói với ${v}` : `${a} nói`;
    case "narrate": return "Người kể chuyện";
    case "enter": return `${a} ${b.run ? "chạy" : "bước"} vào từ bên ${b.side === "left" ? "trái" : "phải"}`;
    case "leave": return `${a} ${b.run ? "chạy" : "bước"} ra bên ${b.side === "left" ? "trái" : "phải"}`;
    case "fight": return `${a} đánh thắng ${v}${b.length === "long" ? " (trận dài)" : ""}`;
    case "shoot": return b.result === "hit" ? `${a} bắn trúng ${v}` : `${a} bắn ${v}, ${v} tránh được`;
    case "special": return b.result === "block" ? `${a} tung chưởng, ${v} đỡ được` : `${a} tung chưởng đánh ngã ${v}`;
    case "finish": return `${a} ra đòn quyết định hạ ${v}`;
    case "fall": return `${a} ngã xuống`;
    case "get_up": return `${a} đứng dậy`;
    case "kneel": return `${a} quỳ xuống`;
    case "break_weapon": return `Kiếm của ${a} bị gãy`;
    case "get_weapon": return b.weapon === "none" ? `${a} cất vũ khí` : `${a} cầm ${WEAPONS[b.weapon].toLowerCase()}`;
    case "awaken": return form ? `${a} thức tỉnh: ${form}` : `${a} thức tỉnh`;
    case "calm_down": return `${a} trở lại bình thường`;
    case "wait": return `Khoảng lặng ${b.seconds} giây`;
  }
}

export function formatSeconds(s: number): string {
  const n = Math.round(s);
  return `${Math.floor(n / 60)}:${String(n % 60).padStart(2, "0")}`;
}
