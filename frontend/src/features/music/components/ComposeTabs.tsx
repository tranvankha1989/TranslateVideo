import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { useMusicStore } from "@/store/useMusicStore";
import type { CotMode } from "../types";
import { estimateSongSeconds, genSeconds, hostLabel, parallelGpus } from "../utils";
import { CarefulToggle, LyricsCheckPanel, LyricsProgressBar } from "./LyricsCheck";
import { LyricsEditor } from "./LyricsEditor";
import { StylePanel } from "./StylePanel";
import { StylePromptBox } from "./StylePromptBox";
import { GenerationGate } from "./GenerationGate";
import { SavedVoicePicker } from "./SavedVoicePicker";

const COT_MODES: { id: CotMode; label: string; hint: string }[] = [
  { id: "full", label: "Kỹ", hint: "Soạn giai điệu và hòa âm trước khi hát: bài chặt chẽ nhất" },
  { id: "melody", label: "Giai điệu", hint: "Chỉ soạn giai điệu trước: nhanh hơn một chút" },
  { id: "off", label: "Nhanh", hint: "Hát ngay không soạn trước: nhanh nhất, ít bố cục hơn" },
];

/** Gửi lời hiện tại sang worker; dùng chung cho cả 2 tab. */
async function submitSong() {
  const { generate, lyrics, singerId, health } = useMusicStore.getState();
  try {
    const tracks = await generate();
    const minutes = Math.ceil(genSeconds(estimateSongSeconds(lyrics), Boolean(singerId)) / 60);
    toast.success(
      `Đã gửi ${tracks.length} bản sang ${hostLabel(health)}. Mỗi bản mất khoảng ${minutes} phút` +
        (tracks.length > 1
          ? parallelGpus(health) > 1
            ? ` (${parallelGpus(health)} GPU chạy song song)`
            : ", tạo lần lượt từng bản"
          : "") +
        ". Theo dõi ở danh sách bên phải; bạn có thể soạn bài tiếp theo hoặc chuyển trang.",
      { duration: 7000 },
    );
  } catch (e) {
    toast.error((e as Error).message);
  }
}

function lyricsReady(lyrics: string): boolean {
  if (!lyrics.trim()) {
    toast.error("Chưa có lời bài hát.");
    return false;
  }
  if (!/^\s*\[[^\]]+\]\s*$/m.test(lyrics)) {
    toast.error("Lời cần có nhãn đoạn như [Verse], [Chorus].");
    return false;
  }
  return true;
}

function PrimaryButton({
  icon,
  children,
  onClick,
  loading,
  disabled,
  variant = "primary",
}: {
  icon: string;
  children: React.ReactNode;
  onClick: () => void;
  loading?: boolean;
  disabled?: boolean;
  variant?: "primary" | "ghost";
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled || loading}
      className={cn(
        "flex-1 min-w-[160px] px-5 py-3 rounded-xl font-semibold text-sm flex items-center justify-center gap-2 transition-all cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed",
        variant === "primary"
          ? "bg-primary text-black shadow-lg shadow-primary/20 hover:shadow-primary/40"
          : "bg-white/5 border border-white/10 text-on-surface hover:bg-white/10",
      )}
    >
      <span className={cn("material-symbols-outlined text-[20px]", loading && "animate-spin")}>
        {loading ? "progress_activity" : icon}
      </span>
      {children}
    </button>
  );
}

function SectionTitle({ children }: { children: React.ReactNode }) {
  return <h3 className="text-sm font-semibold text-on-surface">{children}</h3>;
}

// ─────────────────────────────── Tab Ý tưởng ───────────────────────────────
const IDEA_EXAMPLES = [
  "Chiều mưa Sài Gòn, nhớ người cũ từng chở mình trên chiếc xe đạp",
  "Gửi mẹ ở quê, con đi làm xa lâu rồi chưa về",
  "Tình yêu tuổi học trò, mùa hoa phượng cuối cấp",
];

