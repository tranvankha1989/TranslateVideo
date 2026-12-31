import { useState } from "react";
import { cn } from "@/lib/utils";
import { filmApi } from "../api";
import { AmbientPicker } from "./AmbientPicker";
import { AIR, AIR_KEYS, airOf, BEATS, formatSeconds, formNameOf, INTO, newBeat, NO_PET_SKILL, petBeat, withAir } from "../options";
import type { BeatType, FilmBase, FilmBeat, FilmJob, FilmScene, PanelImage, ReviewNote, SceneInto, SceneMusic, SceneState } from "../types";
import { toast } from "sonner";
import { ComicPanel } from "./ComicPanel";
import { MusicBox } from "./MusicBox";
import { PlacePicker } from "./PlacePicker";
import { Btn, Confirm, Field, Icon, inputClass, Progress } from "./ui";
import { WeaponTag } from "./WeaponPicker";

interface SceneCardProps {
  number: number;
  count: number;
  project: FilmBase;
  episodeId: string;
  scene: FilmScene;
  state?: SceneState;
  lastPanels: Record<string, PanelImage>;
  /** Truyện tranh của cảnh đã vẽ được mấy phần (0..1); chưa tới lượt thì để trống. */
  drawn?: number;
  notes: ReviewNote[];
  aiJob: FilmJob | null;
  renderJob: FilmJob | null;
  onChange: (patch: Partial<FilmScene>) => void;
  /** Phụ đề tiếng Anh của tập; không bật thì để trống. */
  english?: Record<string, string>;
  onEnglish: (text: string, line: string) => void;
  onMove: (by: -1 | 1) => void;
  onRemove: () => void;
  onApprove: (approved: boolean) => void;
  /** Có beatId và không phải cả cảnh thì chỉ sửa khung đó. */
  onRewrite: (wish: string, beatId?: string, whole?: boolean) => Promise<boolean>;
  onRender: () => void;
  /** Chỉ có ở tập vẽ bằng AI. */
  onDraw: (again?: string) => void;
  /** Đang vẽ khung cho tập này. */
  drawing: boolean;
  onMusicAll: (music: SceneMusic) => void;
  onSongs: () => Promise<unknown>;
}

/** Tranh lấy từ mục Bối cảnh của phim, khác ảnh nền người dùng tự chọn cho riêng một cảnh. */
const isScenery = (file: string | null) => !!file?.startsWith("canh_");

const WOUNDS = ["", "xây xát", "bị thương nặng", "nguy kịch"];

const ADDABLE = Object.entries(BEATS) as [BeatType, { label: string; icon: string }][];

