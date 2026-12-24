import { useEffect, useState } from "react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { useTTSStore } from "@/store/useTTSStore";
import { filmApi, playLine } from "../api";
import type { FilmOverview, FilmVoice, VoiceSuggestion } from "../types";
import { Btn, Modal } from "./ui";

interface AutoVoicesProps {
  film: FilmOverview;
  onDone: (p: FilmOverview) => void;
}

const same = (a: FilmVoice, b: FilmVoice) => a.voice_id === b.voice_id && a.pitch === b.pitch && a.speed === b.speed;

/** Nút "Tự chọn giọng cho cả phim": app đề xuất, người dùng nghe rồi mới lưu. */
export function AutoVoices({ film, onDone }: AutoVoicesProps) {
  const voices = useTTSStore((s) => s.voices);
  const fetchVoices = useTTSStore((s) => s.fetchVoices);
  const [rows, setRows] = useState<VoiceSuggestion[] | null>(null);
  const [picked, setPicked] = useState(new Set<string>());
  const [busy, setBusy] = useState("");

  useEffect(() => {
    if (rows && !voices.length) void fetchVoices();
  }, [rows, voices.length, fetchVoices]);

  const work = async (key: string, fn: () => Promise<unknown>) => {
    setBusy(key);
    try {
      await fn();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy("");
    }
  };

  const person = (id: string) => film.characters.find((c) => c.id === id);
  const open = () => work("open", async () => {
    const list = (await filmApi.suggestVoices(film.id)).voices;
    setPicked(new Set(list.filter((r) => !r.own && !same(r.voice, person(r.id)!.voice)).map((r) => r.id)));
    setRows(list);
  });
  const save = () => work("save", async () => {
    const chosen = rows!.filter((r) => picked.has(r.id)).map(({ id, voice }) => ({ id, voice }));
    onDone(await filmApi.saveVoices(film.id, chosen));
    toast.success(`Đã đổi giọng cho ${chosen.length} nhân vật.`);
    setRows(null);
  });

  const describe = (v: FilmVoice) => {
    if (!v.voice_id) return "chưa có giọng";
    const name = voices.find((x) => x.id === v.voice_id)?.name ?? "giọng cũ không còn trong máy";
    return `${name} (trầm bổng ${v.pitch > 0 ? "+" : ""}${v.pitch}, tốc độ ${v.speed.toFixed(2)})`;
  };

  return (
    <>
      <Btn icon="record_voice_over" busy={busy === "open"} disabled={!film.characters.length} onClick={open}>Tự chọn giọng cho cả phim</Btn>
      {rows && (
        <Modal
          title="Giọng app đề xuất"
          onClose={() => setRows(null)}
          footer={<><Btn onClick={() => setRows(null)}>Thôi</Btn><Btn tone="primary" icon="check" busy={busy === "save"} disabled={!picked.size} onClick={save}>Đổi giọng {picked.size} nhân vật</Btn></>}
        >
          <div className="flex flex-col gap-3">
            <p className="text-sm text-on-surface-variant leading-relaxed">
              Chọn theo giới tính, tuổi, vai trò và tính cách, mỗi người một giọng khác nhau. Người bạn đã tự chọn giọng thì không bị đánh dấu.
              Cảnh đã dựng video có người đổi giọng sẽ phải dựng lại.
            </p>
            {rows.map((r) => {
              const c = person(r.id);
              if (!c) return null;
              const keep = same(r.voice, c.voice);
              const on = picked.has(r.id);
              return (
                <div key={r.id} className={cn("flex flex-wrap items-center gap-3 rounded-xl border p-3", on ? "border-primary/60 bg-primary/10" : "border-white/10 bg-white/5")}>
                  <label className={cn("flex flex-1 min-w-56 gap-3", !keep && "cursor-pointer")}>
                    <input
                      type="checkbox" checked={on} disabled={keep} className="size-4 mt-1 shrink-0 accent-primary"
                      onChange={() => setPicked((s) => { const n = new Set(s); if (!n.delete(r.id)) n.add(r.id); return n; })}
                    />
                    <span className="flex flex-col gap-1 min-w-0 text-xs text-on-surface-variant leading-relaxed">
                      <span className="text-sm font-semibold text-on-surface">{c.name}{r.own && <span className="text-xs font-normal text-primary"> bạn đã tự chọn giọng</span>}</span>
                      {keep ? <span>Giữ nguyên: {describe(c.voice)}</span> : <><span>Đang dùng: {describe(c.voice)}</span><span className="text-on-surface">Đề xuất: {describe(r.voice)}</span></>}
                      {r.why && <span>Lý do: {r.why}</span>}
                    </span>
                  </label>
                  <Btn
                    icon="volume_up" busy={busy === r.id} disabled={!r.voice.voice_id || (!!busy && busy !== r.id)} aria-label={`Nghe giọng đề xuất cho ${c.name}`}
                    onClick={() => work(r.id, () => playLine(film.id, `Ta là ${c.name}. Ta đã tìm ngươi suốt mười năm.`, r.voice))}
                  >
                    Nghe
                  </Btn>
                </div>
              );
            })}
          </div>
        </Modal>
      )}
    </>
  );
}
