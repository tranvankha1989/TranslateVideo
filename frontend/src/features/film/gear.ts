import type { CapeStyle, FilmCharacter, FilmGear, GearKind } from "./types";

export const MAX_GEAR = 6;

/** [mã, tên, nhóm, màu gốc]. Thứ tự này khớp với các ô trong hình phukien.webp. */
export const GEAR: [GearKind, string, string, string][] = [
  ["crown", "Vương miện", "dau", "#f2c14e"], ["jade_crown", "Ngọc quan", "dau", "#9fe0c4"], ["headband", "Băng trán bay", "dau", "#c23a3a"], ["hat", "Nón lá", "dau", "#e2c484"],
  ["horns", "Sừng", "dau", "#3a2430"], ["halo", "Hào quang", "dau", "#ffd86a"], ["flower", "Trâm hoa", "dau", "#f28fb0"],
  ["mask", "Mặt nạ", "mat", "#f4f0e6"], ["eyepatch", "Bịt một mắt", "mat", "#3a2a24"], ["veil", "Khăn che mặt", "mat", "#2a2f45"],
  ["scarf", "Khăn choàng cổ", "vai", "#c23a3a"], ["beads", "Tràng hạt", "vai", "#8a4b2a"], ["fur", "Cổ lông", "vai", "#efeae0"], ["pauldron", "Giáp vai", "vai", "#8d97ab"],
  ["wings", "Cánh thiên thần", "lung", "#f4f6ff"], ["demon_wings", "Cánh quỷ", "lung", "#5a1420"], ["back_sword", "Kiếm đeo lưng", "lung", "#4a6a9a"], ["banners", "Cờ lệnh", "lung", "#b8302c"], ["pack", "Hòm trúc", "lung", "#a8773f"],
  ["sash", "Đai lưng lụa", "eo", "#b8302c"], ["gourd", "Hồ lô", "eo", "#c98b3c"], ["jade", "Ngọc bội", "eo", "#5fc79a"],
];
export const GEAR_GROUPS: [string, string][] = [["dau", "Trên đầu"], ["mat", "Khuôn mặt"], ["vai", "Cổ và vai"], ["lung", "Sau lưng"], ["eo", "Thắt lưng"]];

export const CAPES: [CapeStyle | null, string][] = [
  [null, "Gấu rách"], ["plain", "Trơn viền màu"], ["royal", "Hoàng gia"], ["feather", "Lông vũ"], ["split", "Đuôi én"], ["bat", "Cánh dơi"], ["flame", "Gấu lửa"], ["star", "Ánh sao"], ["short", "Áo choàng ngắn"],
];

export const gearName = (kind: GearKind) => GEAR.find(([k]) => k === kind)?.[1] ?? kind;
export const gearColor = (g: FilmGear) => g.color ?? GEAR.find(([k]) => k === g.kind)?.[3] ?? "#ffffff";
export const newGear = (kind: GearKind): FilmGear => ({ kind, color: null, size: 1, x: 0, y: 0 });

/** Người que đã có ô Đội nón và Khăn choàng riêng. */
export const gearFor = (mode: FilmCharacter["look"]["mode"]) => GEAR.filter(([k]) => mode === "body" || (k !== "hat" && k !== "scarf"));

// Từ khoá trong vai trò, tính cách, ngoại hình -> phụ kiện hợp. Nhóm đứng trước được ưu tiên.
const IDEAS: [string[], GearKind[]][] = [
  [["ma vương", "ma đầu", "quỷ", "ác ma", "tướng ma", "ma tộc", "yêu quái"], ["demon_wings", "pauldron", "horns"]],
  [["hoàng đế", "đế vương", "nhà vua", "vua", "nữ hoàng", "bệ hạ"], ["crown", "fur", "jade"]],
  [["thiên thần", "thần tiên", "thánh"], ["halo", "wings"]],
  [["nhà sư", "hoà thượng", "hòa thượng", "thiền sư"], ["beads", "gourd"]],
  [["sát thủ", "thích khách", "sát nhân", "ninja"], ["veil", "back_sword", "sash"]],
  [["tướng quân", "tướng", "chiến binh", "giáp"], ["pauldron", "banners", "sash"]],
  [["sư phụ", "trưởng lão", "chưởng môn", "đạo sĩ", "tôn giả", "kiếm tôn", "quân sư"], ["jade_crown", "gourd", "jade"]],
  [["cướp", "hải tặc", "thổ phỉ"], ["eyepatch", "sash", "beads"]],
  [["bí ẩn", "che giấu thân phận", "hai mặt"], ["mask", "jade"]],
  [["thương nhân", "lái buôn", "học trò", "lữ khách", "du hành", "thư sinh"], ["pack", "headband"]],
];

/** Đề xuất nhanh theo hồ sơ, tối đa 3 món. Người dùng bỏ hay đổi tuỳ ý. */
export function suggestGear(c: FilmCharacter): FilmGear[] {
  const text = ` ${`${c.role} ${c.name} ${c.personality} ${c.appearance}`.toLowerCase().normalize("NFC").replace(/[^\p{L}\p{N}]+/gu, " ")} `;
  const has = (w: string) => text.includes(` ${w} `);
  // Hình vẽ đã có sẵn món nào thì không chồng thêm món đó
  const owned: Partial<Record<GearKind, string[]>> = {
    horns: ["sừng"], headband: ["băng trán", "nón", "mũ"], crown: ["vương miện", "nón", "mũ"], jade_crown: ["nón", "mũ", "ngọc quan"], veil: ["che mặt", "bịt mặt"], pauldron: ["giáp vai"], scarf: ["khăn choàng", "khăn quàng"],
  };
  const found = IDEAS.find(([words]) => words.some(has))?.[1] ?? (c.gender === "female" ? ["flower", "sash", "jade"] : ["headband", "sash", "back_sword"]) as GearKind[];
  const fits = found.filter((k) => c.look.mode !== "body" || !(owned[k]?.some(has) || (k === "horns")));
  return fits.slice(0, 3).map(newGear);
}