export function SceneCard(props: SceneCardProps) {
  const { number, count, project, scene, state, lastPanels, notes, aiJob, renderJob, onChange } = props;
  const [showVideo, setShowVideo] = useState(false);
  const [adding, setAdding] = useState(false);
  const [dragging, setDragging] = useState("");
  const [settings, setSettings] = useState(!scene.beats.length);
  const [wish, setWish] = useState<string | null>(null);
  const [removing, setRemoving] = useState(false);

  const locked = !!aiJob;
  const own = project.places.find((p) => p.id === scene.place)?.name;
  const rewriting = aiJob?.scene_ids.includes(scene.id) ?? false;
  const rendering = renderJob?.scene_id === scene.id && renderJob.status === "running";
  const waiting = !rendering && !!renderJob?.scene_ids.includes(scene.id) && !state?.video_url;
  const approved = !!state?.approved;
  const air = airOf(scene);
  const video = state?.video_url;
  const frames = state?.frames ?? undefined;
  const opening = frames?.find((f) => !f.beat);
  const armed = Object.entries(state?.weapons ?? {}).filter(([, w]) => w !== "none");
  const wounded = Object.entries(state?.wounds ?? {});
  const awake = Object.entries(state?.awake ?? {});
  const nameOf = (id: string) => project.characters.find((c) => c.id === id)?.name ?? "?";

  const setBeat = (id: string, patch: Partial<FilmBeat>) => onChange({ beats: scene.beats.map((b) => (b.id === id ? { ...b, ...patch } : b)) });
  const move = (i: number, by: number) => {
    const beats = [...scene.beats];
    [beats[i], beats[i + by]] = [beats[i + by], beats[i]];
    onChange({ beats });
  };
  /** Kéo một khung thả vào chỗ khung khác: nó chen vào đúng chỗ đó, các khung còn lại dồn lại. */
  const drop = (to: number) => {
    const from = scene.beats.findIndex((b) => b.id === dragging);
    setDragging("");
    if (from < 0 || from === to) return;
    const beats = [...scene.beats];
    beats.splice(to, 0, ...beats.splice(from, 1));
    onChange({ beats });
  };
  const add = (type: BeatType) => {
    const talk = [...scene.beats].reverse().find((b) => b.who);
    const who = talk?.target ?? talk?.who ?? project.characters[0]?.id ?? null;
    const target = (talk && talk.who !== who ? talk.who : project.characters.find((c) => c.id !== who)?.id) ?? null;
    const beat = type === "pet" ? petBeat(newBeat(type, who, target), project.characters) : newBeat(type, who, target);
    if (!beat) return void toast.error(NO_PET_SKILL);
    onChange({ beats: [...scene.beats, beat] });
    setAdding(false);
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
              {showVideo ? (frames ? "Xem từng khung" : "Xem truyện tranh") : `Xem video ${formatSeconds(state!.seconds)}`}
            </Btn>
          )}
          {frames && !state!.panels_ready && !!scene.beats.length && (
            <Btn tone="primary" icon="brush" disabled={locked || props.drawing} onClick={() => props.onDraw()}>Vẽ hình cảnh này</Btn>
          )}
          <Btn
            tone={approved ? "good" : "soft"}
            icon={approved ? "check_circle" : "radio_button_unchecked"}
            disabled={locked || (!approved && !!frames && !state!.panels_ready)}
            title={approved ? "Bấm để bỏ duyệt" : frames && !state!.panels_ready ? "Vẽ đủ hình của cảnh trước đã" : "Đánh dấu là bạn đã xem và đồng ý với cảnh này"}
            onClick={() => props.onApprove(!approved)}
          >
            {approved ? "Đã duyệt" : "Duyệt cảnh"}
          </Btn>
          {!video && (
            <Btn tone="primary" icon="movie" disabled={!approved || !!renderJob || locked} title={approved ? undefined : "Duyệt cảnh trước đã"} onClick={props.onRender}>
              {state?.has_old_video ? "Dựng lại" : "Dựng video"}
            </Btn>
          )}
          {video && state?.old_look && !frames && (
            <Btn icon="auto_awesome" disabled={!approved || !!renderJob || locked} title={approved ? "Video này dựng bằng bản cũ. Dựng lại để có cách quay, cách đánh và hiệu ứng mới" : "Duyệt cảnh trước đã"} onClick={props.onRender}>
              Dựng lại bằng hình mới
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
            placeholder="Tả cảnh: ở đâu, ai đang làm gì, gió mưa ra sao. Ví dụ: gió lùa qua rừng trúc, tóc bay phấp phới, lá rơi lả tả"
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
          <div className="flex flex-col gap-6 rounded-xl border border-white/10 p-4">
            <div className="flex flex-col gap-2">
              <span className="text-xs font-medium text-on-surface-variant">Nơi chốn</span>
              {isScenery(scene.background_image) && (
                <div className="flex items-center gap-3">
                  <img src={filmApi.fileUrl(project.id, scene.background_image!)} alt="" className="h-16 rounded-lg object-cover" />
                  <p className="text-xs leading-relaxed text-on-surface-variant">Cảnh này đang dùng tranh trong mục Bối cảnh{own ? `: ${own}` : ""}. Chọn nơi khác hoặc ảnh khác ở dưới nếu muốn đổi riêng cảnh này.</p>
                </div>
              )}
              {own && !isScenery(scene.background_image) && <p className="text-xs leading-relaxed text-amber-200">Nơi này là {own}, chưa có tranh nên đang dùng tạm nền có sẵn.</p>}
              <PlacePicker
                projectId={project.id}
                use="scene"
                about={[scene.context, ...scene.beats.map((b) => b.text)].join(" ")}
                aspect={project.aspect}
                disabled={locked}
                value={scene.background}
                image={isScenery(scene.background_image) ? null : scene.background_image}
                frame={scene.background_frame}
                onChange={({ place, image, frame }) => onChange({ ...(place && { background: place, place: null }), ...(image !== undefined && { background_image: image }), ...(frame !== undefined && { background_frame: frame }) })}
              />
            </div>
            <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
              <MusicBox
                projectId={project.id}
                episodeId={props.episodeId}
                sceneId={scene.id}
                songs={project.songs}
                value={scene}
                hasVideo={!!video}
                disabled={locked}
                onChange={onChange}
                onAll={props.onMusicAll}
                onSongs={props.onSongs}
              />
              <div className="flex flex-col gap-3">
                <Field label="Chữ hiện đầu cảnh">
                  <input className={inputClass} readOnly={locked} value={scene.caption} maxLength={60} placeholder="Ví dụ: Mười năm sau" onChange={(e) => onChange({ caption: e.target.value })} />
                </Field>
                {number > 1 && (
                  <Field label="Chuyển từ cảnh trước sang" hint={`${INTO[scene.into].hint} Đổi mục này chỉ cần ghép lại tập, không phải dựng lại cảnh.`}>
                    <select className={cn(inputClass, "cursor-pointer")} disabled={locked} value={scene.into} onChange={(e) => onChange({ into: e.target.value as SceneInto })}>
                      {(Object.keys(INTO) as SceneInto[]).map((k) => <option key={k} value={k}>{INTO[k].label}</option>)}
                    </select>
                  </Field>
                )}
                <div className="flex flex-col gap-2">
                  <span className="text-xs font-medium text-on-surface-variant">Không khí trong cảnh</span>
                  <div className="flex flex-wrap gap-2">
                    {AIR_KEYS.map((k) => {
                      const on = air.includes(k);
                      return (
                        <button
                          key={k}
                          type="button"
                          aria-pressed={on}
                          disabled={locked}
                          onClick={() => onChange({ ...withAir(on ? air.filter((x) => x !== k) : [...air, k]), air_own: true })}
                          className={cn("inline-flex items-center gap-2 min-h-10 rounded-full border px-3 text-sm transition-colors disabled:opacity-50", on ? "border-primary/60 bg-primary/15 text-primary" : "border-white/10 text-on-surface-variant hover:text-on-surface hover:bg-white/5")}
                        >
                          <Icon name={AIR[k].icon} className="text-lg" /> {AIR[k].label}
                        </button>
                      );
                    })}
                  </div>
                  <p className="text-xs text-on-surface-variant leading-relaxed">
                    {scene.air_own ? "Bạn đang tự chọn, app không đổi theo lời tả nữa." : "App tự chọn theo ô Ngữ cảnh. Gió thổi thì tóc, khăn và áo choàng bay."}
                  </p>
                  {scene.air_own && <Btn icon="auto_awesome" className="self-start" disabled={locked} onClick={() => onChange({ air_own: false })}>Chọn theo lời tả</Btn>}
                </div>
                <AmbientPicker value={scene.ambient ?? null} disabled={locked} onChange={(ambient) => onChange({ ambient })} />
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-2 border-t border-white/10 pt-4">
              <span className="ml-auto flex flex-wrap gap-1">
                <Btn tone="ghost" icon="arrow_upward" disabled={locked || number === 1} onClick={() => props.onMove(-1)}>Lên</Btn>
                <Btn tone="ghost" icon="arrow_downward" disabled={locked || number === count} onClick={() => props.onMove(1)}>Xuống</Btn>
                <Btn tone="danger" icon="delete" disabled={locked} onClick={() => setRemoving(true)}>Xoá cảnh</Btn>
              </span>
            </div>
          </div>
        )}
        {!!air.length && (
          <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-on-surface-variant">
            Không khí:
            {air.map((k) => <span key={k} className="inline-flex items-center gap-1 text-primary"><Icon name={AIR[k].icon} className="text-base" /> {AIR[k].label}</span>)}
          </p>
        )}
        {!!armed.length && (
          <p className="text-xs text-on-surface-variant">
            Vũ khí lúc vào cảnh:{" "}
            {armed.map(([id, w], i) => <span key={id}>{i > 0 && ", "}{nameOf(id)} cầm <WeaponTag id={w} /></span>)}
          </p>
        )}
        {!!wounded.length && (
          <p className="text-xs text-on-surface-variant">
            Mang vết thương lúc vào cảnh: {wounded.map(([id, n]) => `${nameOf(id)} ${WOUNDS[n] ?? ""}`).join(", ")}. Muốn ai khỏe lại thì thêm khung Hồi phục.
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
        <div className={cn("grid grid-cols-1 gap-4", project.aspect === "portrait" ? "sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4" : "md:grid-cols-2 2xl:grid-cols-3", rewriting && "opacity-50")}>
          {opening && (
            <figure className="flex flex-col rounded-xl border-2 border-black bg-[#0b101c]">
              <div className={cn("relative overflow-hidden rounded-t-[10px] bg-surface-dim flex items-center justify-center", project.aspect === "portrait" ? "aspect-[9/16]" : "aspect-video")}>
                {opening.url ? <img src={opening.url} alt="Hình mở cảnh" className="size-full object-cover" /> : <Icon name="landscape" className="text-5xl text-white/15" />}
              </div>
              <figcaption className="flex flex-col gap-2 p-3 text-sm text-on-surface">
                Hình mở cảnh
                {opening.url && <Btn tone="ghost" icon="brush" className="self-start -mx-1" disabled={locked || props.drawing} onClick={() => props.onDraw(opening.id)}>Vẽ lại hình này</Btn>}
              </figcaption>
            </figure>
          )}
          {scene.beats.map((b, i) => (
            <ComicPanel
              key={b.id}
              beat={b}
              project={project}
              image={state?.panels[b.id] ?? lastPanels[b.id]}
              frames={frames?.filter((f) => f.beat === b.id)}
              onRedraw={props.drawing ? undefined : props.onDraw}
              fresh={!!state?.panels_ready}
              drawn={props.drawn}
              locked={locked}
              first={i === 0}
              last={i === scene.beats.length - 1}
              onChange={(patch) => setBeat(b.id, patch)}
              english={props.english}
              onEnglish={props.onEnglish}
              dragging={dragging}
              onDrag={setDragging}
              onDrop={() => drop(i)}
              onMove={(by) => move(i, by)}
              onRemove={() => onChange({ beats: scene.beats.filter((x) => x.id !== b.id) })}
              onAsk={(text, whole) => props.onRewrite(text, b.id, whole)}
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