export function IdeaTab() {
  const idea = useMusicStore((s) => s.idea);
  const length = useMusicStore((s) => s.length);
  const options = useMusicStore((s) => s.options);
  const setDraft = useMusicStore((s) => s.setDraft);
  const analyzeIdea = useMusicStore((s) => s.analyzeIdea);
  const isWriting = useMusicStore((s) => s.isWritingLyrics);

  const looksLikeLyrics = /^\s*\[(intro|verse|pre-chorus|chorus|bridge|outro|interlude)[^\]]*\]\s*$/im.test(idea);

  const analyze = async () => {
    if (idea.trim().length < 2) {
      toast.error("Hãy kể ý tưởng bài hát trước.");
      return;
    }
    try {
      const res = await analyzeIdea();
      toast.success(`AI đã soạn xong bài "${res.title}". Xem lại lời và phong cách rồi bấm Tạo nhạc.`);
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-col gap-2">
        <SectionTitle>Bài hát của bạn nói về điều gì?</SectionTitle>
        <textarea
          value={idea}
          maxLength={1500}
          disabled={isWriting}
          onChange={(e) => setDraft({ idea: e.target.value })}
          placeholder="Kể bằng lời thường: câu chuyện, hình ảnh, kỷ niệm, cảm xúc bạn muốn gửi gắm..."
          className="min-h-[150px] bg-surface-dim border border-white/10 rounded-xl px-4 py-3 text-sm leading-relaxed text-on-surface focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary/40 resize-y disabled:opacity-60"
        />
        {looksLikeLyrics ? (
          <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 px-3 py-2.5 flex flex-col sm:flex-row sm:items-center gap-2">
            <p className="text-xs text-amber-200 flex-1">
              Đây là <b>lời bài hát</b>, không phải ý tưởng. Muốn hát đúng lời này, hãy đưa sang tab Soạn nhạc.
            </p>
            <button
              type="button"
              onClick={() => {
                setDraft({ lyrics: idea, idea: "", tab: "custom" });
                toast.success("Đã đưa lời sang tab Soạn nhạc.");
              }}
              className="shrink-0 px-3 py-1.5 rounded-lg bg-amber-500/20 border border-amber-500/40 text-amber-200 text-xs font-semibold hover:bg-amber-500/30 cursor-pointer"
            >
              Đưa sang Soạn nhạc →
            </button>
          </div>
        ) : (
          !idea.trim() && (
            <div className="flex flex-wrap gap-1.5">
              {IDEA_EXAMPLES.map((ex) => (
                <button
                  key={ex}
                  type="button"
                  onClick={() => setDraft({ idea: ex })}
                  className="px-3 py-1.5 rounded-full text-[11px] bg-white/5 border border-white/10 text-on-surface-variant hover:text-on-surface hover:border-white/25 cursor-pointer text-left"
                >
                  {ex}
                </button>
              ))}
            </div>
          )
        )}
      </div>

      <div className="flex flex-col gap-2">
        <SectionTitle>Độ dài</SectionTitle>
        <div className="grid grid-cols-3 gap-2">
          {(options?.lengths || []).map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => setDraft({ length: opt.id as typeof length })}
              aria-pressed={length === opt.id}
              className={cn(
                "rounded-xl border px-3 py-2.5 text-left transition-all cursor-pointer",
                length === opt.id
                  ? "border-primary/60 bg-primary/10"
                  : "border-white/10 bg-white/5 hover:border-white/25",
              )}
            >
              <div className={cn("text-xs font-semibold", length === opt.id ? "text-primary" : "text-on-surface")}>
                {opt.label}
              </div>
              <div className="text-[10px] text-on-surface-variant mt-0.5">{opt.hint}</div>
            </button>
          ))}
        </div>
      </div>

      <SavedVoicePicker />

      <details className="group rounded-xl border border-white/10 bg-white/[0.02]">
        <summary className="px-4 py-3 cursor-pointer select-none flex items-center justify-between gap-2">
          <span className="text-sm font-semibold text-on-surface">
            Giọng hát &amp; phong cách
            <span className="ml-2 text-xs font-normal text-on-surface-variant">
              không bắt buộc · để trống thì AI tự chọn
            </span>
          </span>
          <span className="material-symbols-outlined text-[18px] text-on-surface-variant transition-transform group-open:rotate-180">
            expand_more
          </span>
        </summary>
        <div className="px-4 pb-4">
          <StylePanel only={["genre", "vocal", "emotions"]} />
        </div>
      </details>

      <CarefulToggle disabled={isWriting} />

      <GenerationGate>
        <PrimaryButton icon="auto_awesome" onClick={analyze} loading={isWriting}>
          {isWriting ? "AI đang phân tích và soạn lời..." : "Phân tích ý tưởng"}
        </PrimaryButton>
      </GenerationGate>
      <LyricsProgressBar />
      <p className="text-[11px] text-on-surface-variant text-center -mt-2">
        AI soạn lời, đặt tên bài và chọn giọng hát, cảm xúc, nhịp độ phù hợp, rồi chuyển sang tab Soạn nhạc để bạn
        duyệt trước khi tạo.
      </p>
    </div>
  );
}

