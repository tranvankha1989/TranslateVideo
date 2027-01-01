/** Id trong kho vũ khí (WEAPON_LIST ở options.ts), "none" hoặc "guns". */
export type Weapon = string;
/** Kho vũ khí của người dùng: món riêng (đánh theo món gốc), món đã xóa, các cách đánh chọn được. */
export interface Arsenal {
  own: { id: Weapon; name: string; base: Weapon }[];
  hidden: Weapon[];
  styles: Weapon[];
}
export type Emotion = "normal" | "calm" | "angry" | "sad" | "scared" | "surprised";
export type BeatType =
  | "say" | "narrate" | "enter" | "leave" | "fight" | "shoot" | "special" | "finish" | "mob"
  | "fall" | "get_up" | "kneel" | "break_weapon" | "get_weapon" | "awaken" | "calm_down" | "wait"
  | "hurt" | "heal" | "train" | "give" | "act" | "pet";
/** Việc nhỏ nhân vật làm ngoài đánh nhau. */
export type Doing = "look" | "search" | "tend" | "lift" | "ready" | "bow" | "walk" | "shield" | "touch" | "soak" | "tremble" | "hide" | "clench" | "droop";
/** Bước "Luyện tập, phá vật cản": đánh vào vật gì. */
export type Obstacle = "rock" | "door" | "trees" | "fog";
/** Món đồ đưa tận tay. */
export type Item = "shard" | "letter" | "scroll" | "book" | "medicine" | "token" | "stone" | "key" | "food" | "water" | "coin" | "box" | "pouch";
export type Background = "sunset" | "dawn" | "night" | "harbor" | "bamboo" | "snow" | "red" | "abyss" | "ruins" | "storm" | "forest" | "village" | "street" | "camp" | "hall" | "cave" | "peak" | "river" | "desert";
/** Tranh động. */
export type Mural = "demon" | "army" | "seal" | "village" | "burning" | "sect" | "dragon" | "rift" | "relic" | "war" | "omen";
/** Cảnh do nhân vật diễn. */
export type Act = "heroes" | "faceoff" | "duel" | "spell" | "power" | "journey" | "fly" | "train" | "wounded" | "mourn" | "stand";
export type Sign = Mural | Act;
export type Arrival = "sword" | "sky" | "blink" | "leap";
export type Genre = "wuxia" | "action" | "horror" | "comedy" | "drama" | "detective" | "scifi" | "fairy";
export type MusicCue = "none" | "sad" | "tense" | "battle" | "memory" | "epic" | "hope" | "love" | "intro";
export type Point = [number, number];

/** Cách đặt ảnh vào khung: lấy phần nào (0..1) và phóng to bao nhiêu (1..3). */
export interface ImageFrame {
  x: number;
  y: number;
  zoom: number;
}

/** Bài nhạc của người dùng trong một phim. */
export interface FilmSong {
  file: string;
  name: string;
  seconds: number;
}

/** Cách chuyển từ cảnh trước sang cảnh này. */
export type SceneInto = "auto" | "cut" | "dissolve" | "black" | "bridge";

export interface SceneMusic {
  music: MusicCue;
  /** Bài riêng, thay cho nhạc có sẵn. */
  music_file: string | null;
  music_volume: number;
  /** Dồn lên khi đánh, lặng trước đòn quyết định rồi bùng lại. */
  music_follow: boolean;
}

export interface FilmVoice {
  voice_id: string;
  pitch: number;
  speed: number;
}

export type EffectStyle = "lightning" | "fire" | "wind" | "water" | "earth";
export type Element = EffectStyle | "ice" | "poison" | "light" | "dark" | "custom";

export type Move = "beam" | "bolt" | "ball" | "bind" | "sky" | "rain" | "spikes" | "tornado" | "wave" | "slash" | "summon" | "drop" | "clone" | "array";
export type Face = "normal" | "talk" | "closed" | "angry" | "angry_talk" | "sad" | "sad_talk" | "scared" | "surprised";

/** Một hình thái sau khi thức tỉnh. */
export interface FilmForm {
  id: string;
  name: string;
  element: Element;
  /** Kiểu hiệu ứng; null là kiểu vốn có của hệ. */
  style: EffectStyle | null;
  color: string;
  /** Hình riêng; null thì app lấy hình có dấu ấn rồi đổi màu. */
  image: string | null;
  /** Cách tung chiêu; null là theo hệ. */
  move: Move | null;
  /** Diễn giải chiêu tung ra như thế nào. */
  describe: string;
  /** Biểu tượng riêng: làm dấu ấn trên trán và bay quanh người. */
  icon: string | null;
  /** Hình linh thú, thần binh hay cột trận mà chiêu gọi ra. */
  thing: string | null;
}

