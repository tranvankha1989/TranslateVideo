import { useState } from "react";
import { useDraft } from "@/hooks/useDraft";
import { cn } from "@/lib/utils";
import { formatSeconds, lengthOptions, pictureOf } from "../options";
import type { EpisodeView, FilmJob, ScriptDraft } from "../types";
import { DebutPicker } from "./DebutPicker";
import { SceneryButton, SceneryNotice } from "./FilmScenery";
import { OutsideWriter } from "./OutsideWriter";
import { Btn, Confirm, Field, Icon, inputClass, Progress, Select } from "./ui";

interface ScriptBoxProps {
  view: EpisodeView;
  job: FilmJob | null;
  onSource: (source: string) => Promise<void>;
  onLength: (minutes: number) => void;
  onWrite: (idea: string, minutes: number) => void;
  onReview: () => void;
  onFix: () => void;
  onPolish: () => void;
  onIllustrate: () => void;
  onExtend: (minutes: number) => void;
  onCancel: () => void;
  onAddScene: () => void;
  onUseDraft: (draft: ScriptDraft, idea: string, minutes: number) => Promise<boolean>;
  onWrapUp: () => void;
  onScenery: () => void;
}

const WAYS = [
  { outside: false, label: "AI trong app viết", icon: "auto_awesome" },
  { outside: true, label: "Nhờ AI ngoài, dán vào", icon: "content_paste" },
];

const empty = (view: EpisodeView) => !view.episode.scenes.length;

