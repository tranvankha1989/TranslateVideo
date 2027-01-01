import type { Ambient, Act, Air, Angle, Arrival, Background, BeatType, CharacterDraft, Doing, EffectStyle, Element, Emotion, Face, Death, FightMood, FilmBeat, FilmCharacter, FilmForm, FilmScene, Genre, Item, Known, Move, Mural, MusicCue, Obstacle, SceneInto, Sign, Sound, Weapon, FilmPet, PetSkill, FilmOverview } from "./types";

export const BACKGROUNDS: Record<Background, string> = {
  sunset: "Vịnh đá hoàng hôn",
  dawn: "Bình minh trên vịnh",
  night: "Đêm trăng",
  harbor: "Bến thuyền đêm",
  bamboo: "Rừng trúc",
  snow: "Núi tuyết",
  red: "Trời đỏ máu",
  abyss: "Ma vực dung nham",
  ruins: "Chiến trường tàn",
  storm: "Giông bão",
  forest: "Rừng già",
  village: "Làng quê",
  street: "Phố cổ",
  camp: "Doanh trại",
  hall: "Đại điện",
  cave: "Hang động",
  peak: "Đỉnh núi trên mây",
  river: "Bờ suối, thác nước",
  desert: "Sa mạc",
};
/** Thứ tự các hình trong assets/film/noichon.webp (5 cột). */
export const PLACE_ORDER = Object.keys(BACKGROUNDS) as Background[];

export const MURALS: Record<Mural, string> = {
  village: "Làng quê yên bình", burning: "Làng cháy, dân chạy loạn", sect: "Tông môn trên đỉnh núi", army: "Đoàn quân giáo mác", war: "Hai đạo quân lao vào nhau",
  demon: "Bóng ma vương khổng lồ", dragon: "Rồng bay ngang trời", rift: "Trời đất nứt toác", seal: "Trận pháp phong ấn", relic: "Thần binh trong hào quang", omen: "Sao băng, điềm báo",
};
/** Cảnh nhân vật diễn: tên, nhãn người thứ nhất, nhãn người thứ hai (không có thì chỉ một người). */
export const ACTS: Record<Act, [string, string, string?]> = {
  heroes: ["Các chiến binh đứng thành hàng", "Người thứ nhất", "Người thứ hai"],
  faceoff: ["Hai người đối mặt", "Bên này", "Bên kia"],
  duel: ["Giao đấu", "Người thắng", "Người thua"],
  spell: ["Tung chiêu", "Người tung chiêu", "Người trúng chiêu"],
  power: ["Bừng sức mạnh", "Nhân vật"],
  journey: ["Lên đường", "Người đi trước", "Người đi cùng"],
  fly: ["Ngự kiếm trên không", "Nhân vật"],
  train: ["Khổ luyện", "Nhân vật"],
  wounded: ["Trọng thương", "Nhân vật"],
  mourn: ["Quỳ trước mộ", "Nhân vật"],
  stand: ["Đứng nhìn xa xăm", "Nhân vật", "Người đứng cạnh"],
};
export const isAct = (s: Sign | null): s is Act => !!s && s in ACTS;
export const MAX_PICS = 4;
export const ARRIVALS: Record<Arrival, { come: string; go: string }> = {
  sword: { come: "Ngự kiếm bay tới", go: "Ngự kiếm bay đi" },
  sky: { come: "Từ trời lao xuống", go: "Phóng lên trời" },
  blink: { come: "Hoá khói hiện ra", go: "Hoá khói biến mất" },
  leap: { come: "Khinh công đáp xuống", go: "Khinh công nhảy đi" },
};

/** Thể loại quyết định màu phim, nhịp máy quay, có máu hay không và cách AI viết. */
export const GENRES: Record<Genre, { label: string; hint: string }> = {
  wuxia: { label: "Kiếm hiệp, tiên hiệp", hint: "Màu đậm, có máu, nhạc dồn theo trận đánh" },
  action: { label: "Hành động", hint: "Nhịp nhanh, máy quay sát, có máu" },
  horror: { label: "Kinh dị", hint: "Màu lạnh và tối, tiếng ù rờn rợn, ít cho thấy kẻ ác" },
  comedy: { label: "Hài", hint: "Màu tươi, không có máu, ngã thì sao xoay trên đầu" },
  drama: { label: "Tình cảm, đời thường", hint: "Màu ấm, nhịp chậm, nhiều khoảng lặng" },
  detective: { label: "Trinh thám", hint: "Màu trầm, giấu manh mối, giữ căng thẳng" },
  scifi: { label: "Khoa học viễn tưởng", hint: "Màu xanh lạnh, khung hình rộng" },
  fairy: { label: "Cổ tích, thiếu nhi", hint: "Màu tươi sáng, không có máu" },
};

/** Độ dài một tập phim, tính bằng phút. */
export const EPISODE_LENGTHS = [
  { value: "1", label: "Khoảng 1 phút" },
  { value: "2", label: "Khoảng 2 phút" },
  { value: "3", label: "Khoảng 3 phút" },
  { value: "5", label: "Khoảng 5 phút" },
  { value: "8", label: "Khoảng 8 phút" },
  { value: "10", label: "Khoảng 10 phút" },
];
export const DEFAULT_MINUTES = 5;
/** Độ dài đang chọn không có sẵn trong danh sách thì thêm vào cuối. */
export const lengthOptions = (value: string) =>
  EPISODE_LENGTHS.some((o) => o.value === value) ? EPISODE_LENGTHS : [...EPISODE_LENGTHS, { value, label: `Khoảng ${value.replace(".", ",")} phút` }];

/** Không khí của cảnh; mưa và chùa cháy lưu riêng như bản cũ. */
export const AIR: Record<Air | "rain" | "temple", { label: string; icon: string }> = {
  wind: { label: "Gió thổi", icon: "air" },
  rain: { label: "Mưa", icon: "rainy" },
  thunder: { label: "Sấm chớp", icon: "thunderstorm" },
  snow: { label: "Tuyết rơi", icon: "ac_unit" },
  fog: { label: "Sương mù", icon: "foggy" },
  leaves: { label: "Lá bay", icon: "eco" },
  petals: { label: "Cánh hoa rơi", icon: "local_florist" },
  dust: { label: "Bụi cát", icon: "grain" },
  embers: { label: "Tàn lửa bay", icon: "whatshot" },
  fireflies: { label: "Đom đóm", icon: "flare" },
  temple: { label: "Ngôi chùa cháy", icon: "temple_buddhist" },
};
export type AirKey = keyof typeof AIR;
export const AIR_KEYS = Object.keys(AIR) as AirKey[];
export const airOf = (s: FilmScene): AirKey[] =>
  AIR_KEYS.filter((k) => (k === "rain" ? s.rain : k === "temple" ? s.prop === "burning_temple" : s.air.includes(k)));
export const withAir = (keys: AirKey[]): Partial<FilmScene> => ({
  rain: keys.includes("rain"),
  prop: keys.includes("temple") ? "burning_temple" : "none",
  air: keys.filter((k): k is Air => k !== "rain" && k !== "temple"),
});

