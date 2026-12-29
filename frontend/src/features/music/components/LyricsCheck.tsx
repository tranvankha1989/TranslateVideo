import { cn } from "@/lib/utils";
import { useMusicStore } from "@/store/useMusicStore";

function Toggle({ label, hint, on, disabled, onChange }: { label: string; hint: string; on: boolean; disabled?: boolean; onChange: (on: boolean) => void }) {
  return (
    <div className="flex items-center justify-between gap-4 rounded-xl border border-white/10 bg-white/[0.02] px-4 py-3">
      <div>
        <p className="text-sm font-semibold text-on-surface">{label}</p>
        <p className="text-[11px] text-on-surface-variant mt-0.5">{hint}</p>
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={on}
        aria-label={label}
        disabled={disabled}
        onClick={() => onChange(!on)}
        className={cn(
          "relative shrink-0 w-10 h-[22px] rounded-full border transition-colors duration-200 cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed",
          on ? "bg-primary/70 border-primary/60" : "bg-white/10 border-white/15 hover:bg-white/15",
        )}
      >
        <span
          className={cn(
            "absolute top-1/2 -translate-y-1/2 w-4 h-4 rounded-full bg-white shadow transition-all duration-200",
            on ? "left-[20px]" : "left-[2px]",
          )}
        />
      </button>
    </div>
  );
}

/** Công tắc "Viết kỹ": AI viết 2 bản, giám khảo AI chấm chéo rồi sửa. */
export function CarefulToggle({ disabled }: { disabled?: boolean }) {
  const careful = useMusicStore((s) => s.careful);
  const setDraft = useMusicStore((s) => s.setDraft);
  return (
    <Toggle
      label="Viết kỹ"
      hint="AI viết 2 bản lời, giám khảo AI chấm như người nghe lần đầu và sửa bản tốt hơn. Chờ lâu hơn và tốn nhiều lượt Gemini hơn."
      on={careful}
      disabled={disabled}
      onChange={(on) => setDraft({ careful: on })}
    />
  );
}

/** Công tắc phổ nhạc ngay sau khi AI viết lời. */
export function AutoSheetToggle({ disabled }: { disabled?: boolean }) {
  const autoSheet = useMusicStore((s) => s.autoSheet);
  const setDraft = useMusicStore((s) => s.setDraft);
  return (
    <Toggle
      label="Soạn luôn hợp âm và giai điệu"
      hint="Viết lời xong, AI chọn giọng, nhịp, đặt hợp âm và nốt cho từng tiếng để bạn xem và nghe thử trước khi hát."
      on={autoSheet}
      disabled={disabled}
      onChange={(on) => setDraft({ autoSheet: on })}
    />
  );
}

/** Bước AI viết lời đang chạy, để người dùng biết app không bị treo. */
export function LyricsProgressBar() {
  const progress = useMusicStore((s) => s.lyricsProgress);
  const stop = useMusicStore((s) => s.stopLyrics);
  if (!progress) return null;
  const { step, total, label, note, seconds } = progress;
  return (
    <div className="flex flex-col gap-2 text-xs">
      <div className="flex items-center justify-between gap-3">
        <span className="text-on-surface" role="status">
          {step ? (
            <>
              <b className="text-primary">
                Bước {step}/{total}
              </b>{" "}
              · {label}
            </>
          ) : (
            "Đang gửi yêu cầu cho AI"
          )}
        </span>
        <span className="shrink-0 flex items-center gap-3">
          <span className="tabular-nums text-on-surface-variant" aria-hidden>
            {seconds} giây
          </span>
          <button
            type="button"
            onClick={stop}
            className="h-8 px-3 rounded-lg border border-error/40 bg-error/10 text-error font-semibold flex items-center gap-1.5 cursor-pointer hover:bg-error/20 transition-colors"
          >
            <span className="material-symbols-outlined text-[16px]" aria-hidden>
              stop_circle
            </span>
            Dừng lại
          </button>
        </span>
      </div>
      <div className="flex gap-1" aria-hidden>
        {Array.from({ length: total || 4 }, (_, i) => (
          <span
            key={i}
            className={cn(
              "h-1 flex-1 rounded-full",
              i + 1 < step ? "bg-primary" : i + 1 === step ? "bg-primary/60 animate-pulse" : "bg-white/10",
            )}
          />
        ))}
      </div>
      {note && <p className="text-amber-400">{note}</p>}
    </div>
  );
}

/** Điểm và nhận xét của giám khảo cho bản lời đang hiện; người dùng sửa lời thì tự ẩn vì điểm không còn đúng. */
export function LyricsCheckPanel() {
  const check = useMusicStore((s) => s.lyricsCheck);
  const lyrics = useMusicStore((s) => s.lyrics);
  if (!check || check.lyrics !== lyrics) return null;
  const { review, warnings, careful, story } = check;
  if (!review && !warnings.length && !careful && !story) return null;

  return (
    <div className="rounded-xl border border-white/10 bg-white/5 px-4 py-3 flex flex-col gap-3 text-xs">
      {story && (
        <div className="leading-relaxed">
          <p className="text-sm font-semibold text-on-surface">Câu chuyện của bài</p>
          <p className="mt-1 text-on-surface">{story}</p>
          <p className="mt-1 text-on-surface-variant">
            Chưa đúng ý bạn? Kể rõ hơn ở phần ý tưởng (ai, chuyện gì, muốn nói gì) rồi cho AI viết lại.
          </p>
        </div>
      )}
      {review ? (
        <>
          <div className="flex items-baseline justify-between gap-3">
            <span className="text-sm font-semibold text-on-surface">Giám khảo AI chấm lời</span>
            <span className="text-lg font-bold text-primary">{review.score.toFixed(1)}/10</span>
          </div>
          <div className="flex flex-wrap gap-x-4 gap-y-1 text-on-surface-variant">
            {Object.entries(review.scores).map(([label, score]) => (
              <span key={label}>
                {label} <b className="text-on-surface">{score}</b>
              </span>
            ))}
          </div>
          {review.comment && <p className="text-on-surface leading-relaxed">{review.comment}</p>}
          {review.problems.length > 0 && (
            <details>
              <summary className="cursor-pointer text-on-surface-variant hover:text-on-surface">
                {review.problems.length} câu có thể sửa thêm
              </summary>
              <ul className="mt-2 flex flex-col gap-2">
                {review.problems.map((p, i) => (
                  <li key={i} className="leading-relaxed">
                    <span className="text-on-surface">“{p.line}”</span>
                    <br />
                    <span className="text-on-surface-variant">{p.why}</span>
                  </li>
                ))}
              </ul>
            </details>
          )}
        </>
      ) : (
        careful && <p className="text-on-surface-variant">Giám khảo AI chưa chấm được bản lời này (Gemini đang bận).</p>
      )}
      {warnings.length > 0 && (
        <div className="text-amber-400 leading-relaxed">
          <b>Lời vẫn còn chỗ đều như thơ, AI có thể hát như đọc. Nên sửa trước khi tạo nhạc:</b>
          <ul className="mt-1 list-disc pl-4">
            {warnings.map((w) => (
              <li key={w}>{w}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
