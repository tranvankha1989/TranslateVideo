import { useRef, useState } from "react";
import { toast } from "sonner";
import { filmApi } from "../api";
import { clipboardImage } from "../clipboard";
import { gearName } from "../gear";
import { ANGLE_ORDER, anglePrompt, ANGLES } from "../options";
import type { Angle, FilmCharacter, FilmLook } from "../types";
import { Btn, Icon, Select } from "./ui";

interface AngleSheetProps {
  projectId: string;
  character: FilmCharacter;
  onApply: (patch: Partial<FilmLook>) => void;
}

const CHOICES = ANGLE_ORDER.map((value) => ({ value, label: ANGLES[value].label }));

/** Bốn góc quay của nhân vật: chép câu lệnh → AI vẽ một tấm → dán vào, app cắt ra và tự chọn lúc dùng. */
export function AngleSheet({ projectId, character, onApply }: AngleSheetProps) {
  const [busy, setBusy] = useState(false);
  const picker = useRef<HTMLInputElement>(null);
  const { look } = character;
  const have = ANGLE_ORDER.filter((k) => look.angles[k]);
  const stale = have.length > 0 && look.angles_of !== look.body_image;

  const cut = async (file: File | undefined) => {
    if (!file || busy) return;
    setBusy(true);
    try {
      const { files } = await filmApi.cutAngles(projectId, file);
      onApply({ angles: Object.fromEntries(ANGLE_ORDER.map((k, i) => [k, files[i]])), angles_of: look.body_image });
      toast.success("Đã cắt bốn góc quay. Xem lại tên từng hình rồi bấm Lưu.");
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(anglePrompt(character, look.gear.map((g) => gearName(g.kind))));
      toast.success("Đã chép câu lệnh góc quay. Dán vào Gemini hoặc ChatGPT cùng với hình nhân vật.");
    } catch {
      toast.error("Không chép được. Hãy thử lại.");
    }
  };

  const download = async () => {
    try {
      const res = await fetch(filmApi.fileUrl(projectId, look.body_image!));
      if (!res.ok) throw new Error();
      const link = document.createElement("a");
      link.href = URL.createObjectURL(await res.blob());
      link.download = `${character.name.trim() || "nhan-vat"}.png`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 10_000);
    } catch {
      toast.error("Không tải được hình nhân vật.");
    }
  };

  const swap = (from: Angle, to: Angle) => onApply({ angles: { ...look.angles, [from]: look.angles[to], [to]: look.angles[from] } });

  return (
    <div
      tabIndex={-1}
      className="flex flex-col gap-4 rounded-xl border border-white/10 bg-white/5 p-4 outline-none focus:border-primary/40"
      onPaste={(e) => {
        const file = [...e.clipboardData.files].find((f) => f.type.startsWith("image/"));
        if (!file) return;
        e.preventDefault();
        e.nativeEvent.stopPropagation(); // không để khung hình chính nhận nhầm tấm này
        void cut(file);
      }}
      onDragOver={(e) => e.preventDefault()}
      onDrop={(e) => { e.preventDefault(); e.stopPropagation(); void cut(e.dataTransfer.files[0]); }}
    >
      <div className="flex flex-col gap-1">
        <p className="text-sm font-medium text-on-surface">Các góc quay (nên có cho nhân vật chính)</p>
        <p className="text-xs text-on-surface-variant leading-relaxed">
          Thêm một tấm hình nữa để phim có lúc quay chính diện, sau lưng, từ dưới lên, từ trên xuống. Không có thì phim vẫn quay bình thường.
        </p>
      </div>
      <div className="flex flex-col items-start gap-2">
        <p className="text-sm text-on-surface">
          <b>1.</b> Chép câu lệnh. Vừa vẽ xong hình chính thì dán tiếp vào đúng cuộc trò chuyện đó. Nhân vật cũ thì gửi kèm hình toàn thân của nhân vật.
        </p>
        <div className="flex flex-wrap gap-2">
          <Btn icon="content_copy" onClick={() => void copy()}>Chép câu lệnh góc quay</Btn>
          {look.body_image && (
            <Btn tone="ghost" icon="download" onClick={() => void download()}>Tải hình toàn thân</Btn>
          )}
        </div>
      </div>
      <div className="flex flex-col items-start gap-2">
        <p className="text-sm text-on-surface"><b>2.</b> Dán hoặc thả tấm hình AI vẽ vào đây.</p>
        <div className="flex flex-wrap gap-2">
          <Btn tone="primary" icon="content_paste" busy={busy} onClick={() => void clipboardImage().then(cut)}>{busy ? "Đang cắt hình" : "Dán hình góc quay"}</Btn>
          <input ref={picker} type="file" accept="image/png,image/jpeg,image/webp" className="hidden" onChange={(e) => { void cut(e.target.files?.[0]); e.target.value = ""; }} />
          <Btn icon="image" disabled={busy} onClick={() => picker.current?.click()}>Hoặc chọn file hình</Btn>
        </div>
      </div>

      {stale && (
        <p className="flex gap-2 rounded-lg bg-amber-500/10 p-3 text-xs text-amber-200 leading-relaxed">
          <Icon name="warning" className="text-base" />
          Hình chính đã đổi nên phim tạm không dùng bốn góc quay cũ. Hãy chép câu lệnh và vẽ lại tấm góc quay.
        </p>
      )}
      {have.length > 0 && (
        <div className="flex flex-col items-start gap-2">
          <div className="grid w-full grid-cols-2 sm:grid-cols-4 gap-2">
            {have.map((k) => (
              <div key={k} className="flex flex-col gap-2 rounded-lg border border-white/10 bg-white/5 p-2">
                <img src={filmApi.fileUrl(projectId, look.angles[k]!)} alt={ANGLES[k].label} className="h-40 w-full rounded object-contain bg-white/80" />
                <Select label={`Góc quay của hình ${ANGLES[k].label}`} value={k} options={CHOICES} onChange={(to) => swap(k, to as Angle)} />
                <span className="text-xs text-on-surface-variant leading-relaxed">Dùng khi: {ANGLES[k].use}.</span>
              </div>
            ))}
          </div>
          <Btn icon="close" onClick={() => onApply({ angles: {}, angles_of: null })}>Bỏ các góc quay</Btn>
        </div>
      )}
    </div>
  );
}
