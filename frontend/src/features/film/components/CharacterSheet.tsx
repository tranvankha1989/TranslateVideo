import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { filmApi } from "../api";
import { drawingPrompt, FACE_ORDER, FACES, formName, MAX_EMBLEMS } from "../options";
import type { Face, FilmCharacter, FilmLook } from "../types";
import { Btn, Icon, Select } from "./ui";

const BODY = "body";
const SKIP = "skip";
const ICON = "icon:";
const FACE_LABELS = FACE_ORDER.map((value) => ({ value: value as string, label: FACES[value].label }));

interface CharacterSheetProps {
  projectId: string;
  character: FilmCharacter;
  onApply: (patch: Partial<FilmLook>) => void;
}

/** Chép câu lệnh vẽ → AI vẽ một tấm hình → dán vào: app cắt ra dáng đứng, các khuôn mặt và biểu tượng kỹ năng rồi dùng ngay. */
export function CharacterSheet({ projectId, character, onApply }: CharacterSheetProps) {
  const [pieces, setPieces] = useState<{ file: string; use: string }[]>([]);
  const [joints, setJoints] = useState<FilmLook["joints"]>({});
  const [icons, setIcons] = useState<Record<string, string | null>>({}); // biểu tượng trước khi dán, để trả lại khi đổi ý
  const [busy, setBusy] = useState(false);
  const picker = useRef<HTMLInputElement>(null);
  const { look } = character;
  const faces = FACE_ORDER.filter((k) => look.faces[k]);

  const apply = (list: typeof pieces, bones: typeof joints, before: typeof icons) => {
    const pick = (use: string) => list.find((p) => p.use === use)?.file;
    onApply({
      mode: "body",
      body_image: pick(BODY) ?? null,
      joints: bones,
      awake_image: null,
      faces: Object.fromEntries(FACE_ORDER.flatMap((k) => (pick(k) ? [[k, pick(k)]] : []))) as Partial<Record<Face, string>>,
      forms: look.forms.map((f) => ({ ...f, image: null, icon: pick(ICON + f.id) ?? before[f.id] ?? null })),
    });
  };

  const cut = async (file: File | undefined) => {
    if (!file || busy) return;
    setBusy(true);
    try {
      const { files, joints: bones } = await filmApi.cutSheet(projectId, file);
      const uses = [BODY, ...FACE_ORDER, ...look.forms.slice(0, MAX_EMBLEMS).map((f) => ICON + f.id)];
      const list = files.map((name, i) => ({ file: name, use: uses[i] ?? SKIP }));
      const before = Object.fromEntries(look.forms.map((f) => [f.id, f.icon]));
      setPieces(list);
      setJoints(bones);
      setIcons(before);
      apply(list, bones, before);
      if (files.length === uses.length) toast.success("Đã cắt hình và gắn vào nhân vật. Xem thử bên cạnh rồi bấm Lưu.");
      else toast.warning(`Cắt được ${files.length} mảnh, câu lệnh cần ${uses.length}. Hãy xem lại tên từng mảnh bên dưới.`);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  // Ctrl+V ở bất cứ đâu trong lúc mở bảng nhân vật; chỉ nhận khi trong bộ nhớ tạm là hình
  const latest = useRef(cut);
  useEffect(() => {
    latest.current = cut;
  });
  useEffect(() => {
    const paste = (e: ClipboardEvent) => {
      const file = [...(e.clipboardData?.files ?? [])].find((f) => f.type.startsWith("image/"));
      if (!file || e.clipboardData?.getData("text/plain")) return;
      e.preventDefault();
      void latest.current(file);
    };
    window.addEventListener("paste", paste);
    return () => window.removeEventListener("paste", paste);
  }, []);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(drawingPrompt(character));
      toast.success("Đã chép câu lệnh vẽ. Dán vào ChatGPT hoặc Gemini để tạo hình.");
    } catch {
      toast.error("Không chép được. Hãy thử lại.");
    }
  };

  const pasteNow = async () => {
    try {
      for (const item of await navigator.clipboard.read()) {
        const type = item.types.find((t) => t.startsWith("image/"));
        if (type) return void cut(new File([await item.getType(type)], "hinh", { type }));
      }
      toast.error("Chưa có hình trong bộ nhớ tạm. Hãy bấm chuột phải vào hình AI vẽ, chọn Sao chép hình ảnh.");
    } catch {
      toast.error("Trình duyệt không cho đọc hình. Hãy bấm Ctrl+V hoặc chọn file hình.");
    }
  };

  const rename = (index: number, use: string) => {
    // mỗi vai chỉ một mảnh: mảnh đang giữ vai đó đổi chỗ cho mảnh này
    const old = pieces[index].use;
    const list = pieces.map((p, i) => (i === index ? { ...p, use } : p.use === use && use !== SKIP ? { ...p, use: old } : p));
    setPieces(list);
    apply(list, joints, icons);
  };

  const uses = [
    { value: BODY, label: "Toàn thân" },
    ...FACE_LABELS,
    ...look.forms.map((f) => ({ value: ICON + f.id, label: `Biểu tượng ${formName(f)}` })),
    { value: SKIP, label: "Bỏ qua" },
  ];

  return (
    <div
      className="flex flex-col gap-4 rounded-xl border border-primary/40 bg-primary/5 p-4"
      onDragOver={(e) => e.preventDefault()}
      onDrop={(e) => { e.preventDefault(); void cut(e.dataTransfer.files[0]); }}
    >
      <p className="text-sm font-medium text-on-surface">Nhờ AI vẽ trọn bộ trong một tấm hình</p>
      <div className="flex flex-col items-start gap-2">
        <p className="text-sm text-on-surface"><b>1.</b> Điền vai trò, tính cách, ngoại hình, kỹ năng, rồi chép câu lệnh và dán vào ChatGPT hoặc Gemini.</p>
        <Btn icon="content_copy" onClick={() => void copy()}>Chép câu lệnh vẽ</Btn>
      </div>
      <div className="flex flex-col items-start gap-2">
        <p className="text-sm text-on-surface"><b>2.</b> Sao chép tấm hình AI vẽ, quay lại đây bấm <b>Ctrl+V</b>.</p>
        <div className="flex flex-wrap gap-2">
          <Btn tone="primary" icon="content_paste" busy={busy} onClick={() => void pasteNow()}>{busy ? "Đang cắt hình" : "Dán hình"}</Btn>
          <input ref={picker} type="file" accept="image/png,image/jpeg,image/webp" className="hidden" onChange={(e) => { void cut(e.target.files?.[0]); e.target.value = ""; }} />
          <Btn icon="image" disabled={busy} onClick={() => picker.current?.click()}>Hoặc chọn file hình</Btn>
        </div>
      </div>

      {pieces.length > 0 ? (
        <div className="flex flex-col gap-2">
          <p className="text-xs text-on-surface-variant">Mảnh nào sai tên thì chọn lại, hình xem thử đổi theo.</p>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
            {pieces.map((p, i) => (
              <div key={p.file} className="flex flex-col gap-2 rounded-lg border border-white/10 bg-white/5 p-2">
                <img src={filmApi.fileUrl(projectId, p.file)} alt="" className="h-24 w-full rounded object-contain bg-white/80" />
                <Select label={`Mảnh ${i + 1} là`} value={p.use} options={uses} onChange={(use) => rename(i, use)} />
              </div>
            ))}
          </div>
        </div>
      ) : look.mode === "body" && faces.length > 0 && (
        <div className="flex flex-col items-start gap-2">
          <p className="text-xs text-on-surface-variant">Nhân vật đang có {faces.length} khuôn mặt, tự đổi theo cảm xúc và lời nói.</p>
          <div className="flex flex-wrap gap-2">
            {faces.map((k) => (
              <img key={k} src={filmApi.fileUrl(projectId, look.faces[k]!)} alt={FACES[k].label} title={FACES[k].label} className="size-12 rounded object-contain bg-white/80" />
            ))}
          </div>
          <Btn icon="close" onClick={() => onApply({ faces: {} })}>Bỏ các khuôn mặt</Btn>
        </div>
      )}
      <p className="flex gap-2 text-xs text-on-surface-variant leading-relaxed">
        <Icon name="info" className="text-base" />
        AI chỉ cần vẽ một dáng đứng. App tự cho hình đi, chạy, đánh, ngã, nên các cảnh luôn cùng một người.
      </p>
    </div>
  );
}