export const MUSIC: Record<MusicCue, string> = {
  none: "Không nhạc",
  sad: "Buồn",
  tense: "Căng thẳng",
  battle: "Đánh nhau",
  memory: "Hồi ức",
  epic: "Hào hùng",
  hope: "Hy vọng",
  love: "Lãng mạn",
  intro: "Mở đầu, giới thiệu",
};

export const WEAPON_GROUPS: [string, string][] = [["kiem", "Kiếm"], ["dao", "Đao"], ["thuong", "Thương, kích"], ["con", "Côn, gậy"], ["amkhi", "Ám khí"], ["dacbiet", "Vũ khí đặc biệt"], ["cung", "Cung nỏ"], ["phapbao", "Pháp bảo"], ["phapsu", "Pháp khí của pháp sư"]];
/** [id, tên, nhóm], đúng thứ tự các hình trong assets/film/vukhi.webp (8 cột). */
export const WEAPON_LIST: [Weapon, string, string][] = [
  ["sword", "Trường kiếm", "kiem"],
  ["short_sword", "Đoản kiếm", "kiem"],
  ["great_sword", "Cự kiếm", "kiem"],
  ["soft_sword", "Nhuyễn kiếm", "kiem"],
  ["twin_swords", "Song kiếm", "kiem"],
  ["ancient_sword", "Cổ kiếm", "kiem"],
  ["demon_sword", "Ma kiếm", "kiem"],
  ["god_sword", "Thần kiếm", "kiem"],
  ["jade_sword", "Ngọc kiếm", "kiem"],
  ["broken", "Kiếm gãy", "kiem"],
  ["great_blade", "Đại đao", "dao"],
  ["long_blade", "Trường đao", "dao"],
  ["tang_blade", "Đường đao", "dao"],
  ["twin_blades", "Song đao", "dao"],
  ["heavy_blade", "Đại khảm đao", "dao"],
  ["sickle", "Liêm đao", "dao"],
  ["spear", "Trường thương", "thuong"],
  ["fire_spear", "Hỏa thương", "thuong"],
  ["thunder_spear", "Lôi thương", "thuong"],
  ["dragon_spear", "Long thương", "thuong"],
  ["halberd", "Phương thiên họa kích", "thuong"],
  ["double_spear", "Song đầu thương", "thuong"],
  ["staff", "Trường côn", "con"],
  ["iron_staff", "Thiết côn", "con"],
  ["ruyi_staff", "Kim cô bổng", "con"],
  ["nunchaku", "Song tiết côn", "con"],
  ["monk_staff", "Thiền trượng", "con"],
  ["knives", "Phi đao", "amkhi"],
  ["stars", "Phi tiêu", "amkhi"],
  ["needles", "Ngân châm", "amkhi"],
  ["rings", "Thiết hoàn", "amkhi"],
  ["sleeve_arrows", "Tụ tiễn", "amkhi"],
  ["flying_sword", "Phi kiếm", "amkhi"],
  ["iron_fan", "Thiết phiến", "dacbiet"],
  ["jade_flute", "Ngọc tiêu", "dacbiet"],
  ["zither", "Cổ cầm", "dacbiet"],
  ["umbrella", "Bảo tán", "dacbiet"],
  ["whip", "Nhuyễn tiên", "dacbiet"],
  ["hook_swords", "Song câu", "dacbiet"],
  ["judge_brush", "Phán quan bút", "dacbiet"],
  ["gourd", "Hồ lô pháp khí", "dacbiet"],
  ["long_bow", "Trường cung", "cung"],
  ["short_bow", "Đoản cung", "cung"],
  ["god_bow", "Thần cung", "cung"],
  ["demon_bow", "Ma cung", "cung"],
  ["crossbow", "Liên nỏ", "cung"],
  ["dragon_orb", "Long châu", "phapbao"],
  ["spirit_orb", "Linh châu", "phapbao"],
  ["god_seal", "Thần ấn", "phapbao"],
  ["pagoda", "Bảo tháp", "phapbao"],
  ["mirror", "Linh kính", "phapbao"],
  ["sash", "Hỗn thiên lăng", "phapbao"],
  ["soul_bell", "Trấn hồn chuông", "phapbao"],
  ["magic_staff", "Pháp trượng", "phapsu"],
  ["moon_staff", "Nguyệt trượng", "phapsu"],
  ["wand", "Đũa phép", "phapsu"],
  ["spell_book", "Sách phép", "phapsu"],
  ["great_axe", "Rìu lớn", "dacbiet"],
];
export const WEAPONS: Record<Weapon, string> = {
  none: "Tay không",
  guns: "Hai súng",
  ...Object.fromEntries(WEAPON_LIST.map(([id, name]) => [id, name])),
};

/** Món riêng có mã "own-<món gốc>-…": chưa biết tên thì gọi theo món gốc. */
export const weaponName = (id: Weapon): string => WEAPONS[id] ?? WEAPONS[id.split("-")[1]] ?? id;

export const CONDITIONS: Record<Known, string> = { alive: "Còn sống", hurt: "Bị thương", dead: "Đã chết", missing: "Mất tích" };
const SAID: [Known, RegExp][] = [
  ["dead", /^(chết|qua đời|hy sinh|hi sinh|tử trận|bỏ mạng|bị giết|không còn sống|mất$|mất (rồi|từ|trong|ở|vì))/],
  ["missing", /^(mất tích|thất lạc|không rõ tung tích|biệt tích|không ai biết ở đâu)/],
  ["hurt", /^(trọng thương|bị (trọng )?thương|thương nặng)/],
];
/** Hiện trạng của nhân vật: theo mục người dùng chọn, chưa chọn thì nhận theo lời ghi ở ô Tình trạng. */
export function conditionOf(c: Pick<FilmCharacter, "condition" | "status">): Known {
  if (c.condition) return c.condition;
  // Chỉ xét chữ mở đầu mỗi vế, để "biết sư phụ đã chết" không bị hiểu là chính người này chết
  const parts = c.status.normalize("NFC").toLowerCase().split(/[,.;:\n]/).map((p) => p.trim().replace(/^((đã|đang|hiện|vừa|và)\s+)+/, ""));
  return SAID.find(([, words]) => parts.some((p) => words.test(p)))?.[0] ?? "alive";
}