export type CapeStyle = "plain" | "royal" | "feather" | "split" | "bat" | "flame" | "star" | "short";
export type GearKind =
  | "crown" | "jade_crown" | "headband" | "hat" | "horns" | "halo" | "flower" | "mask" | "eyepatch" | "veil" | "scarf" | "beads" | "fur" | "pauldron"
  | "wings" | "demon_wings" | "back_sword" | "banners" | "pack" | "sash" | "gourd" | "jade";

/** Một món phụ kiện; color null là màu gốc, x và y là độ lệch so với chỗ vốn có. */
export interface FilmGear {
  kind: GearKind;
  color: string | null;
  size: number;
  x: number;
  y: number;
}

export type Angle = "front" | "back" | "low" | "high";

/** Thú cưng đi theo nhân vật; chưa có hình thì chỉ có trong kịch bản. */
/** Chiêu của thú cưng: đánh địch, che chắn cho chủ hoặc chữa thương. */
export interface PetSkill {
  id: string;
  name: string;
  does: "attack" | "guard" | "heal";
  element: Element;
  style: EffectStyle | null;
  color: string;
  move: Move | null;
  describe: string;
}

export interface FilmPet {
  name: string;
  way: "run" | "fly" | "shoulder";
  describe: string;
  image: string | null;
  size: number;
  skills: PetSkill[];
  /** Có mặt từ tập mấy. */
  since: number;
}

export interface FilmLook {
  pet?: FilmPet | null;
  mode: "design" | "head" | "body";
  size: "adult" | "child";
  color: string;
  hat: boolean;
  hair: "none" | "white" | "spiky" | "top" | "fire";
  hair_color: string;
  beard: boolean;
  scarf: string | null;
  head_image: string | null;
  body_image: string | null;
  /** Màu áo choàng app tự vẽ; null là không có. */
  cape: string | null;
  /** null là gấu rách. */
  cape_style: CapeStyle | null;
  cape_trim: string | null;
  gear: FilmGear[];
  /** Hình có dấu ấn, dùng chung cho các hình thái. */
  awake_image: string | null;
  forms: FilmForm[];
  joints: Record<string, Point>;
  /** Các nét mặt thay cho cái đầu của hình toàn thân. */
  faces: Partial<Record<Face, string>>;
  /** Hình các góc quay: chính diện, sau lưng, máy thấp, máy cao. */
  angles: Partial<Record<Angle, string>>;
  /** Các góc quay được vẽ theo hình toàn thân nào. */
  angles_of: string | null;
}

export interface FilmCharacter {
  id: string;
  name: string;
  personality: string;
  appearance: string;
  address: string;
  status: string;
  /** Viết tự do. */
  role: string;
  /** Để chọn giọng; trống thì app đoán. */
  gender: "" | "male" | "female";
  /** Trống thì tự nhận theo lời ghi ở status. */
  condition: "" | Known;
  weapon: Weapon;
  look: FilmLook;
  voice: FilmVoice;
  /** Người dùng tự chọn giọng này; null là phim làm từ bản cũ. */
  own_voice: boolean | null;
}

export type Known = "alive" | "hurt" | "dead" | "missing";

export interface VoiceSuggestion {
  id: string;
  voice: FilmVoice;
  why: string;
  /** Người này đang dùng giọng do người dùng tự chọn. */
  own: boolean;
}

export interface WeaponSuggestion {
  id: string;
  weapon: Weapon;
  why: string;
}

/** Hồ sơ đọc từ file; mục trống là file không nhắc tới. */
export interface CharacterDraft {
  name: string;
  role: string;
  gender: "" | "male" | "female";
  size: "" | "adult" | "child";
  personality: string;
  appearance: string;
  address: string;
  status: string;
  weapon: Weapon | null;
  pet: FilmPet | null;
  forms: FilmForm[];
}

export type Sound =
  | "thunder" | "gale" | "rock" | "boom" | "clang" | "drum" | "step" | "splash" | "wolf" | "dog" | "owl" | "crow" | "rooster" | "horse" | "gallop" | "wings" | "bats"
  | "ghost" | "zombie" | "roar" | "growl" | "laugh" | "scream" | "baby" | "door" | "gong" | "bell" | "heart" | "quake" | "dark" | "glow";
export type Ambient = "birds" | "insects" | "frogs" | "stream" | "falls" | "sea" | "leaves" | "breeze" | "cave" | "crowd" | "fire" | "spooky";

