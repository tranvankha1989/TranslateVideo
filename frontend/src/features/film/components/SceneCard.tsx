import { useRef, useState } from "react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { filmApi } from "../api";
import { BACKGROUNDS, BEATS, formatSeconds, formNameOf, MUSIC, newBeat, WEAPONS } from "../options";
import type { BeatType, FilmBase, FilmBeat, FilmJob, FilmScene, PanelImage, ReviewNote, SceneState } from "../types";
import { ComicPanel } from "./ComicPanel";
import { Btn, Check, Confirm, Field, Icon, inputClass, Progress, Select } from "./ui";

interface SceneCardProps {
  number: number;
  count: number;
  project: FilmBase;
  scene: FilmScene;
  state?: SceneState;
  lastPanels: Record<string, PanelImage>;
  notes: ReviewNote[];
  aiJob: FilmJob | null;
  renderJob: FilmJob | null;
  onChange: (patch: Partial<FilmScene>) => void;
  onMove: (by: -1 | 1) => void;
  onRemove: () => void;
  onApprove: (approved: boolean) => void;
  onRewrite: (wish: string) => Promise<boolean>;
  onRender: () => void;
}

const ADDABLE = Object.entries(BEATS) as [BeatType, { label: string; icon: string }][];

export function SceneCard(props: SceneCardProps) {
  const { number, count, project, scene, state, lastPanels, notes, aiJob, renderJob, onChange } = props;
  const [showVideo, setShowVideo] = useState(false);
  const [adding, setAdding] = useState(false);
  const [settings, setSettings] = useState(!scene.beats.length);
  const [wish, setWish] = useState<string | null>(null);
  const [removing, setRemoving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const file = useRef<HTMLInputElement>(null);

  const locked = !!aiJob;
  const rewriting = aiJob?.scene_ids.includes(scene.id) ?? false;
  const rendering = renderJob?.scene_id === scene.id && renderJob.status === "running";
  const waiting = !rendering && !!renderJob?.scene_ids.includes(scene.id) && !state?.video_url;
  const approved = !!state?.approved;
  const video = state?.video_url;
  const armed = Object.entries(state?.weapons ?? {}).filter(([, w]) => w !== "none");
  const awake = Object.entries(state?.awake ?? {});
  const nameOf = (id: string) => project.characters.find((c) => c.id === id)?.name ?? "?";

  const setBeat = (id: string, patch: Partial<FilmBeat>) => onChange({ beats: scene.beats.map((b) => (b.id === id ? { ...b, ...patch } : b)) });
  const move = (i: number, by: number) => {
    const beats = [...scene.beats];
    [beats[i], beats[i + by]] = [beats[i + by], beats[i]];
    onChange({ beats });
  };
  const add = (type: BeatType) => {
    const talk = [...scene.beats].reverse().find((b) => b.who);
    const who = talk?.target ?? talk?.who ?? project.characters[0]?.id ?? null;
    const target = (talk && talk.who !== who ? talk.who : project.characters.find((c) => c.id !== who)?.id) ?? null;
    onChange({ beats: [...scene.beats, newBeat(type, who, target)] });
    setAdding(false);
  };
  const upload = async (f?: File) => {
    if (!f) return;
    setUploading(true);
    try {
      onChange({ background_image: (await filmApi.upload(project.id, "background", f)).file });
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setUploading(false);
    }
  };

  return (
    <section id={scene.id} className="glass-card rounded-2xl border border-white/5 p-4 md:p-6 flex flex-col gap-4 scroll-mt-32">
      <header className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <span className="size-10 rounded-full bg-primary/15 text-primary font-bold flex items-center justify-center shrink-0">{number}</span>
        <input
          value={scene.title}
          maxLength={120}
          readOnly={locked}
          placeholder={`Cảnh ${number}`}
          aria-label={`Tên cảnh ${number}`}
          onChange={(e) => onChange({ title: e.target.value })}
          className="flex-1 min-w-40 bg-transparent text-lg font-semibold text-on-surface rounded-lg px-2 py-1 border border-transparent hover:border-white/10 focus:border-primary focus:outline-none"
        />
        <div className="flex flex-wrap items-center gap-2">
          {video && (
            <Btn icon={showVideo ? "auto_stories" : "play_circle"} onClick={() => setShowVideo((v) => !v)}>
              {showVideo ? "Xem truyện tranh" : `Xem video ${formatSeconds(state!.seconds)}`}
            </Btn>
          )}
          <Btn
            tone={approved ? "good" : "soft"}
            icon={approved ? "check_circle" : "radio_button_unchecked"}
            disabled={locked}
            title={approved ? "Bấm để bỏ duyệt" : "Đánh dấu là bạn đã xem và đồng ý với cảnh này"}
            onClick={() => props.onApprove(!approved)}
          >
            {approved ? "Đã duyệt" : "Duyệt cảnh"}
          </Btn>
          {!video && (
            <Btn tone="primary" icon="movie" disabled={!approved || !!renderJob || locked} title={approved ? undefined : "Duyệt cảnh trước đã"} onClick={props.onRender}>
              {state?.has_old_video ? "Dựng lại" : "Dựng video"}
            </Btn>
          )}
        </div>
      </header>

      {(rendering || waiting || rewriting) && (
        <div className="flex flex-col gap-2 rounded-xl bg-primary/5 border border-primary/20 p-3">
          <p className="text-sm text-on-surface">{rewriting ? aiJob!.label : rendering ? renderJob!.label : "Đang chờ tới lượt dựng"}</p>
          {(rewriting || rendering) && <Progress value={(rewriting ? aiJob! : renderJob!).progress} />}
        </div>
      )}
      {state?.has_old_video && !rendering && !waiting && (
        <p className="text-sm text-amber-200">Cảnh này đã sửa sau lần dựng trước, cần dựng lại. Các cảnh khác không bị ảnh hưởng.</p>
      )}
      {notes.map((n, i) => (
        <p key={i} className={cn("rounded-lg border px-3 py-2 text-sm leading-relaxed", n.severity === "high" ? "border-amber-400/30 bg-amber-400/10 text-amber-100" : "border-white/10 bg-white/5 text-on-surface-variant")}>
          <b>{n.late ? "Mới phát hiện, không trừ điểm:" : "Góp ý:"}</b> {n.problem} {n.fix && <span className="opacity-80">Gợi ý: {n.fix}</span>}
        </p>
      ))}

      <div className="flex flex-col gap-3">
        <div className="flex flex-wrap items-start gap-2">
          <textarea
            value={scene.context}
            readOnly={locked}
            maxLength={800}
            rows={2}
            aria-label="Ngữ cảnh"
            placeholder="Ngữ cảnh: ở đâu, ai đang làm gì…"
            onChange={(e) => onChange({ context: e.target.value })}
            className={cn(inputClass, "flex-1 min-w-64 resize-y")}
          />
          <Btn icon="ink_pen" tone={wish !== null ? "good" : "soft"} disabled={locked} onClick={() => setWish((w) => (w === null ? "" : null))}>Tả lại cảnh này</Btn>
          <Btn icon="landscape" aria-expanded={settings} onClick={() => setSettings((v) => !v)}>Bối cảnh</Btn>
        </div>
        {wish !== null && (
          <div className="flex flex-col gap-3 rounded-xl border border-emerald-400/20 bg-emerald-500/5 p-4">
            <Field label="Bạn muốn cảnh này diễn ra thế nào?" hint="AI viết lại riêng cảnh này theo lời tả, các cảnh khác giữ nguyên.">
              <textarea
                autoFocus
                rows={3}
                value={wish}
                maxLength={3000}
                className={inputClass}
                placeholder="Ví dụ: trời tuyết, sư phụ bất ngờ xuất hiện cứu Khôi, nói ít thôi và đánh dài hơn"
                onChange={(e) => setWish(e.target.value)}
              />
            </Field>
            <div className="flex gap-2">
              <Btn tone="primary" icon="auto_awesome" disabled={!wish.trim() || locked} onClick={async () => { if (await props.onRewrite(wish)) setWish(null); }}>Viết lại cảnh</Btn>
              <Btn onClick={() => setWish(null)}>Thôi</Btn>
            </div>
          </div>
        )}
        {settings && (
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 rounded-xl border border-white/10 p-4">
            <Field label="Nơi chốn">
              <Select disabled={locked || !!scene.background_image} value={scene.background} options={BACKGROUNDS} onChange={(background) => onChange({ background })} />
            </Field>
            <Field label="Nhạc nền của cảnh" hint="Chỉ nghe thấy sau khi ghép cả tập.">
              <Select disabled={locked} value={scene.music} options={MUSIC} onChange={(music) => onChange({ music })} />
            </Field>
            <Field label="Chữ hiện đầu cảnh">
              <input className={inputClass} readOnly={locked} value={scene.caption} maxLength={60} placeholder="Ví dụ: Mười năm sau" onChange={(e) => onChange({ caption: e.target.value })} />
            </Field>
            <div className="flex flex-col">
              <Check checked={scene.rain} onChange={(rain) => onChange({ rain })}>Trời mưa</Check>
              <Check checked={scene.prop === "burning_temple"} onChange={(on) => onChange({ prop: on ? "burning_temple" : "none" })}>Có ngôi chùa cháy</Check>
            </div>
            <div className="sm:col-span-2 xl:col-span-4 flex flex-wrap items-center gap-2 border-t border-white/10 pt-4">
              <input ref={file} type="file" accept="image/png,image/jpeg,image/webp" className="hidden" onChange={(e) => { void upload(e.target.files?.[0]); e.target.value = ""; }} />
              <Btn icon="add_photo_alternate" busy={uploading} disabled={locked} onClick={() => file.current?.click()}>{scene.background_image ? "Đổi ảnh nền" : "Dùng ảnh nền của bạn"}</Btn>
              {scene.background_image && <Btn tone="ghost" disabled={locked} onClick={() => onChange({ background_image: null })}>Bỏ ảnh nền</Btn>}
              <span className="ml-auto flex gap-1">
                <Btn tone="ghost" icon="arrow_upward" disabled={locked || number === 1} onClick={() => props.onMove(-1)}>Lên</Btn>
                <Btn tone="ghost" icon="arrow_downward" disabled={locked || number === count} onClick={() => props.onMove(1)}>Xuống</Btn>
                <Btn tone="danger" icon="delete" disabled={locked} onClick={() => setRemoving(true)}>Xoá cảnh</Btn>
              </span>
            </div>
          </div>
        )}
        {!!armed.length && (
          <p className="text-xs text-on-surface-variant">
            Vũ khí lúc vào cảnh: {armed.map(([id, w]) => `${nameOf(id)} cầm ${WEAPONS[w].toLowerCase()}`).join(", ")}
          </p>
        )}
        {!!awake.length && (
          <p className="text-xs text-on-surface-variant">
            Đang thức tỉnh lúc vào cảnh: {awake.map(([id, form]) => [nameOf(id), formNameOf(project.characters.find((c) => c.id === id), form)].filter(Boolean).join(" – ")).join(", ")}
          </p>
        )}
      </div>

      {showVideo && video ? (
        <video src={video} controls className={cn("rounded-xl bg-black", project.aspect === "portrait" ? "aspect-[9/16] h-[70vh] max-w-full" : "w-full max-w-5xl aspect-video")} />
      ) : (
        <div className={cn("grid grid-cols-1 gap-4 items-start", project.aspect === "portrait" ? "sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4" : "md:grid-cols-2 2xl:grid-cols-3", rewriting && "opacity-50")}>
          {scene.beats.map((b, i) => (
            <ComicPanel
              key={b.id}
              beat={b}
              project={project}
              image={state?.panels[b.id] ?? lastPanels[b.id]}
              fresh={!!state?.panels_ready}
              locked={locked}
              first={i === 0}
              last={i === scene.beats.length - 1}
              onChange={(patch) => setBeat(b.id, patch)}
              onMove={(by) => move(i, by)}
              onRemove={() => onChange({ beats: scene.beats.filter((x) => x.id !== b.id) })}
            />
          ))}
          <div className="rounded-xl border-2 border-dashed border-white/15 min-h-40 flex items-center justify-center p-3">
            {adding ? (
              <div className="flex flex-wrap justify-center gap-1">
                {ADDABLE.map(([type, o]) => (
                  <Btn key={type} tone="ghost" icon={o.icon} onClick={() => add(type)}>{o.label}</Btn>
                ))}
              </div>
            ) : (
              <Btn tone="ghost" icon="add" disabled={locked || !project.characters.length || scene.beats.length >= 40} onClick={() => setAdding(true)}>Thêm khung</Btn>
            )}
          </div>
        </div>
      )}

      {removing && (
        <Confirm
          title={`Xoá cảnh ${number}?`}
          text="Cảnh này và mọi khung tranh trong đó sẽ bị xoá khỏi tập."
          action="Xoá cảnh"
          onYes={props.onRemove}
          onClose={() => setRemoving(false)}
        />
      )}
      {locked && !rewriting && (
        <p className="inline-flex items-center gap-2 text-xs text-on-surface-variant"><Icon name="lock" className="text-base" /> Biên kịch đang làm việc, tạm khoá chỉnh sửa.</p>
      )}
    </section>
  );
}