/** Gợi ý vai trò; người dùng gõ vai khác cũng được. */
export const ROLE_IDEAS = [
  "Nhân vật chính", "Đồng đội", "Phản diện", "Nhân vật phụ", "Sư phụ", "Đệ tử", "Trùm cuối", "Đối thủ", "Người yêu",
  "Người thân", "Kẻ bí ẩn", "Kẻ phản bội", "Tay sai", "Người qua đường", "Quần chúng phe chính", "Quần chúng phe phản diện",
];
const OLD_ROLES: Record<string, string> = { main: "Nhân vật chính", ally: "Đồng đội", villain: "Phản diện", side: "Nhân vật phụ" };
/** Vai quần chúng: một hình được nhân ra thành cả toán, khớp với extras.py. */
export const isCrowd = (role: string) => /quần chúng|quân lính|(?<!\p{L})lính(?!\p{L})|binh sĩ|quân sĩ|lâu la/iu.test(role);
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
/** Cách tung chiêu: mỗi cách là một màn ra đòn khác hẳn nhau. */
export const MOVES: Record<Move, string> = {
  bolt: "Phóng tia (giật liên hồi)",
  ball: "Ném cầu (bay tới rồi nổ)",
  bind: "Trói chân (trồi lên từ đất)",
  sky: "Giáng từ trời",
  rain: "Mưa rơi (nhiều mảnh nhọn)",
  spikes: "Gai đâm lên từ đất",
  tornado: "Lốc cuốn lên cao",
  wave: "Sóng tràn tới",
  slash: "Chém bay",
  beam: "Luồng chưởng thẳng",
  summon: "Triệu hồi linh thú lao tới",
  drop: "Vật khổng lồ giáng xuống",
  clone: "Phân thân cùng đánh",
  array: "Trận pháp vây địch",
};
const MOVE_OF: Record<Element, Move | null> = {
  lightning: "bolt", fire: "ball", wind: "tornado", water: "wave", earth: "bind", ice: "spikes", poison: "rain", light: "sky", dark: "slash", custom: null,
};
const STYLE_MOVE: Record<EffectStyle, Move> = { lightning: "bolt", fire: "ball", wind: "tornado", water: "wave", earth: "rain" };
/** Cách tung chiêu thật sự dùng khi người dùng chưa chọn; khớp với lúc dựng phim. */
export const moveOf = (f: FilmForm): Move => f.move ?? MOVE_OF[f.element] ?? (f.style ? STYLE_MOVE[f.style] : "beam");
export const MAX_FORMS = 20;

const shortElement = (e: Element) => ELEMENTS[e].label.split(" (")[0];
export const formName = (f: FilmForm) => f.name.trim() || (f.element === "custom" ? "Kỹ năng riêng" : `Hệ ${shortElement(f.element)}`);

/** Tên hình thái của một người; không rõ id thì là hình thái đầu tiên, giống lúc dựng phim. */
export function formNameOf(c: FilmCharacter | undefined, id: string | null | undefined): string {
  const trick = c?.look.pet?.skills.find((s) => s.id === id);
  if (trick) return petSkillName(trick);
  const form = c?.look.forms.find((f) => f.id === id) ?? c?.look.forms[0];
  return form ? formName(form) : "";
}

export function newForm(have: FilmForm[]): FilmForm {
  const element = (Object.keys(ELEMENTS) as Element[]).find((e) => !have.some((f) => f.element === e)) ?? "custom";
  return { id: newId("ht"), name: "", element, style: element === "custom" ? "lightning" : null, color: ELEMENTS[element].color, image: null, thing: null, move: null, describe: "", icon: null };
}

export const PET_WAYS: Record<FilmPet["way"], string> = { run: "Chạy theo sau", fly: "Bay bên cạnh", shoulder: "Đậu trên vai" };

export const PET_DOES: Record<PetSkill["does"], string> = { attack: "Đánh địch", guard: "Che chắn cho chủ", heal: "Chữa thương" };
export const PET_RESULT: Record<PetSkill["does"], FilmBeat["result"]> = { attack: "hit", guard: "block", heal: null };
export const MAX_PET_SKILLS = 4;
/** Con thú không phân thân, không bày trận. */
export const PET_MOVES = (Object.keys(MOVES) as Move[]).filter((m) => m !== "clone" && m !== "array");
/** Khung "Thú cưng ra tay" chọn sẵn người có con thú biết chiêu; chưa ai có thì trả về null. */
export function petBeat(beat: FilmBeat, characters: FilmCharacter[]): FilmBeat | null {
  const owner = [characters.find((c) => c.id === beat.who), ...characters].find((c) => c?.look.pet?.skills.length);
  const skill = owner?.look.pet?.skills[0];
  if (!owner || !skill) return null;
  const foe = beat.target && beat.target !== owner.id ? beat.target : (characters.find((c) => c.id !== owner.id)?.id ?? null);
  return { ...beat, who: owner.id, target: skill.does === "heal" ? null : foe, form: skill.id, result: PET_RESULT[skill.does] };
}
export const NO_PET_SKILL = "Chưa thú cưng nào có chiêu. Vào phần sửa nhân vật để thêm chiêu trước nhé.";
export const petSkillName = (s: PetSkill) => s.name.trim() || PET_DOES[s.does];

export function newPetSkill(have: PetSkill[]): PetSkill {
  const does = (["attack", "guard", "heal"] as const).find((d) => !have.some((s) => s.does === d)) ?? "attack";
  const element: Element = { attack: "light" as const, guard: "wind" as const, heal: "water" as const }[does];
  return { id: newId("tc"), name: "", does, element, style: null, color: ELEMENTS[element].color, move: does === "attack" ? "beam" : null, describe: "" };
}

/** Vẫn con cũ thì giữ hình, con khác thì thay hẳn. */
function petOf(old: FilmPet | null | undefined, next: FilmPet | null): FilmPet | null {
  if (!next) return old ?? null;
  if (old && (!next.name || old.name.toLowerCase() === next.name.toLowerCase())) return { ...old, way: next.way, describe: next.describe || old.describe, skills: [...old.skills, ...next.skills.filter((s) => !old.skills.some((o) => o.name.toLowerCase() === s.name.toLowerCase()))].slice(0, MAX_PET_SKILLS) };
  return next;
}

/** Câu lệnh vẽ thú cưng. */
export function petPrompt(pet: FilmPet): string {
  const about = [pet.name.trim(), pet.describe.trim()].filter(Boolean).join(". ") || "một con cáo trắng nhỏ, đuôi xù";
  const green = /xanh (lá|lục|ngọc|rêu)|màu lục/i.test(about);
  const pose = { run: "đang đứng bằng bốn chân hoặc đang bước đi, chân chạm đất", fly: "đang bay, dang cánh hoặc lơ lửng", shoulder: "đang ngồi hoặc đậu yên, thu gọn người, chân ở dưới cùng" }[pet.way];
  return `Vẽ MỘT con thú cưng cho phim hoạt hình của tôi. Hình vuông tỉ lệ 1:1.

CON VẬT: ${about}.
TƯ THẾ: nhìn nghiêng, cả thân và mặt quay sang bên PHẢI, ${pose}. Vẻ mặt có hồn, dễ thương hoặc oai phong tùy con vật.

PHONG CÁCH: hoạt hình 2D kiếm hiệp, viền đậm sắc nét, màu phẳng, một lớp bóng.

BẮT BUỘC
- Chỉ MỘT con, đủ cả người, không bị cắt ở mép, chừa khoảng trống xung quanh.
- Nền phẳng một màu ${green ? "hồng cánh sen rực #FF00FF" : "xanh lá rực #00FF00"} trên toàn tấm hình, không chuyển màu. Không dùng màu nền này trên con vật.
- Không có người, không chữ, không khung, không bóng đổ, không hào quang, không khói.
`;
}