/** Một chỗ nên sửa trong lời, kèm câu thay thế. */
export interface ProofItem {
  beat_id: string;
  kind: "spelling" | "unclear" | "name" | "promise" | "style" | "sound";
  problem: string;
  old: string;
  text: string;
  sound: Sound | null;
}

export type FightMood = "even" | "test" | "crush" | "comeback" | "guard" | "fury" | "mercy";
export type Death = "pierce" | "behead" | "halve" | "flash" | "flash_halve" | "slain" | "clone";

export interface FilmBeat {
  id: string;
  type: BeatType;
  who: string | null;
  target: string | null;
  text: string;
  emotion: Emotion;
  side: "left" | "right";
  run: boolean;
  weapon: Weapon;
  result: "hit" | "miss" | "block" | null;
  shots: number;
  length: "short" | "long";
  /** Tình thế của trận đánh; null là app tự hiểu theo câu chuyện. */
  mood?: FightMood | null;
  /** Đòn quyết định: người trúng đòn chết ngay ở đây, và chết kiểu gì; null là chỉ bị đánh gục. */
  death?: Death | null;
  seconds: number;
  /** Tiếng động vang lên trong khoảng lặng. */
  sound: Sound | null;
  /** Hình thái khi thức tỉnh. */
  form: string | null;
  take: number;
  /** Cách tới hoặc rời đi; null là đi bộ. */
  how: Arrival | null;
  /** Đưa đồ: món đồ nào. */
  item: Item | null;
  /** Bước "Làm việc": việc gì. */
  doing: Doing | null;
  /** "Đi tiếp": đi về phía nào; null là theo hướng của cả chuyến đi. */
  way: "left" | "right" | null;
  /** Tung chưởng: ai lao ra đỡ thay cho đối thủ. */
  shield: string | null;
  /** Đánh vào vật gì; null là app tự hiểu theo lời thoại. */
  obstacle: Obstacle | null;
  /** Tung chưởng: trúng cả nhóm đứng quanh đối thủ. */
  area: boolean;
  /** Các hình chiếu lần lượt trong lời kể; trống thì giữ cảnh đang có. */
  pics: Picture[];
  /** Khung vẽ: lời tả từng hình cho máy vẽ, theo thứ tự thời gian. */
  frames?: string[];
}

export interface Picture {
  place: Background | null;
  /** Điều diễn ra ở nơi đó: một bức tranh động, hoặc nhân vật diễn. */
  sign: Sign | null;
  /** Người diễn; null thì app lấy nhân vật của phim. */
  who: string | null;
  target: string | null;
  /** Ảnh của người dùng, thay cho tất cả mục trên. */
  image: string | null;
  image_frame: ImageFrame | null;
}

export type Air = "wind" | "snow" | "leaves" | "petals" | "fog" | "thunder" | "embers" | "fireflies" | "dust";

export interface FilmScene extends SceneMusic {
  id: string;
  title: string;
  context: string;
  background: Background;
  background_image: string | null;
  /** Nơi riêng của phim; trống là nơi có sẵn ghi ở background. */
  place?: string | null;
  background_frame: ImageFrame | null;
  rain: boolean;
  prop: "none" | "burning_temple";
  air: Air[];
  /** Người dùng tự chọn hiệu ứng, không theo lời tả nữa. */
  air_own: boolean;
  /** Tiếng nền suốt cảnh; null là app tự chọn, danh sách rỗng là không có. */
  ambient: Ambient[] | null;
  into: SceneInto;
  caption: string;
  beats: FilmBeat[];
  approved_hash: string;
}

export interface ReviewNote {
  scene_id: string;
  severity: "high" | "low";
  problem: string;
  fix: string;
  /** Lỗi có sẵn từ trước, lần này mới thấy: không trừ điểm */
  late?: boolean;
}

export interface FilmEpisode {
  id: string;
  title: string;
  idea: string;
  summary: string;
  /** Nguyên văn kịch bản nhập từ file. */
  source: string;
  minutes: number;
  /** Máy vẽ AI vẽ từng khung hình thay cho cách dựng có khớp cử động. */
  painted: boolean;
  title_card: boolean;
  soft_end: boolean;
  /** Chữ hiện lúc khép tập, trống là không hiện. */
  end_text: string;
  subtitles: boolean;
  /** Giọng đọc luôn là tiếng Việt, phụ đề chọn riêng. */
  sub_lang: "vi" | "en";
  /** Cỡ phụ đề, phần trăm. */
  sub_size: number;
  /** Chỗ đặt phụ đề: phần trăm từ mép trên tới giữa dòng chữ; 0 là chỗ mặc định. */
  sub_pos: number;
  /** Câu tiếng Việt (đã gộp khoảng trắng) và phụ đề tiếng Anh của nó. */
  english: Record<string, string>;
  scenes: FilmScene[];
  review: { score: number; verdict: string; notes: ReviewNote[]; ruler?: number; change?: string } | null;
  proof: { items: ProofItem[] } | null;
  output: { seconds: number; created_at: string } | null;
}

