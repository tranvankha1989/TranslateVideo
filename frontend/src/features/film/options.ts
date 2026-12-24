import type { Background, BeatType, Emotion, FilmBeat, FilmCharacter, FilmScene, MusicCue, Weapon } from "./types";

export const BACKGROUNDS: Record<Background, string> = {
  sunset: "Vịnh đá hoàng hôn",
  dawn: "Bình minh trên vịnh",
  night: "Đêm trăng",
  harbor: "Bến thuyền đêm",
  bamboo: "Rừng trúc",
  snow: "Núi tuyết",
  red: "Trời đỏ máu",
};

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
  wait: { label: "Khoảng lặng", icon: "hourglass_empty" },
};

export const NEEDS_TARGET: BeatType[] = ["say", "fight", "shoot", "special", "finish"];
export const NO_ACTOR: BeatType[] = ["narrate", "wait"];

const newId = (prefix: string) => `${prefix}_${crypto.randomUUID().replace(/-/g, "").slice(0, 8)}`;

export function newBeat(type: BeatType, who: string | null, target: string | null): FilmBeat {
  return {
    id: newId("b"), type, text: "", emotion: "normal", side: "left", run: false, shots: 5, length: "short", seconds: 1.2, take: 0,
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
    id: newId("nv"), name: "", personality: "", address: "", status: "", weapon: "none",
    look: {
      mode: "design", size: "adult", color: colors[index % colors.length], hat: false, hair: "none", hair_color: "#dedee6",
      beard: false, scarf: null, head_image: null, body_image: null, joints: {},
    },
    voice: { voice_id: voiceId, pitch: 0, speed: 1 },
  };
}

/** Câu tả ngắn hành động của một bước, đặt dưới khung tranh. */
export function describeBeat(b: FilmBeat, name: (id: string | null) => string): string {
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
    case "wait": return `Khoảng lặng ${b.seconds} giây`;
  }
}

export function formatSeconds(s: number): string {
  const n = Math.round(s);
  return `${Math.floor(n / 60)}:${String(n % 60).padStart(2, "0")}`;
}
