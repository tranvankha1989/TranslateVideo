export type Weapon = "none" | "sword" | "broken" | "staff" | "guns";
export type Emotion = "normal" | "calm" | "angry" | "sad" | "scared" | "surprised";
export type BeatType =
  | "say" | "narrate" | "enter" | "leave" | "fight" | "shoot" | "special" | "finish"
  | "fall" | "get_up" | "kneel" | "break_weapon" | "get_weapon" | "wait";
export type Background = "sunset" | "dawn" | "night" | "harbor" | "bamboo" | "snow" | "red";
export type MusicCue = "none" | "sad" | "tense" | "battle" | "memory" | "epic" | "hope";
export type Point = [number, number];

export interface FilmVoice {
  voice_id: string;
  pitch: number;
  speed: number;
}

export interface FilmLook {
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
  joints: Record<string, Point>;
}

export interface FilmCharacter {
  id: string;
  name: string;
  personality: string;
  address: string;
  status: string;
  weapon: Weapon;
  look: FilmLook;
  voice: FilmVoice;
}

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
  seconds: number;
  take: number;
}

export interface FilmScene {
  id: string;
  title: string;
  context: string;
  background: Background;
  background_image: string | null;
  rain: boolean;
  prop: "none" | "burning_temple";
  caption: string;
  music: MusicCue;
  beats: FilmBeat[];
  approved_hash: string;
}

export interface ReviewNote {
  scene_id: string;
  severity: "high" | "low";
  problem: string;
  fix: string;
}

export interface FilmEpisode {
  id: string;
  title: string;
  idea: string;
  summary: string;
  title_card: boolean;
  subtitles: boolean;
  scenes: FilmScene[];
  review: { score: number; verdict: string; notes: ReviewNote[] } | null;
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
}

export interface FilmBase {
  id: string;
  name: string;
  story: string;
  threads: string[];
  narrator: FilmVoice;
  characters: FilmCharacter[];
}

export interface EpisodeCard {
  id: string;
  title: string;
  idea: string;
  summary: string;
  scenes: number;
  approved: number;
  rendered: number;
  output_url: string | null;
}

export interface FilmOverview extends FilmBase {
  episodes: EpisodeCard[];
}

export interface PanelImage {
  url: string;
  /** Vị trí đầu từng người trong khung (0..1), để đặt bong bóng thoại. */
  heads: Record<string, Point>;
}

export interface SceneState {
  id: string;
  approved: boolean;
  panels_ready: boolean;
  panels: Record<string, PanelImage>;
  video_url: string | null;
  seconds: number;
  has_old_video: boolean;
  weapons: Record<string, Weapon>;
}

export interface EpisodeView {
  project: FilmBase;
  number: number;
  episode: FilmEpisode;
  states: SceneState[];
  review_stale: boolean;
  output_url: string | null;
  output_stale: boolean;
}

export interface WrapUp {
  summary: string;
  characters: { id: string; status: string }[];
  threads: string[];
}

export interface FilmJob {
  id: string;
  kind: "ai" | "panels" | "render" | "join";
  project_id: string;
  episode_id: string;
  scene_ids: string[];
  scene_id: string;
  status: "queued" | "running" | "done" | "error" | "cancelled";
  label: string;
  progress: number;
  error: string;
  result: WrapUp | null;
}

export type AiAction = "write" | "rewrite_scene" | "fix" | "review" | "wrap_up";