export interface FilmCard {
  id: string;
  name: string;
  story: string;
  updated_at: string;
  characters: number;
  episodes: number;
  finished: number;
  cover_url: string | null;
  /** Một câu cho biết phim làm tới đâu, ví dụ "Đang ở Tập 3: đã dựng 4/12 cảnh". */
  progress: string;
  folder: string;
  /** Người dùng tự chọn thư mục, không nằm ở chỗ mặc định. */
  own_folder: boolean;
  /** Không thấy thư mục của phim: ổ đĩa đã rút hoặc thư mục bị dời. */
  missing: boolean;
}

export interface FoundEpisode {
  title: string;
  scenes: number;
  approved: number;
  rendered: number;
  has_source: boolean;
  finished: boolean;
}

/** Phim tìm thấy trong một thư mục, chưa chắc đã có trong danh sách. */
export interface FoundFilm extends FilmCard {
  state: "new" | "known" | "copy";
  list: FoundEpisode[];
}

/** Lồng tiếng: mỗi người một giọng. Thuyết minh: một giọng đọc hết. */
export type VoiceMode = "dub" | "narration";

export type Aspect = "landscape" | "portrait";
export type Corner = "tl" | "tr" | "bl" | "br";
/** random: logo tự đổi góc trong lúc phim chạy. */
export type LogoPlace = Corner | "random";

/** Logo bản quyền in lên mọi tập khi ghép. */
export interface FilmLogo {
  file: string;
  corner: LogoPlace;
  /** Phần trăm bề ngang phim. */
  size: number;
  opacity: number;
}

/** Lời mời bấm thích, đăng ký ở cuối mỗi tập. */
export interface FilmOutro {
  title: string;
  text: string;
  /** Người kể đọc lời mời thành tiếng. */
  voiced: boolean;
}

/** Một nơi của phim, do AI viết kịch bản thiết kế. */
export interface FilmPlaceDraft {
  id: string;
  name: string;
  text: string;
  prompt: string;
  inside: boolean;
}

export interface ScenerySlot {
  hour: "any" | "day" | "dusk" | "night";
  label: string;
  /** Bao nhiêu cảnh cần bức này. */
  scenes: number;
  image: string | null;
  prompt: string;
  /** Vẽ lại đúng nơi của bức đầu vào giờ khác: phải đính kèm bức đầu. */
  again: boolean;
  /** Đã có tranh, hoặc app tự chỉnh được từ bức khác giờ. */
  covered: boolean;
}

export interface SceneryPlace {
  id: string;
  name: string;
  text: string;
  scenes: number;
  /** Nơi này nằm ở những cảnh nào. */
  where: string;
  slots: ScenerySlot[];
}

export interface FilmBase {
  id: string;
  name: string;
  story: string;
  threads: string[];
  narrator: FilmVoice;
  voice_mode: VoiceMode;
  /** Khổ phim: ngang 16:9 hoặc dọc 9:16. */
  aspect: Aspect;
  genre: Genre;
  songs: FilmSong[];
  logo: FilmLogo | null;
  outro: FilmOutro | null;
  characters: FilmCharacter[];
  places: { id: string; name: string }[];
}

export interface EpisodeCard {
  id: string;
  title: string;
  idea: string;
  summary: string;
  minutes: number;
  scenes: number;
  approved: number;
  rendered: number;
  has_source: boolean;
  output_url: string | null;
}

export interface FilmOverview extends FilmBase, Pick<FilmCard, "updated_at" | "progress" | "folder" | "own_folder"> {
  episodes: EpisodeCard[];
  /** Mỗi nhân vật có mặt trong những tập số mấy. */
  seen: Record<string, number[]>;
}

/** Nơi chốn và hoạt cảnh hợp với một câu hay một cảnh. */
export interface Related {
  places: Background[];
  signs: Sign[];
}

export interface PanelImage {
  url: string;
  /** Vị trí đầu từng người trong khung (0..1), để đặt bong bóng thoại. */
  heads: Record<string, Point>;
}

