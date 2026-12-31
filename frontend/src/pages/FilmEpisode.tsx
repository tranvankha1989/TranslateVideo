import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { filmApi } from "@/features/film/api";
import { ArrangeScenes } from "@/features/film/components/ArrangeScenes";
import { ToTop } from "@/components/ToTop";
import { ProofDialog } from "@/features/film/components/ProofDialog";
import { EndingStyle } from "@/features/film/components/EndingStyle";
import { SubtitleSize } from "@/features/film/components/SubtitleSize";
import { SceneCard } from "@/features/film/components/SceneCard";
import { ScriptBox } from "@/features/film/components/ScriptBox";
import { Btn, Check, Confirm, Icon, Progress, Select } from "@/features/film/components/ui";
import { WrapUpDialog } from "@/features/film/components/WrapUpDialog";
import { formatSeconds, newScene } from "@/features/film/options";
import type { FilmScene, WrapUp } from "@/features/film/types";
import { useEpisode } from "@/features/film/useEpisode";

const SUBTITLES = { en: "Phụ đề tiếng Anh", vi: "Phụ đề tiếng Việt", off: "Không phụ đề" };
type Subs = keyof typeof SUBTITLES;

export default function FilmEpisode() {
  const { projectId = "", episodeId = "" } = useParams();
  return <Workspace key={episodeId} projectId={projectId} episodeId={episodeId} />;
}

