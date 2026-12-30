import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { ToTop } from "@/components/ToTop";
import { filmApi } from "@/features/film/api";
import { AutoVoices } from "@/features/film/components/AutoVoices";
import { CharacterEditor } from "@/features/film/components/CharacterEditor";
import { ConditionBadges } from "@/features/film/components/ConditionBadge";
import { DrawMachines } from "@/features/film/components/DrawMachines";
import { FilmFrame } from "@/features/film/components/FilmFrame";
import { FilmPlace } from "@/features/film/components/FilmPlace";
import { FilmScenery } from "@/features/film/components/FilmScenery";
import { NoPicture } from "@/features/film/components/NoPicture";
import { ImportCharacters } from "@/features/film/components/ImportCharacters";
import { ImportScript } from "@/features/film/components/ImportScript";
import { ChooseWeapons } from "@/features/film/components/ChooseWeapons";
import { Btn, Confirm, Field, Icon, inputClass } from "@/features/film/components/ui";
import { FilmVoices } from "@/features/film/components/VoiceMode";
import { conditionOf, CONDITIONS, newCharacter, pictureOf, roleName, WEAPONS } from "@/features/film/options";
import { cn } from "@/lib/utils";
import type { EpisodeCard, FilmBase, FilmCharacter, FilmOverview, Known } from "@/features/film/types";