/** Điền mục có trong file vào nhân vật đang sửa; mục file không nhắc tới giữ nguyên. */
export function fillCharacter(c: FilmCharacter, d: CharacterDraft): FilmCharacter {
  const same = (a: FilmForm, b: FilmForm) => a.element === b.element && a.name.toLowerCase() === b.name.toLowerCase();
  return {
    ...c,
    name: d.name,
    role: d.role || c.role,
    personality: d.personality || c.personality,
    appearance: d.appearance || c.appearance,
    address: d.address || c.address,
    status: d.status || c.status,
    condition: d.status ? "" : c.condition,
    gender: d.gender || c.gender,
    weapon: d.weapon ?? c.weapon,
    look: {
      ...c.look,
      size: d.size || c.look.size,
      pet: petOf(c.look.pet, d.pet),
      forms: [...c.look.forms, ...d.forms.filter((f) => !c.look.forms.some((o) => same(o, f)))].slice(0, MAX_FORMS),
    },
  };
}

/** Phần đầu của câu lệnh: phim đã có ai, và lần này cần thêm ai. Không nói thì AI cứ viết lại đúng dàn nhân vật cũ. */
function castBrief(film: FilmOverview, wish: string): string {
  const last = [...film.episodes].reverse().find((e) => e.title || e.idea);
  const have = film.characters.map((c) => `- ${c.name}${c.role ? `, ${roleName(c.role)}` : ""}${c.status ? `. ${c.status}` : ""}${c.look.pet?.name ? `. Có thú cưng ${c.look.pet.name}` : ""}`);
  const want = wish.trim() || (have.length ? "Tự nghĩ 2 đến 4 nhân vật mới cho phần tiếp theo của truyện, có lý do rõ ràng để xuất hiện." : "Thiết kế đủ nhân vật cho cốt truyện.");
  return `Phim: ${film.name}
Cốt truyện: ${film.story.trim() || "<dán cốt truyện vào đây>"}${last ? `\nTập gần nhất: ${[last.title, last.idea].filter(Boolean).join(". ")}` : ""}

YÊU CẦU LẦN NÀY, quan trọng nhất: ${want}
${have.length ? `
PHIM ĐÃ CÓ những nhân vật sau, chỉ để bạn biết mà viết cho khớp:
${have.join("\n")}
- TUYỆT ĐỐI KHÔNG viết lại hồ sơ của họ, không đặt tên trùng hay gần giống họ. Chỉ viết nhân vật MỚI.
- Nhân vật mới phải khác hẳn về ngoại hình, vũ khí, tính cách, và ghi rõ quan hệ với người đã có trong mục Cách xưng hô.
- Chỉ khi yêu cầu ở trên nói thêm thú cưng hay kỹ năng cho người ĐÃ CÓ thì viết một khối cho người đó, chỉ gồm dòng Tên và đúng mục cần thêm.
` : ""}`;
}

/** Mẫu để đưa cho ChatGPT, Gemini… viết hồ sơ nhân vật mà app đọc được ngay. weapons: tên các món đang có trong kho. */
export const characterPrompt = (film: FilmOverview, wish: string, weapons: string[]) => `Viết hồ sơ nhân vật cho phim hoạt hình anime của tôi. Nhân vật là người, có mặt mũi, tóc, da, quần áo rõ ràng, không phải người que.
${castBrief(film, wish)}
Trả lời ĐÚNG mẫu dưới đây, mỗi nhân vật một khối, các khối cách nhau một dòng trống.
Giữ nguyên tên mục trước dấu hai chấm, mỗi mục viết trên một dòng (riêng Kỹ năng thì mỗi kỹ năng một dòng), không thêm mục khác.

Tên: (tối đa 60 ký tự)
Vai trò: (vài chữ, ví dụ: Nhân vật chính, Đồng đội, Phản diện, Sư phụ, Trùm cuối)
Giới tính: (Nam / Nữ)
Vóc dáng: (Người lớn / Trẻ em)
Tính cách: (1–2 câu, tối đa 600 ký tự)
Ngoại hình: (màu da hoặc màu thân, tóc, trang phục, phụ kiện, tối đa 600 ký tự, để vẽ hình)
Cách xưng hô: (với từng người, tối đa 600 ký tự)
Tình trạng hiện tại: (lúc đầu phim, tối đa 600 ký tự)
Vũ khí: (chọn một: Tay không / Hai súng / ${weapons.join(" / ")}. Hợp với vai trò, ví dụ pháp sư cầm Pháp trượng, cao thủ dùng kiếm cầm Thần kiếm)
Thú cưng: (con vật luôn đi theo nhân vật này, viết trên một dòng theo thứ tự: Tên - Cách đi theo - Ngoại hình. Cách đi theo chọn một: Chạy theo / Bay theo / Đậu vai. Chỉ thiết kế khi yêu cầu có nhắc tới hoặc thật hợp, còn lại ghi Không. Thú cưng KHÔNG viết thành một nhân vật riêng)
Kỹ năng thú cưng: (1–3 dòng, viết như Kỹ năng ở dưới: Hệ - Tên gọi - Cách tung chiêu - Kiểu hiệu ứng - Màu - Diễn giải. Cách tung chiêu có thêm hai lựa chọn: Che chắn (đỡ đòn cho chủ) / Chữa thương. Con vật nhỏ mà có phép riêng, hợp với loài của nó. Không có thú cưng thì bỏ mục này)
Kỹ năng: (mỗi kỹ năng một dòng, theo thứ tự: Hệ - Tên gọi - Cách tung chiêu - Kiểu hiệu ứng - Màu - Diễn giải. Không có thì ghi Không)
  Hệ: Lôi, Hỏa, Phong, Thủy, Thổ, Băng, Độc, Quang, Ám, hoặc hệ mới do bạn nghĩ ra (Hoa, Máu, Âm Thanh…).
  Tên gọi: tên chiêu nghe hay, hợp tính cách và cốt truyện, tối đa 40 ký tự.
  Cách tung chiêu: chọn một trong
    Phóng tia (bắn tia giật liên hồi vào đối thủ) / Ném cầu (quả cầu lớn bay tới rồi nổ) / Trói chân (trồi lên từ đất, siết chân đối thủ) /
    Giáng từ trời (đòn đánh từ trên mây xuống) / Mưa rơi (hàng loạt mảnh nhọn trút xuống) / Gai đâm lên (gai mọc từ đất chạy tới đối thủ) /
    Lốc cuốn (lốc xoáy nhấc đối thủ lên) / Sóng tràn (đợt sóng lớn ập tới) / Chém bay (các nhát chém bay liên tiếp) / Luồng chưởng (luồng sáng thẳng) /
    Triệu hồi linh thú (rồng, phượng, hổ... lao vào đối thủ) / Vật khổng lồ giáng xuống (cự kiếm, chuông, núi) / Phân thân (nhiều người cùng đánh) / Trận pháp (vây đối thủ vào giữa).
    Các kỹ năng của một người phải dùng cách tung chiêu KHÁC NHAU và hợp với hệ.
  Kiểu hiệu ứng: chọn một trong Tia chớp / Bốc cháy / Vòng xoáy / Dòng chảy / Mảnh bay.
  Màu: mã màu dạng #rrggbb, mỗi kỹ năng một màu khác nhau.
  Diễn giải: 1 câu, tối đa 300 ký tự, tả chiêu tung ra như thế nào và đối thủ bị gì, khớp với cách tung chiêu đã chọn.
  Thiết kế 2–5 kỹ năng cho nhân vật chính và phản diện chính, vai phụ thì 0–2.

Ví dụ:

Tên: Tiểu Lôi
Vai trò: Nhân vật chính
Giới tính: Nam
Vóc dáng: Người lớn
Tính cách: Chính trực, lì lợm, thương sư phụ, trọng bạn bè.
Ngoại hình: Tóc đen búi cao, mắt xanh lam, băng trán trắng có hai dải bay phía sau, áo võ xanh đen, khăn quàng xám ngắn ở cổ, ủng đen.
Cách xưng hô: Gọi Kiếm Tôn Vô Danh là sư phụ, xưng con. Với Tiểu Hỏa: xưng tôi, gọi cậu.
Tình trạng hiện tại: Khỏe mạnh, đang luyện kiếm trên đảo cùng sư phụ, chưa thức tỉnh.
Vũ khí: Trường kiếm
Thú cưng: Tiểu Bạch - Chạy theo - Cáo trắng nhỏ, tai to, đuôi xù có chóp xanh lam, mắt tròn tinh nghịch
Kỹ năng thú cưng:
Quang - Nguyệt Hồ Pháo - Luồng chưởng - Dòng chảy - #9fd8ff - Chóp đuôi sáng rực rồi há miệng phun một luồng sáng.
Băng - Tuyết Vĩ Thuẫn - Che chắn - Mảnh bay - #7fe0ff - Xòe đuôi thành màn băng chắn trước mặt chủ.
Kỹ năng:
Lôi - Lôi Long Trảm - Phóng tia - Tia chớp - #35e0ff - Dồn sét vào tay rồi bắn những tia sét giật liên hồi, đối thủ tê cứng.
Hỏa - Liệt Dương Cầu - Ném cầu - Bốc cháy - #ff7a1e - Tụ cục lửa lớn trên đầu, ném tới đối thủ rồi nổ tung.
Thổ - Địa Phược - Trói chân - Mảnh bay - #d0964a - Đập tay xuống đất, đá trồi lên siết chặt chân đối thủ rồi vỡ ra.
Hoa - Vạn Hoa Kiếm Vũ - Mưa rơi - Mảnh bay - #ff8ac8 - Cánh hoa sắc như kiếm trút xuống đối thủ như mưa.
`;

