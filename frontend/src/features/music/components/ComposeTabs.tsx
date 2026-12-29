import { useRef, useState } from "react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { useMusicStore } from "@/store/useMusicStore";
import type { CotMode } from "../types";
import { estimateSongSeconds, formatDuration, genSeconds, hostLabel, parallelGpus } from "../utils";
import { ActionBar, ComposeSteps, type ComposeStep } from "./ComposeSteps";
import { AutoSheetToggle, CarefulToggle, LyricsCheckPanel, LyricsProgressBar } from "./LyricsCheck";
import { LyricsEditor } from "./LyricsEditor";
import { ApiError, StoppedError } from "../api";
import { hasChords, sameLyrics, stripChords } from "../chords";
import { imagesToBase64 } from "../images";
import { SheetPanel } from "./SheetPanel";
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
async function submitSong(withSheet = true) {
  const { generate, lyrics, singerId, health } = useMusicStore.getState();
  try {
    const tracks = await generate(withSheet);
    const minutes = Math.ceil(genSeconds(estimateSongSeconds(stripChords(lyrics)), Boolean(singerId)) / 60);
    toast.success(
      `Đã gửi ${tracks.length} bản sang ${hostLabel(health)}. Mỗi bản mất khoảng ${minutes} phút` +
        (tracks.length > 1
          ? parallelGpus(health) > 1
            ? ` (${parallelGpus(health)} GPU chạy song song)`
            : ", tạo lần lượt từng bản"
          : "") +
        ". Lời vẫn giữ nguyên ở đây; muốn soạn bài khác thì bấm Bài mới.",
      { duration: 7000 },
    );
  } catch (e) {
    // 409: máy hát bản cũ chưa hát theo bản nhạc được, cho làm tiếp theo cách cũ
    const old = e instanceof ApiError && e.status === 409;
    toast.error((e as Error).message, old ? { duration: 15000, action: { label: "Cứ tạo, bỏ bản nhạc", onClick: () => submitSong(false) } } : undefined);
  }
}

