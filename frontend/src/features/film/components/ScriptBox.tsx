import { useState } from "react";
import { cn } from "@/lib/utils";
import { EPISODE_LENGTHS } from "../options";
import type { EpisodeView, FilmJob } from "../types";
import { Btn, Confirm, Field, inputClass, Progress, Select } from "./ui";

interface ScriptBoxProps {
  view: EpisodeView;
  job: FilmJob | null;
  onSource: (source: string) => Promise<void>;
  onWrite: (idea: string, minutes: number) => void;
  onReview: () => void;
  onFix: () => void;
  onPolish: () => void;
  onCancel: () => void;
  onAddScene: () => void;
}

/** Bước 1: viết kịch bản và nghe người kiểm duyệt AI góp ý. */
export function ScriptBox({ view, job, onSource, onWrite, onReview, onFix, onPolish, onCancel, onAddScene }: ScriptBoxProps) {
  const { episode, project } = view;
  const [idea, setIdea] = useState(episode.idea);
  const [minutes, setMinutes] = useState(String(episode.minutes));
  const [rewriting, setRewriting] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const hasSource = !!episode.source.trim();
  const empty = !episode.scenes.length;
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
      {empty || rewriting ? (
        <>
          <h2 className="text-lg font-semibold text-on-surface">{!empty ? "Viết lại cả tập" : hasSource ? "Viết phân cảnh từ kịch bản gốc" : "Tập này kể chuyện gì?"}</h2>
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
          <Field label={hasSource ? "Dặn thêm biên kịch (không bắt buộc)" : "Ý tưởng"} hint={hasSource ? "AI bám sát kịch bản gốc ở trên. Chỉ ghi khi bạn muốn đổi gì đó." : "Vài câu là đủ. AI đọc các tập trước, tính cách nhân vật và chuyện còn dang dở rồi viết tiếp."}>
            <textarea
              rows={hasSource ? 2 : 4}
              maxLength={3000}
              className={inputClass}
              value={idea}
              placeholder={hasSource ? "Ví dụ: thêm một trận đánh ở cuối tập" : "Ví dụ: Kiếm khách lên núi tuyết tìm thợ rèn làm lại thanh kiếm, nhưng ông thợ rèn không chịu"}
              onChange={(e) => setIdea(e.target.value)}
            />
          </Field>
          <div className="flex flex-wrap items-end gap-3">
            <Field label="Độ dài"><Select value={minutes} options={EPISODE_LENGTHS} onChange={setMinutes} /></Field>
            <Btn tone="primary" icon="auto_awesome" disabled={!project.characters.length} onClick={() => (empty ? onWrite(idea, Number(minutes)) : setConfirming(true))}>Viết kịch bản</Btn>
            {empty ? <Btn icon="edit" disabled={!project.characters.length} onClick={onAddScene}>Tự viết tay</Btn> : <Btn onClick={() => setRewriting(false)}>Thôi</Btn>}
          </div>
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
              <Btn icon="record_voice_over" disabled={!!job} onClick={onPolish}>Trau chuốt lời thoại</Btn>
              <Btn icon="rate_review" disabled={!!job} onClick={onReview}>{review ? "Kiểm duyệt lại" : "Nhờ AI kiểm duyệt"}</Btn>
              <Btn tone="ghost" icon="restart_alt" disabled={!!job} onClick={() => setRewriting(true)}>Viết lại cả tập</Btn>
            </div>
          </div>
          <p className="text-xs text-on-surface-variant max-w-prose">Trau chuốt lời thoại: AI viết lại câu nói cho đúng tính cách, bớt sáo, giữ nguyên diễn biến. Cảnh nào đổi lời thì duyệt lại cảnh đó.</p>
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