/** Thứ tự các khuôn mặt trong tấm hình AI vẽ, từ trái sang phải, trên xuống dưới. */
export const FACES: Record<Face, { label: string; draw: string }> = {
  normal: { label: "Bình thường", draw: "bình thường, miệng khép" },
  talk: { label: "Đang nói", draw: "bình thường, miệng đang mở để nói" },
  closed: { label: "Nhắm mắt", draw: "nhắm cả hai mắt, miệng khép" },
  angry: { label: "Giận", draw: "tức giận, mày cau, miệng mím" },
  angry_talk: { label: "Hét giận", draw: "tức giận và hét to, miệng mở rộng" },
  sad: { label: "Buồn", draw: "buồn, mày xếch xuống, miệng khép" },
  sad_talk: { label: "Buồn, đang nói", draw: "buồn, miệng đang mở để nói" },
  scared: { label: "Sợ hãi", draw: "sợ hãi, mắt mở to, miệng méo" },
  surprised: { label: "Ngạc nhiên", draw: "ngạc nhiên, mắt tròn xoe, miệng tròn" },
};
export const FACE_ORDER = Object.keys(FACES) as Face[];
/** Số biểu tượng kỹ năng vẽ trong một tấm; nhiều hơn thì AI hay vẽ lẫn. */
export const MAX_EMBLEMS = 5;

const isGreen = (hex: string) => {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
  return g > r + 30 && g > b + 30;
};

/** Chiêu gọi ra vật: ô hình của từng loại. */
export const SUMMONS = {
  summon: { label: "Hình linh thú", hint: "Rồng, phượng, hổ, sói... bay ra từ cổng rồi lao vào đối thủ.", own: "một con rồng khí theo màu của chiêu",
    ask: "ONE summoned spirit beast in a powerful flying or leaping attack pose, strict SIDE VIEW, facing and moving to the RIGHT, body stretched horizontally, mouth open", what: "a majestic dragon spirit", ratio: "3:2" },
  drop: { label: "Hình vật khổng lồ", hint: "Cự kiếm, chuông đồng, ngọn núi, bảo tháp... hiện trên trời rồi giáng xuống đối thủ.", own: "một thanh cự kiếm theo màu của chiêu",
    ask: "ONE colossal magical object seen straight from the front, perfectly upright, the end that strikes the ground pointing DOWN (a sword points its tip down)", what: "a colossal ancient sword", ratio: "3:4" },
  array: { label: "Hình cột trận", hint: "Kiếm, cờ, bia đá... app cắm tám cái quanh đối thủ.", own: "tám thanh kiếm khí theo màu của chiêu",
    ask: "ONE slender formation pillar (a sword stuck in the ground, a talisman banner or a stone stele) seen straight from the front, perfectly upright, the end planted in the ground pointing DOWN", what: "a glowing sword planted tip down", ratio: "3:4" },
} as const;
export const isSummon = (move: Move): move is keyof typeof SUMMONS => move in SUMMONS;

/** Câu lệnh vẽ vật mà chiêu gọi ra. */
export function summonPrompt(f: FilmForm, move: keyof typeof SUMMONS): string {
  const s = SUMMONS[move];
  const about = [f.name.trim(), f.describe.trim()].filter(Boolean).join(". ");
  return `Draw ${s.ask}. One single image, ${s.ratio}.

WHAT IT IS (in Vietnamese; draw only the summoned thing described here, never the person casting it): ${about || s.what}
ELEMENT AND COLOR: ${ELEMENTS[f.element].label}, main color ${f.color}, with brighter highlights and glowing edges of the same color.

STYLE: wuxia anime cartoon, thick clean dark outlines, flat 2D cel shading, rich detail, heroic and awe-inspiring.

LAYOUT, strictly required:
- Flat plain ${isGreen(f.color) ? "bright magenta #FF00FF" : "bright green #00FF00"} background over the whole image, no gradient, no floor, no shadow. Do not use this color on the subject.
- The subject is complete, not cut by the edges, fills most of the image, with a small empty margin on every side.
- Solid subject with crisp edges: NO smoke, NO big light halo, NO particles around it. The app adds the glow itself.
- NO people, NO second subject, NO text, numbers, labels or frames.
`;
}

/** Câu lệnh để AI vẽ một tấm hình có đủ mọi thứ phim cần cho nhân vật này. */
const wearsGreen = (c: FilmCharacter) => /xanh (lá|lục|ngọc)|lục/i.test(c.appearance);

export const ANGLE_ORDER: Angle[] = ["front", "back", "low", "high"];
export const ANGLES: Record<Angle, { label: string; use: string }> = {
  front: { label: "Chính diện", use: "câu nói quan trọng, người nghe đang xúc động" },
  back: { label: "Sau lưng", use: "quay qua vai người nghe, thấy người đang nói" },
  low: { label: "Máy thấp", use: "trừng mắt trước khi ra tay" },
  high: { label: "Máy cao", use: "buồn, thua trận, cô độc" },
};