/** Một khung hình do máy vẽ AI vẽ. */
export interface FrameImage {
  id: string;
  /** Thuộc bước nào; trống là hình mở cảnh. */
  beat: string;
  url: string | null;
  /** Ảnh người dùng tự chọn, không vẽ lại được. */
  own: boolean;
  /** Dáng người trên nền trơn, chỉ để diễn trận đánh. */
  prop: boolean;
}

export interface SceneState {
  id: string;
  approved: boolean;
  panels_ready: boolean;
  panels: Record<string, PanelImage>;
  /** Chỉ có ở tập vẽ bằng AI: mọi khung của cảnh theo thứ tự chiếu. */
  frames: FrameImage[] | null;
  video_url: string | null;
  seconds: number;
  /** Độ dài ước tính theo kịch bản, tính bằng giây. */
  guess: number;
  has_old_video: boolean;
  /** Video dựng bằng bản app cũ: vẫn dùng được, dựng lại thì có hình mới. */
  old_look: boolean;
  /** Ai bị thương lúc vào cảnh, mức 1..3. */
  wounds: Record<string, number>;
  weapons: Record<string, Weapon>;
  /** Những người vào cảnh khi đang thức tỉnh, kèm id hình thái. */
  awake: Record<string, string>;
}

/** Nơi trong tập còn thiếu tranh nền. */
export interface UnpaintedPlace {
  id: string;
  name: string;
  /** Số thứ tự các cảnh cần tranh. */
  scenes: number[];
  /** Tập trước chưa từng tới. */
  new: boolean;
}

export interface EpisodeView {
  project: FilmBase;
  number: number;
  episode: FilmEpisode;
  states: SceneState[];
  /** Chưa có mặt ở tập nào trước đó. owner: thú cưng của ai. */
  newcomers: { name: string; owner: string | null }[];
  unpainted: UnpaintedPlace[];
  review_stale: boolean;
  /** Lời hiện tại đã được soát. */
  proofed: boolean;
  output_url: string | null;
  output_stale: boolean;
}

export interface WrapUp {
  summary: string;
  characters: { id: string; status: string; condition: "" | Known }[];
  threads: string[];
}

/** Cách AI chia file kịch bản, chờ người dùng xem lại. */
export interface ImportPlan {
  minutes: number;
  by_headings: boolean;
  episodes: { title: string; summary: string; length: number }[];
  characters: { name: string; personality: string }[];
  left_out: string[];
}

export interface FilmJob {
  id: string;
  kind: "ai" | "import" | "panels" | "frames" | "render" | "join" | "draw";
  project_id: string;
  episode_id: string;
  scene_ids: string[];
  scene_id: string;
  status: "queued" | "running" | "done" | "error" | "cancelled";
  label: string;
  progress: number;
  /** Vẽ truyện tranh: mỗi cảnh đã xong mấy phần (0..1). */
  drawn: Record<string, number>;
  error: string;
  result: WrapUp | DrawSample | null;
  /** Không kết nối được máy vẽ nào: việc đang dừng, chờ người dùng chọn. */
  ask: { tried: { host: string; reason: string }[]; local: LocalDraw } | null;
}

export interface LocalDraw {
  ok: boolean;
  reason: string;
  installed: boolean;
  download_gb: number;
  seconds: number;
}

export interface DrawSample {
  url: string;
  host: string;
  seconds: number;
}

/** Điều cần nhớ sau một tập để tập sau nối đúng. */
export interface EpisodeMemory {
  characters: WrapUp["characters"];
  threads: string[] | null;
}

/** Tập đã qua, đưa vào câu lệnh cho AI ngoài. guess là tóm tắt app ghép tạm khi chưa có. */
export interface PastEpisode {
  id: string;
  number: number;
  title: string;
  summary: string;
  guess: string;
}

/** Kịch bản đọc được từ câu trả lời của AI ngoài, chưa lưu. */
export interface ScriptDraft {
  title: string;
  summary: string;
  scenes: FilmScene[];
  memory: EpisodeMemory | null;
  skipped: { line: string; why: string }[];
  /** Chỗ app tự hiểu thêm hoặc đổi cho hợp truyện. */
  notes: string[];
  /** Lỗi logic app tự soát, để gửi lại cho AI đã viết. */
  problems: string[];
  /** Nơi mới kịch bản khai thêm. */
  places: FilmPlaceDraft[];
  /** Nơi sẽ thiếu tranh nếu dùng kịch bản này. */
  unpainted: UnpaintedPlace[];
  seconds: number;
}

export type AiAction = "write" | "rewrite_scene" | "rewrite_beat" | "fix" | "polish" | "illustrate" | "extend" | "review" | "wrap_up" | "translate" | "proof";