/** Soạn hợp âm, giai điệu sau khi AI viết lời xong. Lỗi thì vẫn còn lời để dùng. */
async function autoCompose() {
  const { composeSheet } = useMusicStore.getState();
  try {
    await composeSheet();
    toast.success("Đã soạn xong hợp âm và giai điệu. Bấm Nghe thử để nghe.");
  } catch (e) {
    toast.error(`Lời đã xong nhưng chưa soạn được giai điệu: ${(e as Error).message}`);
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

export function IdeaTab({ bar }: { bar: HTMLElement | null }) {
  const idea = useMusicStore((s) => s.idea);
  const length = useMusicStore((s) => s.length);
  const options = useMusicStore((s) => s.options);
  const setDraft = useMusicStore((s) => s.setDraft);
  const analyzeIdea = useMusicStore((s) => s.analyzeIdea);
  const isWriting = useMusicStore((s) => s.isWritingLyrics);
  const autoSheet = useMusicStore((s) => s.autoSheet);

  const looksLikeLyrics = /^\s*\[(intro|verse|pre-chorus|chorus|bridge|outro|interlude)[^\]]*\]\s*$/im.test(idea);

  const analyze = async () => {
    if (idea.trim().length < 2) {
      toast.error("Hãy kể ý tưởng bài hát trước.");
      return;
    }
    try {
      const res = await analyzeIdea();
      toast.success(`AI đã soạn xong bài "${res.title}". Xem lại lời và phong cách rồi bấm Tạo nhạc.`);
      if (autoSheet) void autoCompose();
    } catch (e) {
      if (e instanceof StoppedError) toast.info(e.message);
      else toast.error((e as Error).message);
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
      <AutoSheetToggle disabled={isWriting} />

      <ActionBar
        slot={bar}
        summary={
          isWriting ? (
            <LyricsProgressBar />
          ) : (
            "AI đọc ý tưởng rồi viết lời, chọn thể loại, giọng hát và cảm xúc. Bạn xem lại và duyệt trước khi tạo."
          )
        }
      >
        <GenerationGate>
          <PrimaryButton icon="auto_awesome" onClick={analyze} loading={isWriting}>
            {isWriting ? "AI đang soạn lời..." : "Phân tích ý tưởng"}
          </PrimaryButton>
        </GenerationGate>
      </ActionBar>
    </div>
  );
}

// ─────────────────────────────── Tab Soạn nhạc ─────────────────────────────
export function CustomTab({ bar }: { bar: HTMLElement | null }) {
  const title = useMusicStore((s) => s.title);
  const lyrics = useMusicStore((s) => s.lyrics);
  const idea = useMusicStore((s) => s.idea);
  const variants = useMusicStore((s) => s.variants);
  const cot = useMusicStore((s) => s.cot);
  const seed = useMusicStore((s) => s.seed);
  const byLine = useMusicStore((s) => s.byLine);
  const setDraft = useMusicStore((s) => s.setDraft);
  const health = useMusicStore((s) => s.health);
  const gpus = parallelGpus(health);
  const writeLyrics = useMusicStore((s) => s.writeLyrics);
  const isWriting = useMusicStore((s) => s.isWritingLyrics);
  const isGenerating = useMusicStore((s) => s.isGenerating);
  const aiDrafted = useMusicStore((s) => s.aiDrafted);
  const style = useMusicStore((s) => s.style);
  const setStyle = useMusicStore((s) => s.setStyle);
  const options = useMusicStore((s) => s.options);
  const singerId = useMusicStore((s) => s.singerId);
  const singer = useMusicStore((s) => s.singers.find((v) => v.id === s.singerId)?.name);
  const voice = useMusicStore((s) => s.savedVoices.find((v) => v.id === s.voiceId)?.name);
  const [step, setStep] = useState(0);
  const sheet = useMusicStore((s) => s.sheet);
  const sheetBusy = useMusicStore((s) => s.sheetBusy);
  const readSheet = useMusicStore((s) => s.readSheet);
  const picker = useRef<HTMLInputElement>(null);

  const readImages = async (files: File[]) => {
    if (useMusicStore.getState().sheetBusy) return;
    try {
      const { hasNotes, note, undo } = await readSheet(await imagesToBase64(files));
      const extra = note ? ` AI ghi chú: ${note}` : "";
      toast.success(
        (hasNotes
          ? "Đã đọc xong tờ nhạc. Hãy so lại với ảnh và nghe thử, vì AI có thể đọc nhầm vài nốt."
          : "Ảnh không có khuông nhạc đọc được nên app chỉ lấy lời và hợp âm.") + extra,
        { duration: 12000, action: { label: "Lấy lại bản cũ", onClick: undo } },
      );
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  const polish = async () => {
    if (!lyrics.trim() && idea.trim().length < 2) {
      toast.error("Hãy nhập lời nháp hoặc ý tưởng ở tab Ý tưởng trước.");
      return;
    }
    if (idea.trim().length < 2) setDraft({ idea: title.trim() || "Hoàn thiện lời nháp của tôi" });
    const hadSheet = Boolean(sheet);
    try {
      await writeLyrics(Boolean(lyrics.trim()));
      toast.success("AI đã chỉnh lời cho dễ hát hơn.");
      if (hadSheet) void autoCompose();
    } catch (e) {
      if (e instanceof StoppedError) toast.info(e.message);
      else toast.error((e as Error).message);
    }
  };

  const generate = () => {
    if (!lyricsReady(lyrics)) return setStep(0);
    if (sheet && !sameLyrics(lyrics, sheet.sheet.lyrics)) {
      setStep(0);
      toast.error("Lời đã đổi nên bản nhạc không còn khớp. Hãy soạn lại, hoặc bấm Bỏ bản nhạc.");
      return;
    }
    if (!sheet && hasChords(lyrics)) {
      setStep(0);
      toast("Lời của bạn có hợp âm. AI soạn giai điệu theo hợp âm trước, bạn nghe thử rồi bấm Tạo nhạc lần nữa.", { duration: 8000 });
      void autoCompose();
      return;
    }
    submitSong();
  };

  const ownPrompt = Boolean(style.prompt?.trim());
  const label = (key: "vocal" | "genre", id: string | null) =>
    options?.groups.find((g) => g.key === key)?.options.find((o) => o.id === id)?.label;
  const songSeconds = lyrics.trim() ? (sheet?.seconds ?? estimateSongSeconds(stripChords(lyrics))) : 0;
  const singerName = singer ?? voice ?? label("vocal", style.vocal) ?? "AI tự chọn";
  const genreName = ownPrompt ? "Prompt riêng" : (label("genre", style.genre) ?? "AI tự chọn");
  const steps: ComposeStep[] = [
    { title: "Lời bài hát", now: songSeconds ? `Dài ${formatDuration(songSeconds)}` : "Chưa có lời", icon: "lyrics", done: songSeconds > 0 },
    { title: "Giọng hát", now: singerName, icon: "record_voice_over", done: singerName !== "AI tự chọn" },
    { title: "Phong cách", now: genreName, icon: "piano", done: genreName !== "AI tự chọn" },
    { title: "Tùy chọn", now: `${variants} bản · ${COT_MODES.find((m) => m.id === cot)?.label}`, icon: "tune" },
  ];

  return (
    <div className="flex flex-col gap-5">
      {aiDrafted && (
        <div className="rounded-xl border border-primary/30 bg-primary/10 px-4 py-3 flex items-start gap-3">
          <span className="material-symbols-outlined text-primary text-[20px] mt-0.5">auto_awesome</span>
          <div className="flex-1 text-xs text-on-surface leading-relaxed">
            <b>AI đã soạn lời và chọn phong cách</b> từ ý tưởng của bạn. Đọc lại lời, chỉnh giọng hát nếu muốn,
            rồi bấm <b>Tạo nhạc</b> ở thanh bên dưới.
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
      <ComposeSteps steps={steps} current={step} onChange={setStep} />

      {step === 0 && (
        <>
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
              <SectionTitle>Lời bài hát, hợp âm hoặc ảnh tờ nhạc</SectionTitle>
              <button
                type="button"
                onClick={polish}
                disabled={isWriting || isGenerating || Boolean(sheetBusy)}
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
            <LyricsEditor value={lyrics} onChange={(v) => setDraft({ lyrics: v })} disabled={isWriting || Boolean(sheetBusy)} seconds={sheet?.seconds} onImages={readImages} />
            <input
              ref={picker}
              type="file"
              accept="image/png,image/jpeg,image/webp"
              multiple
              hidden
              onChange={(e) => {
                const files = [...(e.target.files ?? [])];
                e.target.value = "";
                if (files.length) void readImages(files);
              }}
            />
            {!isWriting && <SheetPanel onPickImage={() => picker.current?.click()} />}
            <LyricsCheckPanel />
            <CarefulToggle disabled={isWriting} />
          </div>

        </>
      )}

      {step === 1 && (
        <>
          <SavedVoicePicker />
          {ownPrompt && (
            <p className="rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-xs leading-relaxed text-amber-200">
              Bạn đang dùng prompt riêng ở bước Phong cách, nên các nút dưới đây tạm không có tác dụng.{" "}
              <button type="button" onClick={() => setStyle({ prompt: "" })} className="text-primary hover:underline cursor-pointer">
                Dùng lại theo lựa chọn
              </button>
            </p>
          )}
          <StylePanel only={["vocal", "timbres", "techniques", "emotions", "arc"]} />
        </>
      )}

      {step === 2 && (
        <>
          <StylePanel only={["genre", "tempo"]} showAdvanced />
          <StylePromptBox />
        </>
      )}

      {step === 3 && (
        <div className="flex flex-col gap-6">
          <div className="flex flex-col gap-2">
            <span className="text-xs font-semibold text-on-surface-variant">Khi hát xong</span>
            <div role="radiogroup" aria-label="Khi hát xong" className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {[
                { on: true, label: "Duyệt từng câu trước", hint: "Nghe riêng giọng hát từng câu, sửa chữ, hát lại câu chưa ưng, rồi mới ghép nhạc." },
                { on: false, label: "Ghép nhạc luôn", hint: "Ra bài hoàn chỉnh ngay." },
              ].map((o) => (
                <button
                  key={o.label}
                  type="button"
                  role="radio"
                  aria-checked={(byLine && !singerId) === o.on}
                  disabled={o.on && Boolean(singerId)}
                  onClick={() => setDraft({ byLine: o.on })}
                  className={cn(
                    "rounded-xl border px-4 py-3 text-left transition-colors cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed",
                    (byLine && !singerId) === o.on ? "border-primary/60 bg-primary/10" : "border-white/10 bg-white/5 hover:border-white/25",
                  )}
                >
                  <span className={cn("block text-sm font-semibold", (byLine && !singerId) === o.on ? "text-primary" : "text-on-surface")}>{o.label}</span>
                  <span className="block mt-1 text-xs leading-relaxed text-on-surface-variant">{o.hint}</span>
                </button>
              ))}
            </div>
            {singerId && <p className="text-xs text-on-surface-variant">Bài đổi sang giọng ca sĩ đã lưu thì chưa duyệt từng câu được.</p>}
          </div>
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
            {sheet && <p className="text-xs text-on-surface-variant">Bài này có bản nhạc soạn sẵn nên luôn hát theo bản đó.</p>}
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
      )}

      <ActionBar
        slot={bar}
        summary={
          isWriting ? (
            <LyricsProgressBar />
          ) : songSeconds ? (
            <>
              <span className="block truncate text-sm font-semibold text-on-surface">{title.trim() || "Bài hát mới"}</span>
              Dài khoảng {formatDuration(songSeconds)}, tạo mất khoảng{" "}
              {Math.ceil((genSeconds(songSeconds, Boolean(singerId)) * Math.ceil(variants / gpus)) / 60)} phút
              {health?.host && ` trên ${hostLabel(health)}`}
            </>
          ) : (
            "Chưa có lời bài hát. Viết ở bước 1, hoặc kể ý tưởng để AI viết giúp."
          )
        }
      >
        <GenerationGate>
          <PrimaryButton icon="music_note" onClick={generate} loading={isGenerating} disabled={isWriting || Boolean(sheetBusy)}>
            Tạo nhạc{variants > 1 ? ` (${variants} bản)` : ""}
          </PrimaryButton>
        </GenerationGate>
      </ActionBar>
    </div>
  );
}