/** Câu lệnh vẽ bốn góc quay. Dán kèm hình nhân vật, hoặc dán tiếp ngay sau khi AI vừa vẽ xong bộ hình chính. `worn`: phụ kiện app gắn thêm lên hình chính. */
export function anglePrompt(c: FilmCharacter, worn: string[]): string {
  const green = wearsGreen(c) || isGreen(c.look.color) && c.look.mode !== "body";
  return `Use the attached picture of this character (or the full-body figure you have just drawn) as the exact reference. Draw a character turnaround sheet of this SAME character: one single wide image, 16:9 landscape, highest resolution available.

CHARACTER (in Vietnamese): ${[c.name.trim(), c.look.size === "child" ? "trẻ em" : "", c.appearance.trim()].filter(Boolean).join(". ") || "exactly as in the reference picture"}
${worn.length ? `Also wearing, in all 4 figures: ${worn.join(", ")}.\n` : ""}
The sheet shows exactly 4 full-body figures side by side, from left to right:
1. FRONT VIEW: camera at chest height, body and face pointing straight at the viewer, symmetrical, neutral serious face, mouth closed.
2. BACK VIEW, turned slightly to the right: seen from behind, face not visible, only the back of the head and the back of the clothes.
3. LOW ANGLE: camera near the ground looking up, body three-quarters to the right, boots and legs larger, head smaller, underside of the chin visible, heroic and powerful.
4. HIGH ANGLE: camera above looking down, body three-quarters to the right, top of the head and shoulders larger, legs smaller, lonely mood.

KEEP IDENTICAL in all 4 figures: head shape, hair, face, eyes, marks, clothes, belt, shoes, accessories, body proportions, thick clean outlines, flat 2D cel shading, exact colors of the reference.

POSE in all 4: standing upright, arms slightly away from the body and pointing down, hands open and EMPTY, legs slightly apart and not touching each other.

LAYOUT, strictly required:
- Flat plain ${green ? "bright magenta #FF00FF" : "bright green #00FF00"} background over the whole image, no gradient, no floor, no shadow. Do not use this color on the character.
- All 4 figures about the same height, filling most of the image height, complete from the top of the head to the shoes, not cut by the edges.
- Wide empty space between figures; hair, ribbons and clothes of one figure never touch another figure.
- NO cape, NO weapon, NO magic effect, even if the reference has them. NO text, numbers, labels, arrows, frames, extra faces or extra figures.
`;
}

export function drawingPrompt(c: FilmCharacter): string {
  const forms = c.look.forms.slice(0, MAX_EMBLEMS);
  const green = forms.some((f) => isGreen(f.color)) || wearsGreen(c);
  const back = green ? "hồng cánh sen rực #FF00FF" : "xanh lá rực #00FF00";
  const about = [
    `Tên: ${c.name.trim() || "nhân vật"}`,
    c.role && `Vai trò: ${roleName(c.role)}`,
    c.look.size === "child" ? "Vóc dáng: trẻ em, người thấp, đầu to" : "Vóc dáng: người lớn",
    c.personality && `Tính cách: ${c.personality}`,
    c.appearance ? `Ngoại hình: ${c.appearance}` : "Ngoại hình: bạn tự thiết kế cho hợp vai trò và tính cách, dễ nhận ra, không giống nhân vật có sẵn nào",
    forms.length > 0 && `Kỹ năng: ${forms.map((f) => formName(f) + (f.describe ? ` (${f.describe})` : "")).join("; ")}`,
  ].filter(Boolean);
  const rows = [0, 3, 6].map((i, n) => `Hàng ${n + 1}: ${FACE_ORDER.slice(i, i + 3).map((k) => FACES[k].draw).join(" | ")}.`);
  return `Vẽ MỘT tấm hình ngang tỉ lệ 3:2 làm bộ hình cho nhân vật phim hoạt hình anime của tôi.

NHÂN VẬT
${about.join("\n")}

PHONG CÁCH: anime Nhật 2D, nét mực đen dứt khoát, tô màu mảng phẳng với một lớp bóng. Nhân vật là NGƯỜI thật dáng anime: mặt có mắt, mũi, miệng, có tóc, da màu tự nhiên (trừ khi phần Ngoại hình tả khác), quần áo có nếp gấp; tay chân có cơ bắp, bàn tay đủ ngón; người cao khoảng năm lần cái đầu. TUYỆT ĐỐI không vẽ người que, không vẽ đầu tròn trơn. Cả người và khuôn mặt quay chếch sang PHẢI.

BỐ CỤC
1) Một phần ba bên TRÁI: đúng MỘT hình toàn thân từ đầu tới chân, cao gần hết tấm hình, đứng thẳng, hai tay dang chéo xuống khoảng 45 độ không chạm thân, hai chân đứng tách nhau, vẻ mặt bình thường. Tay không, không vũ khí, không áo choàng, không hiệu ứng sức mạnh.
2) Phần còn lại bên PHẢI: 9 cái đầu của CÙNG nhân vật, xếp 3 hàng, mỗi hàng 3 cái, cùng kích thước, cùng góc quay, cùng tóc và phụ kiện, chỉ khác nét mặt. Mỗi cái chỉ có đầu, không có cổ và vai. Từ trái sang phải:
${rows.join("\n")}
${forms.length ? `3) Hàng dưới cùng bên PHẢI, dưới 9 cái đầu: ${forms.length} biểu tượng kỹ năng đơn giản, mỗi cái một khối liền, theo đúng thứ tự:\n${forms.map((f, i) => `${i + 1}. ${formName(f)}: biểu tượng ${f.element === "custom" ? `hợp với tên "${formName(f)}"` : `hệ ${shortElement(f.element)}`}, màu chính ${f.color}.`).join("\n")}\n` : ""}
BẮT BUỘC
- Nền phẳng một màu ${back} trên toàn tấm hình, không chuyển màu, không hoa văn. Không dùng màu nền này trên nhân vật.
- Mọi hình nằm rời nhau, cách nhau một khoảng trống rõ ràng, không chạm nhau, không bị cắt ở mép.
- Không chữ, không số, không khung, không đường kẻ, không bóng đổ, không hào quang.
`;
}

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
  shoot: { label: "Bắn / phóng", icon: "target" },
  special: { label: "Tung chưởng", icon: "bolt" },
  finish: { label: "Đòn quyết định", icon: "local_fire_department" },
  mob: { label: "Dẹp toán quần chúng", icon: "groups" },
  fall: { label: "Ngã xuống", icon: "arrow_downward" },
  get_up: { label: "Đứng dậy", icon: "arrow_upward" },
  hurt: { label: "Bị thương", icon: "personal_injury" },
  heal: { label: "Hồi phục", icon: "healing" },
  train: { label: "Luyện tập, phá vật cản", icon: "fitness_center" },
  kneel: { label: "Quỳ xuống", icon: "airline_seat_recline_normal" },
  break_weapon: { label: "Gãy kiếm", icon: "content_cut" },
  get_weapon: { label: "Nhận / cất vũ khí", icon: "back_hand" },
  give: { label: "Đưa đồ tận tay", icon: "volunteer_activism" },
  act: { label: "Làm việc, cử chỉ", icon: "gesture" },
  awaken: { label: "Thức tỉnh / đổi hình thái", icon: "flare" },
  calm_down: { label: "Hết thức tỉnh", icon: "nightlight" },
  wait: { label: "Hiệu ứng, khoảng lặng", icon: "hourglass_empty" },
  pet: { label: "Thú cưng ra tay", icon: "pets" },
};