function Workspace({ projectId, episodeId }: { projectId: string; episodeId: string }) {
  const api = useEpisode(projectId, episodeId);
  const { view, setScenes, start } = api;
  const [wrapUp, setWrapUp] = useState<WrapUp | null>(null);
  const [arranging, setArranging] = useState(false);
  const [newSubs, setNewSubs] = useState<Subs | null>(null);
  const [sizing, setSizing] = useState(false);
  const [ending, setEnding] = useState(false);
  const [proofing, setProofing] = useState<{ job: string; render: string[] | null } | null>(null);
  const shown = useRef(new Set<string>());
  const waitingWrap = useRef("");
  const beforeAi = useRef<{ job: string; scene: FilmScene } | null>(null);

  // Thanh nút dưới đáy: bám màn hình và rộng đúng bằng nội dung (thanh bên có thể thu gọn)
  const [bar, setBar] = useState<{ left: number; width: number }>();
  const frame = useCallback((el: HTMLDivElement | null) => {
    if (!el) return;
    const measure = () => {
      const r = el.getBoundingClientRect();
      setBar({ left: r.left, width: r.width });
    };
    const watch = new ResizeObserver(measure);
    watch.observe(el);
    watch.observe(document.body);
    return () => watch.disconnect();
  }, []);

  // Đề xuất chốt tập về tới thì mở hộp xem lại (chỉ cho lượt vừa bấm ở trang này)
  useEffect(() => {
    const done = api.jobs.find((j) => j.id === waitingWrap.current && j.status === "done" && j.kind === "ai" && j.result && !shown.current.has(j.id));
    if (done) {
      shown.current.add(done.id);
      setWrapUp(done.result as WrapUp);
    }
  }, [api.jobs]);

  // AI sửa xong một khung hay một cảnh mà không ưng thì lấy lại bản cũ được ngay
  useEffect(() => {
    const old = beforeAi.current;
    const done = old && api.jobs.find((j) => j.id === old.job);
    if (!old || !done || done.status === "queued" || done.status === "running") return;
    beforeAi.current = null;
    if (done.status !== "done") return;
    toast("AI đã sửa xong. Xem lại nhé.", {
      duration: 30000,
      action: { label: "Lấy lại bản cũ", onClick: () => setScenes((list) => list.map((s) => (s.id === old.scene.id ? old.scene : s))) },
    });
  }, [api.jobs, setScenes]);

  if (!view) {
    return (
      <div className="flex flex-col items-start gap-4">
        <p className="text-sm text-on-surface-variant">{api.error || "Đang tải…"}</p>
        {api.error && <Link to={`/film/${projectId}`} className="text-sm text-primary hover:underline">Về trang phim</Link>}
      </div>
    );
  }

  const { episode, project, states } = view;
  const scenes = episode.scenes;
  const byId = Object.fromEntries(states.map((s) => [s.id, s]));
  const approved = states.filter((s) => s.approved).length;
  const rendered = states.filter((s) => s.video_url).length;
  const aiJob = api.job("ai");
  const filmJob = api.job("render", "join");
  const drawJob = api.job("frames");
  const undrawn = states.filter((s) => !s.panels_ready).map((s) => s.id);
  const all = scenes.length > 0 && states.length === scenes.length;
  const missing = states.filter((s) => s.approved && !s.video_url).map((s) => s.id);
  const dated = states.filter((s) => s.approved && s.old_look).map((s) => s.id);
  const total = states.reduce((n, s) => n + s.seconds, 0);

  const subs: Subs = episode.subtitles ? episode.sub_lang : "off";
  const changeSubs = async (v: Subs) => {
    await api.setMeta({ subtitles: v !== "off", ...(v !== "off" && { sub_lang: v }) });
    if (v === "en" && scenes.length) await start(() => filmApi.ai(projectId, episodeId, "translate"));
  };

  const render = (ids: string[]) => start(() => filmApi.render(projectId, episodeId, ids));
  // Lời vừa sửa thì phải soát trước: giọng đọc và phụ đề làm đúng theo từng chữ, dựng xong mới thấy sai là phải dựng lại
  const checkThenRender = async (ids: string[]) => {
    if (!(await api.flush())) return false;
    if (api.proofed()) return render(ids);
    setProofing({ job: "", render: ids });
    return true;
  };
  const proof = (ids: string[] | null) =>
    start(async () => {
      const job = await filmApi.ai(projectId, episodeId, "proof");
      setProofing({ job: job.id, render: ids });
      return job;
    });

  const patch = (id: string, change: Partial<FilmScene>) => setScenes((list) => list.map((s) => (s.id === id ? { ...s, ...change } : s)));
  const move = (i: number, by: number) =>
    setScenes((list) => {
      const next = [...list];
      [next[i], next[i + by]] = [next[i + by], next[i]];
      return next;
    });

  // Cảnh vừa được thêm trong lúc hộp sắp xếp đang mở thì nằm cuối, không bị mất
  const arrange = (ids: string[]) =>
    setScenes((list) => {
      const place = (s: FilmScene) => (ids.includes(s.id) ? ids.indexOf(s.id) : ids.length);
      return [...list].sort((a, b) => place(a) - place(b));
    });

  const askWrapUp = () =>
    void start(async () => {
      const job = await filmApi.ai(projectId, episodeId, "wrap_up");
      waitingWrap.current = job.id;
      return job;
    });

  const steps = [
    { label: "Kịch bản", note: scenes.length ? `${scenes.length} cảnh` : "chưa có", done: scenes.length > 0 },
    { label: episode.painted ? "Khung hình" : "Truyện tranh", note: `duyệt ${approved}/${scenes.length}`, done: all && approved === scenes.length },
    { label: "Video", note: `dựng ${rendered}/${scenes.length}`, done: all && rendered === scenes.length },
    { label: "Phim hoàn chỉnh", note: view.output_url ? (view.output_stale ? "cần ghép lại" : "đã xong") : "chưa ghép", done: !!view.output_url && !view.output_stale },
  ];

  return (
    <div ref={frame} className="w-full max-w-[1600px] 2k:max-w-[2000px] mx-auto flex flex-col gap-6 pt-6 pb-40">
      <header className="flex flex-col gap-4">
        <Link to={`/film/${projectId}`} className="inline-flex items-center gap-1 text-sm text-on-surface-variant hover:text-on-surface self-start">
          <Icon name="arrow_back" className="text-base" /> {project.name}
        </Link>
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
          <h1 className="text-2xl font-bold text-on-surface shrink-0">Tập {view.number}</h1>
          <input
            key={episode.title}
            defaultValue={episode.title}
            maxLength={120}
            placeholder="Đặt tên tập"
            aria-label="Tên tập"
            onBlur={(e) => e.target.value.trim() !== episode.title && api.setMeta({ title: e.target.value.trim() })}
            onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
            className="flex-1 min-w-48 bg-transparent text-2xl font-bold text-on-surface rounded-lg px-2 py-1 border border-transparent hover:border-white/10 focus:border-primary focus:outline-none"
          />
          <span aria-live="polite" className="text-xs text-on-surface-variant">{api.saving ? "Đang lưu…" : "Tự lưu"}</span>
        </div>
        <ol className="grid grid-cols-2 lg:grid-cols-4 gap-2">
          {steps.map((s, i) => (
            <li key={s.label} className={cn("rounded-xl border px-4 py-3 flex items-center gap-3", s.done ? "border-emerald-400/30 bg-emerald-500/5" : "border-white/10 bg-white/5")}>
              <Icon name={s.done ? "check_circle" : `counter_${i + 1}`} className={s.done ? "text-emerald-300" : "text-on-surface-variant"} />
              <span className="flex flex-col min-w-0">
                <span className="text-sm font-medium text-on-surface">{s.label}</span>
                <span className="text-xs text-on-surface-variant">{s.note}</span>
              </span>
            </li>
          ))}
        </ol>
      </header>

      {view.output_url && (
        <section className="glass-card rounded-2xl border border-emerald-400/20 p-6 flex flex-col gap-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-lg font-semibold text-on-surface">Phim hoàn chỉnh · {formatSeconds(episode.output?.seconds ?? 0)}</h2>
            <div className="flex flex-wrap gap-2">
              <Btn icon="bookmark_added" disabled={!!aiJob} onClick={askWrapUp}>Chốt tập, ghi nhớ cho tập sau</Btn>
              <a href={view.output_url} download={`${project.name} - Tap ${view.number}.mp4`} className="inline-flex items-center gap-2 rounded-lg px-3 min-h-10 text-sm font-semibold bg-primary text-black hover:brightness-110">
                <Icon name="download" /> Tải phim
              </a>
            </div>
          </div>
          {view.output_stale && <p className="text-sm text-amber-200">Có cảnh đã đổi sau lần ghép này. Ghép lại để cập nhật phim.</p>}
          <video src={view.output_url} controls className={cn("rounded-xl bg-black", view.project.aspect === "portrait" ? "aspect-[9/16] h-[80vh] max-w-full" : "w-full max-w-5xl aspect-video")} />
        </section>
      )}

      <ScriptBox
        view={view}
        job={aiJob}
        onSource={(source) => api.setMeta({ source })}
        onLength={(minutes) => void api.setMeta({ minutes })}
        onWrite={(instruction, minutes) => start(() => filmApi.ai(projectId, episodeId, "write", { instruction, minutes }))}
        onReview={() => start(() => filmApi.ai(projectId, episodeId, "review"))}
        onFix={() => start(() => filmApi.ai(projectId, episodeId, "fix"))}
        onPolish={() => start(() => filmApi.ai(projectId, episodeId, "polish"))}
        onIllustrate={() => start(() => filmApi.ai(projectId, episodeId, "illustrate"))}
        onExtend={(minutes) => start(() => filmApi.ai(projectId, episodeId, "extend", { minutes }))}
        onCancel={() => aiJob && void filmApi.cancel(aiJob.id)}
        onWrapUp={askWrapUp}
        onUseDraft={api.applyDraft}
        onScenery={() => void api.refresh()}
        onAddScene={() => setScenes((list) => [...list, newScene()])}
      />

      {!!scenes.length && (
        <section className="glass-card rounded-2xl border border-white/5 p-4 md:p-6 flex flex-wrap items-center gap-4">
          <div className="flex-1 min-w-64 flex flex-col gap-1">
            <h2 className="text-lg font-semibold text-on-surface">Cách vẽ của tập này</h2>
            <p className="text-sm text-on-surface-variant leading-relaxed">
              {episode.painted
                ? "Máy vẽ AI vẽ từng khung theo kịch bản và hình mẫu của phim. Xem hình, khung nào chưa ưng thì vẽ lại, rồi duyệt và dựng video."
                : "App tự dựng hình bằng nhân vật có khớp cử động."}
            </p>
          </div>
          <Select
            label="Cách vẽ"
            className="w-auto"
            disabled={!!aiJob || !!filmJob || !!drawJob}
            value={episode.painted ? "ai" : "app"}
            options={{ ai: "AI vẽ từng khung", app: "App dựng như trước" }}
            onChange={(v) => void api.setMeta({ painted: v === "ai" }).then(api.refresh)}
          />
          {episode.painted && !!undrawn.length && !drawJob && (
            <Btn tone="primary" icon="brush" disabled={!!aiJob} onClick={() => void api.drawFrames([])}>Vẽ hình cả tập</Btn>
          )}
        </section>
      )}

      {scenes.map((s, i) => (
        <SceneCard
          key={s.id}
          number={i + 1}
          count={scenes.length}
          project={project}
          episodeId={episodeId}
          scene={s}
          state={byId[s.id]}
          lastPanels={api.lastPanels}
          drawn={(episode.painted ? drawJob : api.job("panels"))?.drawn[s.id]}
          drawing={!!drawJob}
          onDraw={(again) => void api.drawFrames([s.id], again)}
          notes={view.review_stale ? [] : (episode.review?.notes.filter((n) => n.scene_id === s.id) ?? [])}
          aiJob={aiJob}
          renderJob={filmJob}
          onChange={(change) => patch(s.id, change)}
          english={subs === "en" ? episode.english : undefined}
          onEnglish={(text, line) => void api.setMeta({ english: { [text]: line } })}
          onMove={(by) => move(i, by)}
          onRemove={() => setScenes((list) => list.filter((x) => x.id !== s.id))}
          onApprove={(ok) => api.approve([s.id], ok)}
          onRewrite={(instruction, beat_id, whole = !beat_id) =>
            start(async () => {
              const job = await filmApi.ai(projectId, episodeId, whole ? "rewrite_scene" : "rewrite_beat", { scene_id: s.id, beat_id, instruction });
              beforeAi.current = { job: job.id, scene: s };
              return job;
            })}
          onRender={() => checkThenRender([s.id])}
          onMusicAll={(music) => setScenes((list) => list.map((x) => ({ ...x, ...music })))}
          onSongs={api.reload}
        />
      ))}

      {!!scenes.length && (
        <Btn icon="add" disabled={!!aiJob || scenes.length >= 30} className="self-start" onClick={() => setScenes((list) => [...list, newScene(list.at(-1))])}>Thêm cảnh</Btn>
      )}

      {!!scenes.length && (
        <div style={bar} className="fixed bottom-4 z-30 rounded-2xl border border-white/10 bg-[#0d1322]/95 backdrop-blur shadow-2xl p-4 flex flex-col gap-3">
          <ToTop className="absolute right-0 bottom-full mb-3" />
          {drawJob && (
            <div className="flex items-center gap-4">
              <div className="flex-1 flex flex-col gap-2 min-w-0">
                <p className="text-sm text-on-surface truncate" role="status">{drawJob.label}</p>
                <Progress value={drawJob.progress} />
              </div>
              <Btn icon="stop_circle" onClick={() => void filmApi.cancel(drawJob.id)}>Dừng</Btn>
            </div>
          )}
          {filmJob && (
            <div className="flex items-center gap-4">
              <div className="flex-1 flex flex-col gap-2 min-w-0">
                <p className="text-sm text-on-surface truncate">{filmJob.label}</p>
                <Progress value={filmJob.progress} />
              </div>
              <Btn icon="stop_circle" onClick={() => void filmApi.cancel(filmJob.id)}>Dừng</Btn>
            </div>
          )}
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <p className="text-sm text-on-surface-variant mr-auto">
              Đã duyệt {approved}/{scenes.length} cảnh, đã dựng {rendered}/{scenes.length}{total > 0 && ` (${formatSeconds(total)})`}
            </p>
            <Btn icon="spellcheck" disabled={!!aiJob} title="Tìm chữ sai, nhân vật chưa giới thiệu, lời hứa bị bỏ quên" onClick={() => void proof(null)}>Soát lời</Btn>
            {scenes.length > 1 && <Btn icon="swap_vert" disabled={!!aiJob} onClick={() => setArranging(true)}>Sắp xếp cảnh</Btn>}
            <Check checked={episode.title_card} onChange={(title_card) => api.setMeta({ title_card })}>Thẻ tên tập</Check>
            <Btn icon="movie_filter" disabled={!!aiJob || !!filmJob} onClick={() => setEnding(true)}>Đoạn kết</Btn>
            <Select
              label="Phụ đề"
              className="w-auto"
              disabled={!!aiJob || !!filmJob}
              value={subs}
              options={SUBTITLES}
              onChange={(v) => (states.some((s) => s.video_url) ? setNewSubs(v) : void changeSubs(v))}
            />
            {subs !== "off" && <Btn icon="format_size" disabled={!!aiJob || !!filmJob} onClick={() => setSizing(true)}>Chỉnh phụ đề</Btn>}
            {approved < scenes.length && (
              <Btn tone="good" icon="done_all" disabled={!!aiJob || (episode.painted && !!undrawn.length)} title={episode.painted && undrawn.length ? "Vẽ đủ hình trước đã" : undefined} onClick={() => api.approve(scenes.map((s) => s.id), true)}>Duyệt cả tập</Btn>
            )}
            {!!dated.length && !filmJob && (
              <Btn icon="auto_awesome" disabled={!!aiJob} title="Các cảnh này dựng bằng bản app cũ. Dựng lại để có cách quay, cách đánh và hiệu ứng mới" onClick={() => void checkThenRender(dated)}>
                Dựng lại {dated.length} cảnh bằng hình mới
              </Btn>
            )}
            {rendered < scenes.length ? (
              <Btn tone="primary" icon="movie" disabled={!missing.length || !!filmJob || !!aiJob} title={missing.length ? undefined : episode.painted ? "Duyệt các khung hình trước đã" : "Duyệt truyện tranh trước đã"} onClick={() => void checkThenRender(missing)}>
                Dựng {missing.length || ""} cảnh đã duyệt
              </Btn>
            ) : (
              <Btn tone="primary" icon="movie_filter" disabled={approved < scenes.length || !!filmJob || !!aiJob || (!!view.output_url && !view.output_stale)} onClick={() => start(() => filmApi.join(projectId, episodeId))}>
                {view.output_url && !view.output_stale ? "Phim đã ghép xong" : "Ghép phim và nhạc nền"}
              </Btn>
            )}
          </div>
        </div>
      )}
      {newSubs && (
        <Confirm
          title={`Đổi sang ${SUBTITLES[newSubs].toLowerCase()}?`}
          text="Phụ đề in thẳng lên hình nên các cảnh đã dựng phải dựng lại. Kịch bản, giọng đọc và dấu duyệt giữ nguyên."
          action="Đổi phụ đề"
          onYes={() => void changeSubs(newSubs)}
          onClose={() => setNewSubs(null)}
        />
      )}
      {ending && (
        <EndingStyle
          soft={episode.soft_end}
          text={episode.end_text}
          onSave={(soft_end, end_text) => api.setMeta({ soft_end, end_text })}
          onClose={() => setEnding(false)}
        />
      )}
      {sizing && (
        <SubtitleSize
          size={episode.sub_size}
          pos={episode.sub_pos ?? 0}
          aspect={project.aspect}
          sample={(subs === "en" ? Object.values(episode.english).find(Boolean) : undefined) ?? scenes.flatMap((s) => s.beats).find((b) => b.type === "say" && b.text)?.text ?? "Câu phụ đề sẽ hiện như thế này."}
          image={states.flatMap((s) => Object.values(s.panels)).at(0)?.url}
          rendered={rendered}
          onSave={(sub_size, sub_pos) => api.setMeta({ sub_size, sub_pos })}
          onClose={() => setSizing(false)}
        />
      )}
      {proofing && (
        <ProofDialog
          key={proofing.job}
          scenes={scenes}
          items={view.proofed ? (episode.proof?.items ?? []) : null}
          job={api.jobs.find((j) => j.id === proofing.job)}
          rendering={!!proofing.render}
          onCheck={() => proof(proofing.render)}
          onApply={api.applyProof}
          onRender={() => void render(proofing.render ?? [])}
          onClose={() => setProofing(null)}
        />
      )}
      {arranging && !aiJob && (
        <ArrangeScenes
          scenes={scenes}
          thumb={(s) => s.beats.map((b) => byId[s.id]?.panels[b.id] ?? api.lastPanels[b.id]).find(Boolean)?.url}
          onSave={arrange}
          onClose={() => setArranging(false)}
        />
      )}
      {wrapUp && <WrapUpDialog view={view} proposal={wrapUp} onClose={() => setWrapUp(null)} onSaved={() => void api.reload()} />}
    </div>
  );
}
