import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { filmApi } from "../api";
import type { FoundEpisode, FoundFilm } from "../types";
import { FolderField } from "./FolderField";
import { Btn, Icon, Modal } from "./ui";

function describe(e: FoundEpisode): string {
  if (!e.scenes) return e.has_source ? "có kịch bản gốc, chưa chia cảnh" : "chưa có kịch bản";
  if (e.finished) return `${e.scenes} cảnh, đã ghép xong`;
  return `${e.scenes} cảnh, đã duyệt ${e.approved}, đã dựng ${e.rendered}`;
}

/** Mở phim có sẵn: chọn thư mục, xem phim làm tới tập nào rồi thêm vào danh sách. */
export function OpenFilm({ onClose }: { onClose: () => void }) {
  const navigate = useNavigate();
  const [folder, setFolder] = useState("");
  const [films, setFilms] = useState<FoundFilm[] | null>(null);
  const [busy, setBusy] = useState("");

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
  const inspect = (path: string) => work("inspect", async () => {
    setFilms(null);
    setFilms((await filmApi.inspectFolder(path)).films);
  });

  return (
    <Modal title="Mở phim từ thư mục" onClose={onClose}>
      <div className="flex flex-col gap-4">
        <FolderField
          label="Thư mục của phim"
          value={folder}
          onChange={(f) => { setFolder(f); setFilms(null); }}
          placeholder="D:\Phim\Dấu Ấn Thần Tôn"
          hint="Chọn đúng thư mục của phim, hoặc thư mục lớn đang chứa nhiều phim."
        />
        <Btn tone="primary" icon="search" className="self-start" busy={busy === "inspect"} disabled={!folder.trim()} onClick={() => void inspect(folder)}>Xem trong thư mục</Btn>

        {films?.length === 0 && <p className="text-sm text-on-surface-variant">Không thấy phim nào của app trong thư mục này.</p>}
        {films?.map((f) => (
          <article key={f.folder} className="rounded-xl border border-white/10 bg-white/5 p-4 flex flex-col gap-3">
            <div className="flex flex-col gap-1 min-w-0">
              <h3 className="font-semibold text-on-surface">{f.name}</h3>
              <p className="text-sm text-primary">{f.progress}</p>
              <p className="text-xs text-on-surface-variant [overflow-wrap:anywhere]">{f.folder}</p>
            </div>
            {!!f.list.length && (
              <ol className="flex flex-col gap-1 max-h-48 overflow-y-auto text-xs text-on-surface-variant">
                {f.list.map((e, i) => (
                  <li key={i} className="flex gap-2">
                    <Icon name={e.finished ? "check_circle" : "radio_button_unchecked"} className={e.finished ? "text-base text-emerald-300" : "text-base"} />
                    <span><span className="text-on-surface">Tập {i + 1}{e.title && `: ${e.title}`}</span>: {describe(e)}</span>
                  </li>
                ))}
              </ol>
            )}
            {f.state === "copy" && (
              <p className="text-xs text-amber-300 leading-relaxed">App đang có một bản khác của phim này. Mở thêm thì thành hai phim riêng, sửa phim này không ảnh hưởng phim kia.</p>
            )}
            <Btn
              icon="arrow_forward" className="self-start" busy={busy === f.folder}
              onClick={() => work(f.folder, async () => navigate(`/film/${(await filmApi.openFolder(f.folder)).id}`))}
            >
              {f.state === "known" ? "Phim này đã có, vào xem" : "Mở phim này"}
            </Btn>
          </article>
        ))}
      </div>
    </Modal>
  );
}