export const NEEDS_TARGET: BeatType[] = ["say", "fight", "shoot", "special", "finish", "give", "act", "pet", "mob"];
export const DOINGS: Record<Doing, { label: string; say: (a: string, v: string) => string }> = {
  look: { label: "Nhìn quanh, cảnh giác", say: (a) => `${a} nhìn quanh` },
  search: { label: "Cúi xem dấu vết", say: (a) => `${a} cúi xem dấu vết` },
  tend: { label: "Chữa thương cho người kia", say: (a, v) => `${a} chữa thương cho ${v}` },
  lift: { label: "Đỡ người kia đứng dậy", say: (a, v) => `${a} đỡ ${v} dậy` },
  ready: { label: "Rút vũ khí, thủ thế", say: (a) => `${a} thủ thế` },
  bow: { label: "Ôm quyền cúi chào", say: (a, v) => (v ? `${a} cúi chào ${v}` : `${a} cúi chào`) },
  walk: { label: "Cả nhóm đi tiếp", say: (a) => `${a} cùng mọi người đi tiếp` },
  shield: { label: "Đứng chắn trước người kia", say: (a, v) => `${a} đứng chắn trước ${v}` },
  touch: { label: "Đặt tay lên vai, trấn an", say: (a, v) => `${a} đặt tay lên vai ${v}` },
  tremble: { label: "Run sợ", say: (a) => `${a} co người, run lẩy bẩy` },
  hide: { label: "Nấp sau lưng", say: (a, v) => `${a} nấp sau lưng ${v}` },
  clench: { label: "Siết chặt tay", say: (a) => `${a} cúi đầu, siết chặt hai tay` },
  droop: { label: "Cúi gằm mặt", say: (a) => `${a} buông thõng tay, cúi gằm mặt` },
  soak: { label: "Nhúng tay xuống nước", say: (a) => `${a} quỳ bên mép nước, nhúng tay xuống` },
};
/** Bước "Luyện tập, phá vật cản": đánh vào gì, vỡ thì sao, không vỡ thì sao. */
export const OBSTACLES: Record<Obstacle, { label: string; hit: string; block: string }> = {
  rock: { label: "Tảng đá (luyện tập)", hit: "Đá vỡ tan", block: "Đá trơ ra, bị dội lại" },
  door: { label: "Cửa đá, đá lấp lối vào", hit: "Cửa đá vỡ, lối mở ra", block: "Cửa đá không vỡ, bị dội lại" },
  trees: { label: "Cây đổ chắn đường", hit: "Cây gãy, đường thông", block: "Cây không gãy, bị dội lại" },
  fog: { label: "Màn sương trận", hit: "Màn sương tan, lối mở ra", block: "Màn sương khép lại" },
};
export const PAIRED: Doing[] = ["tend", "lift", "shield", "touch", "hide"];
export const ITEMS: Record<Item, string> = {
  shard: "Mảnh phong ấn", letter: "Bức thư", scroll: "Cuộn giấy, bản đồ", book: "Cuốn sách", medicine: "Lọ thuốc", token: "Lệnh bài, ngọc bội", stone: "Viên ngọc", key: "Chìa khoá", food: "Bánh, lương khô", water: "Bầu nước", coin: "Túi tiền", box: "Chiếc hộp", pouch: "Túi vải",
};
/** Tiếng động vang lên một lúc; giống bảng NAMES ở engine/noises.py. */
export const SOUNDS: Record<Sound, string> = {
  thunder: "Sấm chớp",
  gale: "Gió rít",
  rock: "Đá lở",
  boom: "Tiếng nổ",
  quake: "Đất rung",
  dark: "Trời tối sầm",
  glow: "Ánh sáng lóe lên",
  clang: "Binh khí va nhau",
  drum: "Tiếng trống",
  step: "Tiếng bước chân",
  splash: "Tiếng nước",
  wolf: "Sói hú",
  dog: "Chó sủa",
  owl: "Cú kêu",
  crow: "Quạ kêu",
  rooster: "Gà gáy",
  horse: "Ngựa hí",
  gallop: "Vó ngựa",
  wings: "Chim vỗ cánh",
  bats: "Dơi",
  ghost: "Ma rên",
  zombie: "Xác sống gầm gừ",
  roar: "Quái thú gầm",
  growl: "Gầm gừ",
  laugh: "Cười nham hiểm",
  scream: "Tiếng thét",
  baby: "Trẻ khóc",
  door: "Cửa kẽo kẹt",
  gong: "Chiêng",
  bell: "Chuông",
  heart: "Tim đập",
};
/** Tiếng nền chạy suốt cảnh. */
export const AMBIENT: Record<Ambient, { label: string; icon: string }> = {
  birds: { label: "Chim hót", icon: "flutter_dash" },
  insects: { label: "Côn trùng đêm", icon: "bug_report" },
  frogs: { label: "Ếch nhái", icon: "water_drop" },
  stream: { label: "Suối chảy", icon: "water" },
  falls: { label: "Thác nước", icon: "waterfall_chart" },
  sea: { label: "Sóng biển", icon: "waves" },
  leaves: { label: "Lá xào xạc", icon: "forest" },
  breeze: { label: "Gió nhẹ", icon: "air" },
  cave: { label: "Hang sâu", icon: "landscape" },
  crowd: { label: "Chợ, đám đông", icon: "groups" },
  fire: { label: "Lửa cháy", icon: "local_fire_department" },
  spooky: { label: "Rờn rợn", icon: "skull" },
};
export const AMBIENT_MOST = 3;
/** Tình thế quyết định trận đánh được diễn thế nào, khớp với situation.py. */
export const FIGHT_MOODS: Record<FightMood | "", string> = {
  "": "Để app tự hiểu", even: "Ngang sức", test: "Thử sức, dừng đòn kịp lúc", crush: "Áp đảo", comeback: "Lội ngược dòng", guard: "Che chở người phía sau", fury: "Căm hận, đánh dồn", mercy: "Không nỡ xuống tay",
};
/** Đòn chí mạng, khớp với craft.ENDINGS. */
export const DEATHS: Record<Death | "", string> = { "": "Bị đánh gục, vẫn sống", pierce: "Chết, bị đâm xuyên", behead: "Chết, bị chém đứt đầu", halve: "Chết, bị chém đứt đôi thân", flash: "Chết, rút kiếm lướt qua, đứt đầu", flash_halve: "Chết, rút kiếm lướt qua, đứt đôi thân", slain: "Chết, ngã xuống", clone: "Chỉ mất một phân thân, người thật vẫn sống" };

export const NO_ACTOR: BeatType[] = ["narrate", "wait"];

const newId = (prefix: string) => `${prefix}_${crypto.randomUUID().replace(/-/g, "").slice(0, 8)}`;