export default function FilmProject() {
  const { projectId = "" } = useParams();
  const navigate = useNavigate();
  const [film, setFilm] = useState<FilmOverview | null>(null);
  const [error, setError] = useState("");
  const [faces, setFaces] = useState<Record<string, string>>({});
  const [editing, setEditing] = useState<{ character: FilmCharacter; isNew: boolean } | null>(null);
  const [removing, setRemoving] = useState<{ character?: FilmCharacter; episode?: EpisodeCard } | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    filmApi.get(projectId).then(setFilm).catch((e: Error) => setError(e.message));
  }, [projectId]);

  // Hình xem thử của từng nhân vật: vẽ lần lượt để không chiếm máy
  const characters = film?.characters;
  useEffect(() => {
    let stopped = false;
    (async () => {
      for (const c of characters ?? []) {
        if (stopped) return;
        const { url } = await filmApi.previewCharacter(projectId, c, "").catch(() => ({ url: "" }));
        if (!stopped) setFaces((f) => ({ ...f, [c.id]: url }));
      }
    })();
    return () => {
      stopped = true;
    };
  }, [characters, projectId]);

  const save = useCallback(
    async (patch: Partial<Pick<FilmBase, "name" | "story" | "threads" | "narrator" | "voice_mode" | "aspect" | "genre" | "logo">>) => {
      try {
        setFilm(await filmApi.update(projectId, patch));
      } catch (e) {
        toast.error((e as Error).message);
      }
    },
    [projectId],
  );

  const run = async (work: () => Promise<FilmOverview>, done: string) => {
    try {
      setFilm(await work());
      toast.success(done);
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  const addEpisode = async () => {
    setBusy(true);
    try {
      const v = await filmApi.createEpisode(projectId, "", "");
      navigate(`/film/${projectId}/${v.episode.id}`);
    } catch (e) {
      toast.error((e as Error).message);
      setBusy(false);
    }
  };

  if (!film) {
    return (
      <div className="flex flex-col items-start gap-4">
        <p className="text-sm text-on-surface-variant">{error || "Đang tải…"}</p>
        {error && <Link to="/film" className="text-sm text-primary hover:underline">Về danh sách phim</Link>}
      </div>
    );
  }

  return (
    <div className="w-full max-w-[1600px] 2k:max-w-[2000px] mx-auto flex flex-col gap-8 pt-6">
      <header className="flex flex-col gap-2">
        <Link to="/film" className="inline-flex items-center gap-1 text-sm text-on-surface-variant hover:text-on-surface self-start">
          <Icon name="arrow_back" className="text-base" /> Tất cả phim
        </Link>
        <input
          key={film.name}
          defaultValue={film.name}
          maxLength={120}
          aria-label="Tên phim"
          onBlur={(e) => { const v = e.target.value.trim(); if (v && v !== film.name) void save({ name: v }); else e.target.value = film.name; }}
          onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
          className="w-full bg-transparent text-2xl font-bold text-on-surface rounded-lg border border-transparent hover:border-white/10 focus:border-primary focus:outline-none px-2 -mx-2 py-1"
        />
        <FilmPlace film={film} onDone={setFilm} />
      </header>

      <section className="flex flex-col gap-4">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="text-lg font-semibold text-on-surface mr-auto">Các tập</h2>
          <ImportScript film={film} onDone={setFilm} />
          <Btn tone="primary" icon="add" busy={busy} onClick={addEpisode}>Tập {film.episodes.length + 1}</Btn>
        </div>
        {!film.episodes.length && (
          <p className="text-sm text-on-surface-variant">Chưa có tập nào. {film.characters.length ? "Bấm nút Tập 1 để bắt đầu viết." : "Hãy thêm nhân vật trước, rồi viết tập đầu. Có sẵn kịch bản dài thì bấm Nhập kịch bản, AI chia tập và tạo nhân vật giúp bạn."}</p>
        )}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {film.episodes.map((e, i) => (
            <article key={e.id} className="glass-card rounded-2xl border border-white/5 p-4 flex gap-4 items-start hover:border-primary/40 transition-colors">
              <Link to={`/film/${projectId}/${e.id}`} className="flex-1 min-w-0 flex flex-col gap-2 focus-visible:outline-2 focus-visible:outline-primary rounded-lg">
                <h3 className="font-semibold text-on-surface">Tập {i + 1}{e.title && `: ${e.title}`}</h3>
                <p className="text-sm text-on-surface-variant line-clamp-3">{e.summary || e.idea || "Chưa có nội dung"}</p>
                <p className="text-xs text-on-surface-variant">
                  {e.scenes ? `${e.scenes} cảnh · đã duyệt ${e.approved} · đã dựng ${e.rendered}` : e.has_source ? "Có kịch bản gốc, chưa viết phân cảnh" : "Chưa có kịch bản"}
                  {e.output_url && <span className="text-emerald-300"> · đã ghép phim</span>}
                </p>
              </Link>
              <Btn tone="danger" icon="delete" aria-label={`Xoá tập ${i + 1}`} onClick={() => setRemoving({ episode: e })} />
            </article>
          ))}
        </div>
      </section>

      {film.episodes.some((e) => e.scenes > 0) && (
        <section className="flex flex-col gap-4">
          <h2 className="text-lg font-semibold text-on-surface">Bối cảnh của phim</h2>
          <FilmScenery projectId={film.id} aspect={film.aspect} stamp={`${film.updated_at}${film.aspect}`} />
        </section>
      )}

      <section className="flex flex-col gap-4">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="text-lg font-semibold text-on-surface mr-auto">Nhân vật</h2>
          <ChooseWeapons film={film} onDone={setFilm} />
          {film.voice_mode === "dub" && <AutoVoices film={film} onDone={setFilm} />}
          <ImportCharacters film={film} onDone={setFilm} />
          <Btn icon="person_add" onClick={() => setEditing({ character: newCharacter(film.characters.length), isNew: true })}>Thêm nhân vật</Btn>
        </div>
        {!!film.characters.length && <p className="text-sm text-on-surface-variant">{tally(film)}</p>}
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
          {film.characters.map((c) => (
            <article key={c.id} className="glass-card rounded-2xl border border-white/5 overflow-hidden flex flex-col">
              <button type="button" onClick={() => setEditing({ character: c, isNew: false })} className="text-left cursor-pointer flex-1 flex flex-col justify-start focus-visible:outline-2 focus-visible:outline-primary">
                <div className="relative w-full aspect-[1280/600] bg-surface-dim">
                  {!pictureOf(c) && <NoPicture />}
                  {pictureOf(c) && faces[c.id] && <img src={faces[c.id]} alt={`Hình ${c.name}`} className={cn("size-full object-cover", conditionOf(c) === "dead" && "grayscale opacity-60")} />}
                  <ConditionBadges character={c} unseen={!film.seen[c.id]?.length} className="absolute left-2 top-2 right-2" />
                </div>
                <div className="p-4 flex flex-col gap-1">
                  <h3 className="font-semibold text-on-surface">{c.name}</h3>
                  <p className="text-xs text-on-surface-variant line-clamp-2">{c.personality || "Chưa ghi tính cách"}</p>
                  <p className="text-xs text-on-surface-variant line-clamp-2">{c.role && `${roleName(c.role)} · `}{WEAPONS[c.weapon] ?? c.weapon}{c.status && ` · ${c.status}`}</p>
                  {!!film.seen[c.id]?.length && <p className="text-xs text-on-surface-variant">Có mặt trong tập {film.seen[c.id].join(", ")}</p>}
                </div>
              </button>
              <div className="flex justify-between px-2 pb-2">
                <Btn tone="ghost" icon="edit" onClick={() => setEditing({ character: c, isNew: false })}>Sửa</Btn>
                <Btn tone="danger" icon="delete" aria-label={`Xoá ${c.name}`} onClick={() => setRemoving({ character: c })} />
              </div>
            </article>
          ))}
        </div>
      </section>

      <section className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="glass-card rounded-2xl border border-white/5 p-6 flex flex-col gap-4">
          <h2 className="text-lg font-semibold text-on-surface">Mạch truyện</h2>
          <Field label="Cốt truyện chung">
            <textarea key={film.story} defaultValue={film.story} rows={4} maxLength={3000} className={inputClass} onBlur={(e) => e.target.value !== film.story && save({ story: e.target.value })} />
          </Field>
          <Field label="Chuyện còn dang dở" hint="Mỗi dòng một chuyện. Biên kịch AI đọc để tập sau không bỏ quên.">
            <textarea
              key={film.threads.join("\n")}
              defaultValue={film.threads.join("\n")}
              rows={4}
              className={inputClass}
              onBlur={(e) => {
                const threads = e.target.value.split("\n").map((t) => t.trim()).filter(Boolean).slice(0, 30);
                if (threads.join("\n") !== film.threads.join("\n")) void save({ threads });
              }}
            />
          </Field>
        </div>
        <FilmVoices film={film} onSave={save} />
      </section>

      <DrawMachines film={film} />

      <FilmFrame film={film} onSave={save} />

      {editing && (
        <CharacterEditor film={film} projectId={projectId} character={editing.character} isNew={editing.isNew} narration={film.voice_mode === "narration"} onClose={() => setEditing(null)} onSaved={setFilm} />
      )}
      {removing?.character && (
        <Confirm
          title={`Xoá ${removing.character.name}?`}
          text="Nhân vật bị xoá khỏi phim này. Nếu đang có mặt trong một tập nào đó thì app sẽ không cho xoá."
          action="Xoá nhân vật"
          onYes={() => run(() => filmApi.removeCharacter(projectId, removing.character!.id), "Đã xoá nhân vật.")}
          onClose={() => setRemoving(null)}
        />
      )}
      {removing?.episode && (
        <Confirm
          title="Xoá tập này?"
          text="Kịch bản, truyện tranh và video đã ghép của tập sẽ bị xoá, không lấy lại được."
          action="Xoá tập"
          onYes={() => run(() => filmApi.removeEpisode(projectId, removing.episode!.id), "Đã xoá tập.")}
          onClose={() => setRemoving(null)}
        />
      )}
      <ToTop className="fixed bottom-20 md:bottom-6 right-6 z-30" />
    </div>
  );
}

/** Đếm nhanh: còn sống mấy người, ai đã chết, mất tích, chưa xuất hiện. */
function tally(film: FilmOverview): string {
  const names = (list: FilmCharacter[]) => list.map((c) => c.name).join(", ");
  const of = (k: Known) => film.characters.filter((c) => conditionOf(c) === k);
  const unseen = film.characters.filter((c) => !film.seen[c.id]?.length);
  return [
    `${CONDITIONS.alive}: ${of("alive").length} người`,
    ...(["hurt", "dead", "missing"] as const).filter((k) => of(k).length).map((k) => `${CONDITIONS[k]}: ${names(of(k))}`),
    ...(unseen.length ? [`Chưa xuất hiện: ${unseen.length === film.characters.length ? "tất cả" : names(unseen)}`] : []),
  ].join(" · ");
}
