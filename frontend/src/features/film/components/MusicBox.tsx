import { useRef, useState } from "react";
import { toast } from "sonner";
import { audioSrc, musicApi } from "@/features/music/api";
import type { MusicTrack } from "@/features/music/types";
import { filmApi } from "../api";
import { formatSeconds, MUSIC } from "../options";
import type { FilmSong, MusicCue, SceneMusic } from "../types";
import { Btn, Check, Confirm, Field, Modal, Select } from "./ui";

interface MusicBoxProps {
  projectId: string;
  episodeId: string;
  sceneId: string;
  songs: FilmSong[];
  value: SceneMusic;
  /** Cảnh đã có video thì mới nghe thử cùng nhạc được. */
  hasVideo: boolean;
  disabled: boolean;
  onChange: (patch: Partial<SceneMusic>) => void;
  onAll: (music: SceneMusic) => void;
  /** Danh sách nhạc của phim vừa đổi. */
  onSongs: () => Promise<unknown>;
}

const isMusic = (v: string): v is MusicCue => v in MUSIC;

/** Nhạc nền của một cảnh: nhạc có sẵn hoặc bài riêng. */
export function MusicBox({ projectId, episodeId, sceneId, songs, value, hasVideo, disabled, onChange, onAll, onSongs }: MusicBoxProps) {
  const [busy, setBusy] = useState("");
  const [tracks, setTracks] = useState<MusicTrack[] | null>(null);
  const [heard, setHeard] = useState("");
  const [removing, setRemoving] = useState(false);
  const file = useRef<HTMLInputElement>(null);
  const song = songs.find((m) => m.file === value.music_file);
  const silent = !song && value.music === "none";
  const music: SceneMusic = { music: value.music, music_file: value.music_file, music_volume: value.music_volume, music_follow: value.music_follow };

  const run = async (name: string, work: () => Promise<void>) => {
    setBusy(name);
    try {
      await work();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy("");
    }
  };
  const add = (from: File | { track_id: string }) =>
    run("add", async () => {
      const got = await filmApi.addSong(projectId, from);
      await onSongs();
      onChange({ music_file: got.file });
      setTracks(null);
      toast.success(`Đã thêm bài "${got.name}" vào phim.`);
    });

  return (
    <div className="flex flex-col gap-3">
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 items-end">
        <Field label="Nhạc nền của cảnh">
          <Select
            disabled={disabled}
            value={song ? song.file : value.music}
            options={[
              ...(Object.entries(MUSIC) as [string, string][]).map(([v, label]) => ({ value: v, label })),
              ...songs.map((m) => ({ value: m.file, label: `♪ ${m.name} (${formatSeconds(m.seconds)})` })),
            ]}
            onChange={(v) => onChange(isMusic(v) ? { music: v, music_file: null } : { music_file: v })}
          />
        </Field>
        <Field label={`Âm lượng nhạc ${Math.round(value.music_volume * 100)}%`}>
          <input type="range" min={0} max={200} step={10} disabled={disabled || silent} value={Math.round(value.music_volume * 100)} className="accent-primary h-10" onChange={(e) => onChange({ music_volume: Number(e.target.value) / 100 })} />
        </Field>
      </div>
      <Check checked={value.music_follow} onChange={(music_follow) => !disabled && onChange({ music_follow })}>Bám cao trào: dồn lên khi đánh, lặng đi trước đòn quyết định rồi bùng lại</Check>
      <div className="flex flex-wrap gap-2">
        <input ref={file} type="file" accept="audio/*,.mp3,.wav,.m4a,.flac,.ogg" className="hidden" onChange={(e) => { const f = e.target.files?.[0]; if (f) void add(f); e.target.value = ""; }} />
        <Btn icon="upload" busy={busy === "add"} disabled={disabled} onClick={() => file.current?.click()}>Tải nhạc của bạn</Btn>
        <Btn icon="library_music" busy={busy === "list"} disabled={disabled} onClick={() => run("list", async () => setTracks((await musicApi.tracks()).tracks.filter((t) => t.status === "completed" && t.audio_url)))}>Lấy từ Tạo nhạc</Btn>
        {song && <Btn tone="ghost" icon="delete" disabled={disabled} onClick={() => setRemoving(true)}>Xoá bài này khỏi phim</Btn>}
        <Btn icon="headphones" busy={busy === "hear"} disabled={!hasVideo} title={hasVideo ? undefined : "Dựng video cảnh này trước đã"} onClick={() => run("hear", async () => setHeard((await filmApi.sceneWithMusic(projectId, episodeId, sceneId, music)).url))}>
          {busy === "hear" ? "Đang trộn nhạc…" : "Nghe cùng nhạc"}
        </Btn>
        <Btn tone="ghost" icon="select_all" disabled={disabled} onClick={() => { onAll(music); toast.success("Mọi cảnh trong tập đã dùng nhạc này."); }}>Dùng cho cả tập</Btn>
      </div>
      <p className="text-xs text-on-surface-variant leading-relaxed">Video từng cảnh chưa có nhạc, nhạc vào khi ghép phim; muốn nghe trước thì bấm Nghe cùng nhạc. Đổi nhạc không phải dựng lại cảnh, chỉ cần ghép phim lại. Dùng bài của người khác thì video có thể bị nhắc bản quyền khi đăng.</p>

      {heard && (
        <Modal title="Nghe cùng nhạc nền" wide onClose={() => setHeard("")}>
          <video src={heard} controls autoPlay className="mx-auto max-h-[70vh] max-w-full rounded-xl bg-black" />
        </Modal>
      )}
      {tracks && (
        <Modal title="Bài đã làm ở trang Tạo nhạc" onClose={() => setTracks(null)}>
          <div className="flex flex-col gap-3">
            {!tracks.length && <p className="text-sm text-on-surface-variant">Chưa có bài nào làm xong. Sang trang Tạo nhạc làm một bài không lời rồi quay lại đây nhé.</p>}
            {tracks.map((t) => (
              <article key={t.id} className="flex flex-col gap-2 rounded-xl border border-white/10 bg-white/5 p-4">
                <div className="flex items-center gap-3">
                  <span className="flex-1 min-w-0 truncate text-sm font-medium text-on-surface" title={t.title}>{t.title || "Bài hát"}</span>
                  <Btn tone="primary" icon="add" disabled={busy === "add"} onClick={() => add({ track_id: t.id })}>Dùng bài này</Btn>
                </div>
                <audio controls preload="none" src={audioSrc(t.audio_url!)} className="w-full h-10" />
              </article>
            ))}
          </div>
        </Modal>
      )}
      {removing && song && (
        <Confirm
          title={`Xoá bài "${song.name}"?`}
          text="Bài nhạc bị xoá khỏi phim này. Cảnh nào đang dùng nó sẽ quay về nhạc có sẵn. File gốc của bạn không bị ảnh hưởng."
          action="Xoá bài nhạc"
          onYes={() => void run("add", async () => { onChange({ music_file: null }); await filmApi.removeSong(projectId, song.file); await onSongs(); })}
          onClose={() => setRemoving(false)}
        />
      )}
    </div>
  );
}