export function newBeat(type: BeatType, who: string | null, target: string | null): FilmBeat {
  return {
    id: newId("b"), type, text: "", emotion: "normal", side: "left", run: false, shots: 5, length: "short", seconds: 1.2, sound: null, form: null, take: 0,
    how: null, item: type === "give" ? "pouch" : null, doing: type === "act" ? "look" : null, way: null, shield: null, obstacle: null, area: false, pics: [],
    who: NO_ACTOR.includes(type) ? null : who,
    target: NEEDS_TARGET.includes(type) && type !== "act" ? target : null,
    weapon: type === "get_weapon" ? "sword" : "none",
    result: type === "shoot" ? "miss" : type === "pet" || type === "special" || type === "train" ? "hit" : null,
  };
}

export const INTO: Record<SceneInto, { label: string; hint: string }> = {
  auto: { label: "App tự chọn", hint: "Đổi bối cảnh thì trời đất chuyển dần, có chữ như “Mười năm sau” thì tối dần, còn lại hoà nhẹ." },
  bridge: { label: "Trời đất chuyển dần", hint: "Thêm 2–4 giây cho thấy cảnh vật đổi: mây đen kéo tới, trời tối hoặc sáng dần. Chỉ có khi hai cảnh khác bối cảnh." },
  dissolve: { label: "Hoà nhẹ vào nhau", hint: "Hình cũ mờ dần sang hình mới trong chưa tới nửa giây." },
  black: { label: "Tối dần qua đen", hint: "Hợp khi thời gian trôi qua hoặc chuyển sang chuyện khác." },
  cut: { label: "Cắt thẳng", hint: "Đổi hình ngay, hợp với cảnh đánh nhau hoặc gây bất ngờ." },
};

export function newScene(after?: FilmScene): FilmScene {
  return {
    id: newId("c"), title: "", context: "", background: after?.background ?? "sunset", place: after?.place ?? null,
    background_image: after?.background_image ?? null, background_frame: after?.background_frame ?? null, rain: after?.rain ?? false, prop: "none", air: after?.air ?? [], air_own: false, ambient: null, into: "auto", caption: "",
    music: after?.music ?? "tense", music_file: after?.music_file ?? null, music_volume: after?.music_volume ?? 1, music_follow: after?.music_follow ?? true, beats: [], approved_hash: "",
  };
}

/** Hình đang dùng của nhân vật, trống là chưa có hình nào. */
export const pictureOf = (c: FilmCharacter) => (c.look.mode === "head" ? c.look.head_image : c.look.mode === "body" ? c.look.body_image : null);

/** Để trống giọng: app tự chọn giọng hợp với nhân vật lúc lưu. */
export function newCharacter(index: number): FilmCharacter {
  const colors = ["#1c2032", "#5a1430", "#1f5a4a", "#6a4a1c", "#3a2f78", "#7a2f1c"];
  return {
    id: newId("nv"), name: "", personality: "", appearance: "", address: "", status: "", role: "", gender: "", condition: "", weapon: "none",
    look: {
      mode: "body", size: "adult", color: colors[index % colors.length], hat: false, hair: "none", hair_color: "#dedee6",
      beard: false, scarf: null, head_image: null, body_image: null,
      cape: null, cape_style: null, cape_trim: null, gear: [], awake_image: null, forms: [], joints: {}, faces: {}, angles: {}, angles_of: null,
    },
    voice: { voice_id: "", pitch: 0, speed: 1 },
    own_voice: false,
  };
}

/** Câu tả ngắn hành động của một bước, đặt dưới khung tranh. */
export function describeBeat(b: FilmBeat, name: (id: string | null) => string, form = ""): string {
  const a = name(b.who);
  const v = name(b.target);
  const skill = form && b.form ? ` ${form}` : " chưởng";
  switch (b.type) {
    case "say": return b.target ? `${a} nói với ${v}` : `${a} nói`;
    case "narrate": return "Người kể chuyện";
    case "enter": if (b.how) return `${a}: ${ARRIVALS[b.how].come.toLowerCase()}`;
      return `${a} ${b.run ? "chạy" : "bước"} vào từ bên ${b.side === "left" ? "trái" : "phải"}`;
    case "leave": if (b.how) return `${a}: ${ARRIVALS[b.how].go.toLowerCase()}`;
      return `${a} ${b.run ? "chạy" : "bước"} ra bên ${b.side === "left" ? "trái" : "phải"}`;
    case "fight": return `${a} đánh thắng ${v}${b.length === "long" ? " (trận dài)" : ""}`;
    case "shoot": return b.result === "hit" ? `${a} bắn trúng ${v}` : `${a} bắn ${v}, ${v} tránh được`;
    case "special": if (b.shield && b.result !== "block") return `${a} tung${skill} vào ${v}, ${name(b.shield)} lao ra đỡ thay`;
      if (b.area && b.result !== "block") return `${a} tung${skill} đánh trúng ${v} và cả nhóm`;
      return b.result === "block" ? `${a} tung${skill}, ${v} đỡ được` : `${a} tung${skill} trúng ${v}`;
    case "finish": return b.death ? `${a} ra đòn chí mạng, ${v} chết` : `${a} ra đòn quyết định hạ ${v}`;
    case "mob": return `${a} ${b.death ? "hạ" : "đánh gục"} ${b.shots} ${v}${b.form ? ` bằng${skill}` : ""}`;
    case "fall": return `${a} ngã xuống`;
    case "get_up": return `${a} đứng dậy`;
    case "hurt": return `${a} bị thương, ho ra máu`;
    case "heal": return `${a} hồi phục, vết thương lành lại`;
    case "train": {
      const o = OBSTACLES[b.obstacle ?? "rock"], end = b.result === "block" ? o.block : o.hit;
      if (!b.obstacle) return `${a} ra đòn${b.form ? skill : ""}, ${b.result === "block" ? "không phá được" : "phá được"} vật trước mặt`;
      return `${a} ${b.obstacle === "rock" ? "luyện" : "phá đường,"}${b.form ? skill : ""}: ${end.charAt(0).toLowerCase()}${end.slice(1)}`;
    }
    case "kneel": return `${a} quỳ xuống`;
    case "break_weapon": return `Kiếm của ${a} bị gãy`;
    case "get_weapon": return b.weapon === "none" ? `${a} cất vũ khí` : `${a} cầm ${weaponName(b.weapon).toLowerCase()}`;
    case "give": return `${a} đưa ${ITEMS[b.item ?? "pouch"].toLowerCase()} cho ${v}`;
    case "act": return DOINGS[b.doing ?? "look"].say(a, b.target ? v : "");
    case "awaken": return form ? `${a} thức tỉnh: ${form}` : `${a} thức tỉnh`;
    case "pet": return b.result === "hit" ? `Thú cưng của ${a} tung${skill} trúng ${v}` : b.result === "block" ? `${v} ra chiêu, thú cưng của ${a} tung${skill} che chắn` : `Thú cưng của ${a} tung${skill} chữa thương cho ${b.target ? v : "chủ"}`;
    case "calm_down": return `${a} trở lại bình thường`;
    case "wait": return b.sound ? `Hiệu ứng: ${SOUNDS[b.sound].toLowerCase()}, ${b.seconds} giây` : `Khoảng lặng ${b.seconds} giây`;
  }
}

export function formatSeconds(s: number): string {
  const n = Math.round(s);
  return `${Math.floor(n / 60)}:${String(n % 60).padStart(2, "0")}`;
}