// ─────────────────────────────── Tab Soạn nhạc ─────────────────────────────
export function CustomTab() {
  const title = useMusicStore((s) => s.title);
  const lyrics = useMusicStore((s) => s.lyrics);
  const idea = useMusicStore((s) => s.idea);
  const variants = useMusicStore((s) => s.variants);
  const cot = useMusicStore((s) => s.cot);
  const seed = useMusicStore((s) => s.seed);
  const setDraft = useMusicStore((s) => s.setDraft);
  const health = useMusicStore((s) => s.health);
  const gpus = parallelGpus(health);
  const writeLyrics = useMusicStore((s) => s.writeLyrics);
  const isWriting = useMusicStore((s) => s.isWritingLyrics);
  const isGenerating = useMusicStore((s) => s.isGenerating);
  const aiDrafted = useMusicStore((s) => s.aiDrafted);

  const polish = async () => {
    if (!lyrics.trim() && idea.trim().length < 2) {
      toast.error("Hãy nhập lời nháp hoặc ý tưởng ở tab Ý tưởng trước.");
      return;
    }
    if (idea.trim().length < 2) setDraft({ idea: title.trim() || "Hoàn thiện lời nháp của tôi" });
    try {
      await writeLyrics(Boolean(lyrics.trim()));
      toast.success("AI đã chỉnh lời cho dễ hát hơn.");
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  const generate = () => {
    if (lyricsReady(lyrics)) submitSong();
  };

  return (
    <div className="flex flex-col gap-5">
      {aiDrafted && (
        <div className="rounded-xl border border-primary/30 bg-primary/10 px-4 py-3 flex items-start gap-3">
          <span className="material-symbols-outlined text-primary text-[20px] mt-0.5">auto_awesome</span>
          <div className="flex-1 text-xs text-on-surface leading-relaxed">
            <b>AI đã soạn lời và chọn phong cách</b> từ ý tưởng của bạn. Đọc lại lời, chỉnh giọng hát nếu muốn,
            rồi bấm <b>Tạo nhạc</b> ở cuối trang.
          </div>
          <button
            type="button"
            onClick={() => setDraft({ tab: "idea" })}
            className="shrink-0 text-xs text-primary hover:underline cursor-pointer"
          >
            Sửa ý tưởng
          </button>
        </div>
      )}
      <label className="flex flex-col gap-2">
        <SectionTitle>Tên bài</SectionTitle>
        <input
          type="text"
          value={title}
          maxLength={200}
          onChange={(e) => setDraft({ title: e.target.value })}
          placeholder="Để trống = Bài hát mới"
          className="bg-surface-dim border border-white/10 rounded-xl px-4 py-2.5 text-sm text-on-surface focus:outline-none focus:border-primary"
        />
      </label>

      <div className="flex flex-col gap-2">
        <div className="flex items-center justify-between gap-2">
          <SectionTitle>Lời bài hát</SectionTitle>
          <button
            type="button"
            onClick={polish}
            disabled={isWriting || isGenerating}
            className="text-xs px-3 py-1.5 rounded-lg bg-primary/10 text-primary border border-primary/30 hover:bg-primary/20 flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
          >
            <span className={cn("material-symbols-outlined text-[16px]", isWriting && "animate-spin")}>
              {isWriting ? "progress_activity" : "auto_fix_high"}
            </span>
            {isWriting
              ? "AI đang viết và biên tập lời..."
              : lyrics.trim()
                ? "AI chỉnh lời cho dễ hát"
                : "AI viết lời từ ý tưởng"}
          </button>
        </div>
        <LyricsEditor value={lyrics} onChange={(v) => setDraft({ lyrics: v })} disabled={isWriting} />
        <LyricsProgressBar />
        <LyricsCheckPanel />
        <CarefulToggle disabled={isWriting} />
      </div>

      <div className="flex flex-col gap-3">
        <SavedVoicePicker />
        <SectionTitle>Giọng hát & cảm xúc</SectionTitle>
        <StylePanel showAdvanced />
        <StylePromptBox />
      </div>

      <details className="group rounded-xl border border-white/10 bg-white/[0.02]">
        <summary className="px-4 py-3 text-sm font-semibold text-on-surface cursor-pointer select-none flex items-center justify-between">
          Nâng cao
          <span className="material-symbols-outlined text-[18px] transition-transform group-open:rotate-180">
            expand_more
          </span>
        </summary>
        <div className="px-4 pb-4 flex flex-col gap-4">
          <div className="flex flex-col gap-2">
            <span className="text-xs font-semibold text-on-surface-variant">
              Số bản tạo cùng lúc (mỗi bản hát khác nhau, chọn bản hay nhất)
            </span>
            <div className="flex gap-1.5">
              {[1, 2, 3, 4].map((n) => (
                <button
                  key={n}
                  type="button"
                  onClick={() => setDraft({ variants: n })}
                  aria-pressed={variants === n}
                  className={cn(
                    "w-11 h-9 rounded-lg text-sm border cursor-pointer transition-all",
                    variants === n
                      ? "bg-primary/20 border-primary/60 text-primary font-semibold"
                      : "bg-white/5 border-white/10 text-on-surface-variant hover:border-white/25",
                  )}
                >
                  {n}
                </button>
              ))}
            </div>
            {variants > gpus && (
              <p className="text-[11px] text-amber-400">
                {hostLabel(health)} chạy {gpus} bản cùng lúc: các bản còn lại phải chờ, tổng thời gian gấp{" "}
                {Math.ceil(variants / gpus)} lần.
              </p>
            )}
          </div>

          <div className="flex flex-col gap-2">
            <span className="text-xs font-semibold text-on-surface-variant">Soạn nhạc trước khi hát</span>
            <div className="grid grid-cols-3 gap-1.5">
              {COT_MODES.map((m) => (
                <button
                  key={m.id}
                  type="button"
                  title={m.hint}
                  onClick={() => setDraft({ cot: m.id })}
                  aria-pressed={cot === m.id}
                  className={cn(
                    "h-9 rounded-lg text-xs border cursor-pointer transition-all",
                    cot === m.id
                      ? "bg-primary/20 border-primary/60 text-primary font-semibold"
                      : "bg-white/5 border-white/10 text-on-surface-variant hover:border-white/25",
                  )}
                >
                  {m.label}
                </button>
              ))}
            </div>
            <p className="text-[11px] text-on-surface-variant">{COT_MODES.find((m) => m.id === cot)?.hint}</p>
          </div>

          <label className="flex flex-col gap-2">
            <span className="text-xs font-semibold text-on-surface-variant">
              Seed (để trống = ngẫu nhiên; cùng seed + cùng lời = bài giống nhau)
            </span>
            <input
              type="number"
              min={0}
              value={seed ?? ""}
              onChange={(e) => {
                const n = parseInt(e.target.value, 10);
                // Tự sửa seed thì không còn là "giọng đã giữ" nữa
                setDraft({ seed: Number.isFinite(n) && n >= 0 ? Math.min(n, 2 ** 31 - 1) : null, voiceId: null });
              }}
              placeholder="Ngẫu nhiên"
              className="w-48 bg-surface-dim border border-white/10 rounded-lg px-3 py-2 text-sm text-on-surface focus:outline-none focus:border-primary"
            />
          </label>
        </div>
      </details>

      <GenerationGate>
        <PrimaryButton icon="music_note" onClick={generate} loading={isGenerating} disabled={isWriting}>
          Tạo nhạc{variants > 1 ? ` (${variants} bản)` : ""}
        </PrimaryButton>
      </GenerationGate>
    </div>
  );
}
