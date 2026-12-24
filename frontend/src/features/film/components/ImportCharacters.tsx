import { useRef, useState } from "react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { filmApi } from "../api";
import { CHARACTER_PROMPT, formName, moveOf, MOVES, roleName, WEAPONS } from "../options";
import type { CharacterDraft, FilmOverview } from "../types";
import { Btn, Icon, inputClass, Modal } from "./ui";

const ACCEPT = ".txt,.md,.docx";

async function copyPrompt() {
  try {
    await navigator.clipboard.writeText(CHARACTER_PROMPT);
    toast.success("Đã chép câu lệnh. Dán vào ChatGPT hoặc Gemini.");
  } catch {
    toast.error("Không chép được. Hãy thử lại.");
  }
}

/** Chép câu lệnh cho AI → dán câu trả lời (hoặc chọn file) → trả về các nhân vật đọc được. */
export function CharacterReader({ projectId, onRead }: { projectId: string; onRead: (found: CharacterDraft[]) => void }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState<"" | "text" | "file">("");
  const picker = useRef<HTMLInputElement>(null);

  const read = async (from: File | string | undefined) => {
    if (!from) return;
    setBusy(typeof from === "string" ? "text" : "file");
    try {
      onRead((await filmApi.readCharacters(projectId, from)).characters);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy("");
    }
  };

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col items-start gap-2">
        <p className="text-sm text-on-surface"><b>1.</b> Chép câu lệnh, dán vào ChatGPT hoặc Gemini, thay dòng cốt truyện bằng truyện của bạn. AI thiết kế luôn kỹ năng cho từng người.</p>
        <Btn icon="content_copy" onClick={() => void copyPrompt()}>Chép câu lệnh cho AI</Btn>
      </div>
      <div className="flex flex-col gap-2">
        <label className="flex flex-col gap-2 text-sm text-on-surface">
          <span><b>2.</b> Chép câu trả lời của AI rồi dán vào đây.</span>
          <textarea rows={6} className={inputClass} value={text} placeholder={"Tên: Tiểu Lôi\nVai trò: Nhân vật chính\nTính cách: …"} onChange={(e) => setText(e.target.value)} />
        </label>
        <div className="flex flex-wrap items-center gap-2">
          <Btn tone="primary" icon="person_search" busy={busy === "text"} disabled={!text.trim() || !!busy} onClick={() => void read(text)}>Đọc nhân vật</Btn>
          <input ref={picker} type="file" accept={ACCEPT} className="hidden" onChange={(e) => { void read(e.target.files?.[0]); e.target.value = ""; }} />
          <Btn icon="upload_file" busy={busy === "file"} disabled={!!busy} onClick={() => picker.current?.click()}>Hoặc chọn file .txt, Word</Btn>
        </div>
      </div>
      <p className="text-xs text-on-surface-variant leading-relaxed">
        Đúng mẫu thì app đọc ngay. Viết tự do thì chữ được gửi tới Gemini để đọc giúp, cần Gemini API Key.
      </p>
    </div>
  );
}

/** Nhập nhiều nhân vật một lần: dán hoặc chọn file → người dùng xem lại → lưu. */
export function ImportCharacters({ film, onDone }: { film: FilmOverview; onDone: (film: FilmOverview) => void }) {
  const [open, setOpen] = useState(false);
  const [found, setFound] = useState<CharacterDraft[] | null>(null);
  return (
    <>
      <Btn icon="group_add" onClick={() => setOpen(true)}>Nhập nhiều nhân vật</Btn>
      {open && (
        <Modal title="Nhập nhiều nhân vật" onClose={() => setOpen(false)}>
          <CharacterReader projectId={film.id} onRead={(list) => { setFound(list); setOpen(false); }} />
        </Modal>
      )}
      {found && <Review film={film} found={found} onClose={() => setFound(null)} onDone={onDone} />}
    </>
  );
}

function Review({ film, found, onClose, onDone }: {
  film: FilmOverview; found: CharacterDraft[]; onClose: () => void; onDone: (film: FilmOverview) => void;
}) {
  const [picked, setPicked] = useState(() => new Set(found.map((c) => c.name)));
  const [busy, setBusy] = useState(false);
  const exists = (name: string) => film.characters.some((c) => c.name.toLowerCase() === name.toLowerCase());

  const save = async () => {
    setBusy(true);
    try {
      onDone(await filmApi.importCharacters(film.id, found.filter((c) => picked.has(c.name))));
      toast.success(`Đã lưu ${picked.size} nhân vật. Bấm Sửa ở từng người để chọn hình và giọng.`);
      onClose();
    } catch (e) {
      toast.error((e as Error).message);
      setBusy(false);
    }
  };

  return (
    <Modal
      title={`Đọc được ${found.length} nhân vật`}
      onClose={onClose}
      footer={<><Btn onClick={onClose}>Thôi</Btn><Btn tone="primary" icon="check" busy={busy} disabled={!picked.size} onClick={save}>Lưu {picked.size} nhân vật</Btn></>}
    >
      <div className="flex flex-col gap-3">
        {found.map((c) => {
          const on = picked.has(c.name);
          const tags = [roleName(c.role), c.gender && (c.gender === "male" ? "Nam" : "Nữ"), c.size && (c.size === "child" ? "Trẻ em" : "Người lớn"), c.weapon && (WEAPONS[c.weapon] ?? c.weapon)].filter(Boolean);
          return (
            <label key={c.name} className={cn("flex gap-3 rounded-xl border p-4 cursor-pointer", on ? "border-primary/60 bg-primary/10" : "border-white/10 bg-white/5")}>
              <input
                type="checkbox"
                checked={on}
                className="size-4 mt-1 shrink-0 accent-primary"
                onChange={() => setPicked((s) => { const n = new Set(s); if (!n.delete(c.name)) n.add(c.name); return n; })}
              />
              <span className="flex flex-col gap-1 min-w-0 text-xs text-on-surface-variant leading-relaxed">
                <span className="text-sm font-semibold text-on-surface">
                  {c.name} <span className="text-xs font-normal text-primary">{exists(c.name) ? "điền vào nhân vật đã có" : "thêm mới"}</span>
                </span>
                {!!tags.length && <span>{tags.join(" · ")}</span>}
                {c.personality && <span><b>Tính cách:</b> {c.personality}</span>}
                {c.appearance && <span><b>Ngoại hình:</b> {c.appearance}</span>}
                {c.address && <span><b>Xưng hô:</b> {c.address}</span>}
                {c.status && <span><b>Tình trạng:</b> {c.status}</span>}
                {!!c.forms.length && <span><b>Kỹ năng:</b> {c.forms.map((f) => `${formName(f)} (${MOVES[moveOf(f)].split(" (")[0].toLowerCase()})`).join(", ")}</span>}
              </span>
            </label>
          );
        })}
        <p className="flex gap-2 text-xs text-on-surface-variant leading-relaxed">
          <Icon name="info" className="text-base" />
          Nhân vật đã có chỉ được điền những mục đọc được, hình và giọng giữ nguyên.
        </p>
      </div>
    </Modal>
  );
}
