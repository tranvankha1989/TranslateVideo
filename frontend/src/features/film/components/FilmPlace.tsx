import { useState } from "react";
import { toast } from "sonner";
import { filmApi } from "../api";
import type { FilmOverview } from "../types";
import { FolderField } from "./FolderField";
import { Btn, Icon, Modal } from "./ui";

/** Dòng cho biết phim đang lưu ở đâu, mở thư mục đó hoặc chuyển đi chỗ khác. */
export function FilmPlace({ film, onDone }: { film: FilmOverview; onDone: (p: FilmOverview) => void }) {
  const [open, setOpen] = useState(false);
  const [folder, setFolder] = useState("");
  const [busy, setBusy] = useState("");

  const move = async (to: string) => {
    setBusy(to ? "move" : "home");
    try {
      const moved = await filmApi.move(film.id, to);
      onDone(moved);
      setOpen(false);
      setFolder("");
      toast.success(`Phim giờ lưu ở ${moved.folder}`);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy("");
    }
  };

  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
      <p className="text-sm text-on-surface">{film.progress}</p>
      <p className="inline-flex items-center gap-1 text-xs text-on-surface-variant min-w-0">
        <Icon name="folder" className="text-base" />
        <span className="[overflow-wrap:anywhere]">{film.own_folder ? film.folder : "Chỗ lưu mặc định của app"}</span>
      </p>
      <div className="flex gap-1">
        <Btn tone="ghost" icon="folder_open" onClick={() => filmApi.show(film.id).catch((e: Error) => toast.error(e.message))}>Mở thư mục</Btn>
        <Btn tone="ghost" icon="drive_file_move" onClick={() => setOpen(true)}>Đổi chỗ lưu</Btn>
      </div>
      {open && (
        <Modal
          title="Đổi chỗ lưu phim"
          onClose={() => !busy && setOpen(false)}
          footer={
            <>
              {film.own_folder && <Btn busy={busy === "home"} disabled={!!busy} onClick={() => void move("")}>Về chỗ mặc định</Btn>}
              <Btn tone="primary" icon="drive_file_move" busy={busy === "move"} disabled={!!busy || !folder.trim()} onClick={() => void move(folder)}>Chuyển phim</Btn>
            </>
          }
        >
          <div className="flex flex-col gap-4">
            <p className="text-xs text-on-surface-variant [overflow-wrap:anywhere]">Đang lưu ở: {film.folder}</p>
            <FolderField label="Thư mục mới" value={folder} onChange={setFolder} placeholder="D:\Phim" hint={`App tạo thư mục con "${film.name}" trong đó.`} />
            <p className="text-xs text-on-surface-variant leading-relaxed">
              App chép cả nhân vật, kịch bản, giọng đọc và video sang chỗ mới, kiểm tra đủ file rồi mới bỏ chỗ cũ. Phim nặng có thể mất vài phút, đừng tắt app trong lúc chuyển.
            </p>
          </div>
        </Modal>
      )}
    </div>
  );
}
