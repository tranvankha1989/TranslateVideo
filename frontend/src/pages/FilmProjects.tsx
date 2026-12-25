import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { filmApi } from "@/features/film/api";
import { AspectPicker, GenrePicker } from "@/features/film/components/FilmFrame";
import { FolderField } from "@/features/film/components/FolderField";
import { OpenFilm } from "@/features/film/components/OpenFilm";
import { Btn, Confirm, Field, Icon, inputClass, Modal } from "@/features/film/components/ui";
import { VoiceModePicker } from "@/features/film/components/VoiceMode";
import { VoicePicker } from "@/features/film/components/VoicePicker";
import type { Aspect, FilmCard, FilmVoice, Genre, VoiceMode } from "@/features/film/types";

export default function FilmProjects() {
  const navigate = useNavigate();
  const [films, setFilms] = useState<FilmCard[] | null>(null);
  const [creating, setCreating] = useState(false);
  const [removing, setRemoving] = useState<FilmCard | null>(null);
  const [name, setName] = useState("");
  const [story, setStory] = useState("");
  const [aspect, setAspect] = useState<Aspect>("landscape");
  const [genre, setGenre] = useState<Genre>("wuxia");
  const [mode, setMode] = useState<VoiceMode>("dub");
  const [narrator, setNarrator] = useState<FilmVoice>({ voice_id: "", pitch: 0, speed: 1 });
  const [folder, setFolder] = useState("");
  const [opening, setOpening] = useState(false);
  const [busy, setBusy] = useState("");

  useEffect(() => {
    filmApi.list().then(setFilms).catch((e: Error) => {
      setFilms([]);
      toast.error(e.message);
    });
  }, []);

  const create = async (sample: boolean) => {
    if (!sample && !name.trim()) {
      toast.error("Hãy đặt tên cho phim.");
      return;
    }
    setBusy(sample ? "sample" : "new");
    try {
      const film = await filmApi.create(sample ? { sample } : { name, story, aspect, genre, voice_mode: mode, narrator, folder });
      navigate(`/film/${film.id}`);
    } catch (e) {
      toast.error((e as Error).message);
      setBusy("");
    }
  };

  const remove = async (film: FilmCard, keep = false) => {
    try {
      await filmApi.remove(film.id, keep);
      setFilms((list) => list?.filter((f) => f.id !== film.id) ?? null);
      toast.success(keep ? `Đã bỏ "${film.name}" khỏi danh sách. File vẫn còn ở ${film.folder}` : `Đã xoá phim "${film.name}".`);
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  return (
    <div className="w-full max-w-[1600px] 2k:max-w-[2000px] mx-auto flex flex-col gap-6 pt-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-on-surface">Làm phim</h1>
          <p className="text-sm text-on-surface-variant mt-1">Phim người que nhiều tập: duyệt kịch bản, xem truyện tranh, rồi mới dựng video.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Btn icon="folder_open" onClick={() => setOpening(true)}>Mở phim từ thư mục</Btn>
          <Btn tone="primary" icon="add" onClick={() => setCreating(true)}>Phim mới</Btn>
        </div>
      </header>

      {films === null && <p className="text-sm text-on-surface-variant">Đang tải…</p>}
      {films?.length === 0 && (
        <section className="glass-card rounded-2xl border border-white/5 p-8 flex flex-col items-start gap-4">
          <h2 className="text-lg font-semibold text-on-surface">Chưa có phim nào</h2>
          <p className="text-sm text-on-surface-variant max-w-prose leading-relaxed">
            Mở phim mẫu "Chiếc nón của sư phụ" để xem một tập hoàn chỉnh có sẵn nhân vật và kịch bản, rồi viết tiếp Tập 2.
          </p>
          <div className="flex flex-wrap gap-2">
            <Btn tone="primary" icon="movie" busy={busy === "sample"} onClick={() => create(true)}>Mở phim mẫu</Btn>
            <Btn icon="add" onClick={() => setCreating(true)}>Làm phim của bạn</Btn>
          </div>
        </section>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 2k:grid-cols-4 gap-6">
        {films?.map((f) => (
          <article key={f.id} className="glass-card rounded-2xl border border-white/5 overflow-hidden relative group hover:border-primary/40 transition-colors">
            <Link to={`/film/${f.id}`} className="block focus-visible:outline-2 focus-visible:outline-primary">
              <div className="aspect-video bg-surface-dim flex items-center justify-center overflow-hidden">
                {f.cover_url ? <img src={f.cover_url} alt="" className="size-full object-cover" /> : <Icon name="movie" className="text-5xl text-white/20" />}
              </div>
              <div className="p-4 pr-14 flex flex-col gap-1">
                <h2 className="font-semibold text-on-surface truncate" title={f.name}>{f.name}</h2>
                <p className={cn("text-sm", f.missing ? "text-amber-300" : "text-on-surface")}>{f.progress}</p>
                {!f.missing && (
                  <p className="text-xs text-on-surface-variant">
                    {f.episodes} tập, {f.finished} tập đã xong · {f.characters} nhân vật
                  </p>
                )}
                {f.own_folder && <p className="text-xs text-on-surface-variant truncate" title={f.folder}>{f.folder}</p>}
              </div>
            </Link>
            <Btn tone="danger" icon="delete" aria-label={`Xoá phim ${f.name}`} className="absolute right-2 bottom-3" onClick={() => setRemoving(f)} />
          </article>
        ))}
      </div>
      {!!films?.length && (
        <Btn tone="ghost" icon="movie" className="self-start" busy={busy === "sample"} onClick={() => create(true)}>Mở thêm phim mẫu</Btn>
      )}

      {creating && (
        <Modal
          title="Phim mới"
          onClose={() => setCreating(false)}
          footer={<Btn tone="primary" icon="arrow_forward" busy={busy === "new"} onClick={() => create(false)}>Tạo phim</Btn>}
        >
          <div className="flex flex-col gap-4">
            <Field label="Tên phim">
              <input autoFocus className={inputClass} value={name} maxLength={120} onChange={(e) => setName(e.target.value)} onKeyDown={(e) => e.key === "Enter" && create(false)} />
            </Field>
            <div className="flex flex-col gap-1">
              <span className="text-xs font-medium text-on-surface-variant">Khổ phim</span>
              <AspectPicker value={aspect} onChange={setAspect} />
            </div>
            <GenrePicker value={genre} onChange={setGenre} />
            <div className="flex flex-col gap-1">
              <span className="text-xs font-medium text-on-surface-variant">Cách đọc thoại</span>
              <VoiceModePicker value={mode} onChange={setMode} />
            </div>
            {mode === "narration" && <VoicePicker value={narrator} onChange={setNarrator} />}
            <FolderField
              label="Nơi lưu phim (có thể bỏ trống)" value={folder} onChange={setFolder} placeholder="Chỗ mặc định của app"
              hint={folder.trim() ? "App tạo trong đó một thư mục con mang tên phim." : "Bỏ trống thì phim lưu trong thư mục của app."}
            />
            <Field label="Cốt truyện chung (có thể để sau)" hint="Vài câu là đủ. Biên kịch AI đọc phần này trước khi viết mỗi tập.">
              <textarea className={inputClass} rows={4} value={story} maxLength={3000} onChange={(e) => setStory(e.target.value)} />
            </Field>
          </div>
        </Modal>
      )}
      {opening && <OpenFilm onClose={() => setOpening(false)} />}
      {removing && !removing.own_folder && (
        <Confirm
          title="Xoá phim này?"
          text={`Phim "${removing.name}" cùng toàn bộ nhân vật, kịch bản và video của ${removing.episodes} tập trong app sẽ bị xoá, không lấy lại được.`}
          action="Xoá phim"
          onYes={() => remove(removing)}
          onClose={() => setRemoving(null)}
        />
      )}
      {removing?.own_folder && (
        <Modal
          title={`Bỏ phim "${removing.name}"?`}
          onClose={() => setRemoving(null)}
          footer={
            <>
              {!removing.missing && <Btn tone="danger" icon="delete" onClick={() => { setRemoving(null); void remove(removing); }}>Xoá luôn file</Btn>}
              <Btn tone="primary" onClick={() => { setRemoving(null); void remove(removing, true); }}>Chỉ bỏ khỏi danh sách</Btn>
            </>
          }
        >
          <div className="flex flex-col gap-3 text-sm text-on-surface-variant leading-relaxed">
            <p className="[overflow-wrap:anywhere]">Phim lưu ở {removing.folder}</p>
            <p>Chỉ bỏ khỏi danh sách thì file vẫn còn, sau này bấm Mở phim từ thư mục để mở lại.</p>
            {!removing.missing && <p>Xoá luôn file thì mất toàn bộ nhân vật, kịch bản và video, không lấy lại được. File khác của bạn trong thư mục đó app không đụng tới.</p>}
          </div>
        </Modal>
      )}
    </div>
  );
}