/** Bước 1: viết kịch bản và nghe người kiểm duyệt AI góp ý. */
export function ScriptBox({ view, job, onSource, onLength, onWrite, onReview, onFix, onPolish, onIllustrate, onExtend, onCancel, onAddScene, onUseDraft, onWrapUp, onScenery }: ScriptBoxProps) {
  const { episode, project } = view;
  const [idea, setIdea] = useDraft(`film_idea_${episode.id}`, episode.idea);
  const [minutes, setMinutes] = useState(String(episode.minutes));
  const [rewriting, setRewriting] = useState(false);
  const [outside, setOutside] = useState(false);
  const [confirming, setConfirming] = useState(false);
  // Thời lượng thật: cảnh dựng rồi lấy đúng số giây, cảnh chưa dựng thì ước tính theo kịch bản
  const long = view.states.reduce((n, s) => n + (s.video_url ? s.seconds : s.guess), 0);
  const goal = Number(minutes) * 60;
  const short = !empty(view) && long < goal * 0.88;
  const hasSource = !!episode.source.trim();
  const none = empty(view);
  const lengths = lengthOptions(minutes);
  const pickLength = (value: string) => {
    setMinutes(value);
    onLength(Number(value));
  };
  const script = JSON.stringify(episode.scenes);
  const faceless = project.characters.filter((c) => !pictureOf(c) && script.includes(c.id)).map((c) => c.name); // có trong tập mà chưa có hình
  const review = episode.review;
  const general = review?.notes.filter((n) => !n.scene_id) ?? [];

  if (job && !job.scene_ids.length) {
    return (
      <section className="glass-card rounded-2xl border border-primary/30 p-6 flex flex-col gap-4">
        <div className="flex items-center justify-between gap-4">
          <h2 className="text-lg font-semibold text-on-surface">{job.label}</h2>
          <Btn icon="stop_circle" onClick={onCancel}>Dừng</Btn>
        </div>
        <Progress value={job.progress} />
        <p className="text-sm text-on-surface-variant">Thường mất 1–3 phút. Bạn có thể sang trang khác, xong app sẽ báo.</p>
      </section>
    );
  }

  return (
    <section className="glass-card rounded-2xl border border-white/5 p-6 flex flex-col gap-4">
      {none || rewriting ? (
        <>
          <h2 className="text-lg font-semibold text-on-surface">{!none ? "Viết lại cả tập" : hasSource ? "Viết phân cảnh từ kịch bản gốc" : "Tập này kể chuyện gì?"}</h2>
          <div role="radiogroup" aria-label="Ai viết kịch bản" className="grid grid-cols-1 sm:grid-cols-2 gap-1 self-start rounded-xl bg-white/5 p-1">
            {WAYS.map((w) => (
              <button
                key={w.label}
                type="button"
                role="radio"
                aria-checked={w.outside === outside}
                onClick={() => setOutside(w.outside)}
                className={cn("inline-flex min-h-10 items-center justify-center gap-2 rounded-lg px-4 text-sm transition-colors", w.outside === outside ? "bg-primary/20 text-primary font-medium" : "text-on-surface-variant hover:text-on-surface")}
              >
                <Icon name={w.icon} className="text-lg" /> {w.label}
              </button>
            ))}
          </div>
          {hasSource && (
            <details className="rounded-lg border border-white/10 p-4">
              <summary className="text-sm text-on-surface cursor-pointer">Kịch bản gốc ({episode.source.length.toLocaleString("vi-VN")} ký tự), bấm để xem và sửa</summary>
              <textarea
                key={episode.source}
                defaultValue={episode.source}
                rows={14}
                maxLength={60000}
                aria-label="Kịch bản gốc"
                className={cn(inputClass, "mt-4 leading-relaxed")}
                onBlur={(e) => { if (e.target.value !== episode.source) void onSource(e.target.value); }}
              />
            </details>
          )}
          <Field label={hasSource ? "Dặn thêm biên kịch (không bắt buộc)" : "Ý tưởng"} hint={hasSource ? "AI bám sát kịch bản gốc ở trên. Chỉ ghi khi bạn muốn đổi gì đó." : `Vài câu là đủ. AI đọc các tập trước, tính cách nhân vật và chuyện còn dang dở rồi viết tiếp.${view.number > 1 ? " Đầu tập tự có đoạn tóm tắt tập trước; không muốn thì ghi “không tóm tắt”." : ""}`}>
            <textarea
              rows={hasSource ? 2 : 4}
              maxLength={3000}
              className={inputClass}
              value={idea}
              placeholder={hasSource ? "Ví dụ: thêm một trận đánh ở cuối tập" : "Ví dụ: Kiếm khách lên núi tuyết tìm thợ rèn làm lại thanh kiếm, nhưng ông thợ rèn không chịu"}
              onChange={(e) => setIdea(e.target.value)}
            />
          </Field>
          <DebutPicker newcomers={view.newcomers} idea={idea} onIdea={setIdea} />
          <div className="flex flex-wrap items-end gap-3">
            <Field label="Độ dài"><Select value={minutes} options={lengths} onChange={pickLength} /></Field>
            {!outside && <Btn tone="primary" icon="auto_awesome" disabled={!project.characters.length} onClick={() => (none ? onWrite(idea, Number(minutes)) : setConfirming(true))}>Viết kịch bản</Btn>}
            {none ? <Btn icon="edit" disabled={!project.characters.length} onClick={onAddScene}>Tự viết tay</Btn> : <Btn onClick={() => setRewriting(false)}>Thôi</Btn>}
          </div>
          {outside && !!project.characters.length && (
            <OutsideWriter
              view={view}
              idea={idea}
              minutes={Number(minutes)}
              onUse={async (draft) => {
                const ok = await onUseDraft(draft, idea, Number(minutes));
                if (ok) setRewriting(false);
                return ok;
              }}
              onAsSource={async (text) => { await onSource(text.slice(0, 60000)); setOutside(false); }}
            />
          )}
          {!project.characters.length && <p className="text-sm text-amber-200">Phim chưa có nhân vật. Quay lại trang phim để thêm nhân vật trước nhé.</p>}
        </>
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
            <h2 className="text-lg font-semibold text-on-surface">Kiểm duyệt kịch bản</h2>
            {review && !view.review_stale && (
              <span className={cn("text-2xl font-bold", review.score >= 8 ? "text-emerald-300" : review.score >= 6 ? "text-amber-200" : "text-red-300")}>
                {review.score.toLocaleString("vi-VN")}<span className="text-sm text-on-surface-variant">/10</span>
              </span>
            )}
            <div className="flex flex-wrap gap-2 ml-auto">
              {!!review?.notes.length && <Btn tone="primary" icon="auto_fix_high" disabled={!!job} onClick={onFix}>Sửa theo góp ý</Btn>}
              <SceneryButton projectId={project.id} aspect={project.aspect} onChanged={onScenery} />
              <Btn icon="record_voice_over" disabled={!!job} onClick={onPolish}>Trau chuốt lời thoại</Btn>
              <Btn icon="movie_edit" disabled={!!job} onClick={onIllustrate}>Dàn dựng hình ảnh</Btn>
              <Btn icon="rate_review" disabled={!!job} onClick={onReview}>{review ? "Kiểm duyệt lại" : "Nhờ AI kiểm duyệt"}</Btn>
              <Btn icon="bookmark_added" disabled={!!job} title="AI đọc lại tập, ghi tóm tắt và tình trạng từng người để tập sau nối đúng" onClick={onWrapUp}>Ghi nhớ cho tập sau</Btn>
              <Btn tone="ghost" icon="restart_alt" disabled={!!job} onClick={() => setRewriting(true)}>Viết lại cả tập</Btn>
            </div>
          </div>
          {!!faceless.length && (
            <p role="status" className="rounded-xl border border-amber-400/30 bg-amber-400/10 p-4 text-sm leading-relaxed text-amber-100">
              Chưa có hình: {faceless.join(", ")}. Vào trang phim, mở từng người rồi tải hình anime lên trước khi dựng.
            </p>
          )}
          <SceneryNotice places={view.unpainted} projectId={project.id} aspect={project.aspect} onChanged={onScenery} />
          <div className={cn("flex flex-wrap items-center gap-x-4 gap-y-2 rounded-xl border px-4 py-3", short ? "border-amber-400/30 bg-amber-400/10" : "border-white/10 bg-white/5")}>
            <p className={cn("text-sm flex-1 min-w-56", short ? "text-amber-100" : "text-on-surface")}>
              Phim dài khoảng {formatSeconds(long)}, bạn chọn {formatSeconds(goal)}.{short && " Kịch bản đang ngắn hơn, bấm Viết thêm để AI thêm cảnh và diễn biến, phần đã có giữ nguyên."}
            </p>
            <Select label="Độ dài mong muốn" className="w-auto" value={minutes} options={lengths} onChange={pickLength} />
            {short && <Btn tone="primary" icon="playlist_add" disabled={!!job} onClick={() => onExtend(Number(minutes))}>Viết thêm cho đủ</Btn>}
          </div>
          <ul className="flex flex-col gap-1 text-xs text-on-surface-variant max-w-prose">
            <li><b className="font-medium text-on-surface">Trau chuốt lời thoại:</b> AI viết lại câu nói cho đúng tính cách, bớt sáo, giữ nguyên diễn biến.</li>
            <li><b className="font-medium text-on-surface">Dàn dựng hình ảnh:</b> AI chọn hình cho lời kể, cách từng người xuất hiện, ai đỡ đòn, chiêu trúng mấy người. Lời thoại giữ nguyên.</li>
            <li>Cảnh nào bị đổi thì duyệt lại cảnh đó.</li>
          </ul>
          {review ? (
            <>
              <p className="text-sm text-on-surface leading-relaxed max-w-prose">{review.verdict}</p>
              {!view.review_stale && review.change && <p className="text-sm text-primary leading-relaxed max-w-prose">{review.change}</p>}
              {!view.review_stale && !!review.ruler && (
                <p className="text-xs text-on-surface-variant max-w-prose">Điểm bằng 10 trừ các lỗi còn lại: lỗi nặng trừ 1,2, lỗi nhẹ trừ 0,4. Lỗi cũ mới phát hiện thì không trừ.</p>
              )}
              {view.review_stale && <p className="text-sm text-amber-200">Kịch bản đã đổi sau lần kiểm duyệt này, góp ý có thể không còn đúng.</p>}
              {general.map((n, i) => (
                <p key={i} className="text-sm text-on-surface-variant leading-relaxed max-w-prose">{n.late && "Mới phát hiện, không trừ điểm: "}{n.problem} {n.fix && `Gợi ý: ${n.fix}`}</p>
              ))}
              {review.notes.length > general.length && <p className="text-xs text-on-surface-variant">Góp ý cho từng cảnh nằm ngay trong cảnh đó ở bên dưới.</p>}
            </>
          ) : (
            <p className="text-sm text-on-surface-variant">AI sẽ đọc soát cốt truyện, xưng hô, lời thoại gượng và chỗ vô lý. Bạn vẫn là người quyết định cuối cùng.</p>
          )}
        </>
      )}
      {confirming && (
        <Confirm
          title="Viết lại cả tập?"
          text="Toàn bộ kịch bản hiện tại của tập này sẽ được thay bằng bản mới, không lấy lại được. Muốn đổi một cảnh thôi thì dùng nút Tả lại cảnh này."
          action="Viết lại"
          onYes={() => { setRewriting(false); onWrite(idea, Number(minutes)); }}
          onClose={() => setConfirming(false)}
        />
      )}
    </section>
  );
}
