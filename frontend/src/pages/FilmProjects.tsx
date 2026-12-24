import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { filmApi } from "@/features/film/api";
import { AspectPicker, GenrePicker } from "@/features/film/components/FilmFrame";
import { Btn, Confirm, Field, Icon, inputClass, Modal } from "@/features/film/components/ui";
import type { Aspect, FilmCard, Genre } from "@/features/film/types";

export default function FilmProjects() {
  const navigate = useNavigate();
  const [films, setFilms] = useState<FilmCard[] | null>(null);
  const [creating, setCreating] = useState(false);
  const [removing, setRemoving] = useState<FilmCard | null>(null);
  const [name, setName] = useState("");
  const [story, setStory] = useState("");
  const [aspect, setAspect] = useState<Aspect>("landscape");
  const [genre, setGenre] = useState<Genre>("wuxia");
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
      const film = await filmApi.create(sample ? { sample } : { name, story, aspect, genre });
      navigate(`/film/${film.id}`);
    } catch (e) {
      toast.error((e as Error).message);
      setBusy("");
    }
  };

  const remove = async (film: FilmCard) => {
    try {
      await filmApi.remove(film.id);
      setFilms((list) => list?.filter((f) => f.id !== film.id) ?? null);
      toast.success(`Đã xoá phim "${film.name}".`);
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
        <Btn tone="primary" icon="add" onClick={() => setCreating(true)}>Phim mới</Btn>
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
                <p className="text-xs text-on-surface-variant">
                  {f.episodes} tập, {f.finished} tập đã xong · {f.characters} nhân vật
                </p>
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
            <Field label="Cốt truyện chung (có thể để sau)" hint="Vài câu là đủ. Biên kịch AI đọc phần này trước khi viết mỗi tập.">
              <textarea className={inputClass} rows={4} value={story} maxLength={3000} onChange={(e) => setStory(e.target.value)} />
            </Field>
          </div>
        </Modal>
      )}
      {removing && (
        <Confirm
          title="Xoá phim này?"
          text={`Phim "${removing.name}" cùng toàn bộ nhân vật, kịch bản và video của ${removing.episodes} tập trong app sẽ bị xoá, không lấy lại được.`}
          action="Xoá phim"
          onYes={() => remove(removing)}
          onClose={() => setRemoving(null)}
        />
      )}
    </div>
  );
}
