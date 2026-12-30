import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { isJobActive, useFilmStore } from "@/store/useFilmStore";
import { filmApi } from "../api";
import type { DrawSample, FilmOverview } from "../types";
import { Btn, Field, Select } from "./ui";

const PLACE: Record<string, string> = { kaggle: "Kaggle", modal: "Modal", local: "máy của bạn" };

/** Vẽ thử một hình của nhân vật. Máy vẽ thì cài ở trang Cài đặt. */
export function DrawMachines({ film }: { film: FilmOverview }) {
  const navigate = useNavigate();
  const drawable = film.characters.filter((c) => c.look.body_image);
  const [picked, setPicked] = useState("");
  const who = drawable.find((c) => c.id === picked) ?? drawable[0];
  const track = useFilmStore((s) => s.track);
  const job = useFilmStore((s) => s.jobs.filter((j) => j.kind === "draw" && j.project_id === film.id).at(-1));
  const drawing = !!job && isJobActive(job);
  const sample = job?.status === "done" ? (job.result as DrawSample | null) : null;

  const draw = async () => {
    try {
      track(await filmApi.drawSample(film.id, who.id));
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  return (
    <section className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="text-lg font-semibold text-on-surface mr-auto">Vẽ hình bằng AI</h2>
        <Btn icon="settings" onClick={() => navigate("/settings")}>Cài máy GPU</Btn>
      </div>
      <p className="text-sm text-on-surface-variant leading-relaxed">App gọi Kaggle trước, không được thì sang Modal. Cả hai không được thì app hỏi bạn có muốn vẽ trên máy này không.</p>
      <div className="max-w-xl">
        <div className="glass-card rounded-xl border border-white/5 p-4 flex flex-col gap-4">
          {who ? (
            <div className="flex flex-wrap items-end gap-2">
              <div className="flex-1 min-w-40">
                <Field label="Vẽ thử một hình của"><Select value={who.id} options={drawable.map((c) => ({ value: c.id, label: c.name }))} onChange={setPicked} disabled={drawing} /></Field>
              </div>
              {drawing ? <Btn icon="stop" onClick={() => filmApi.cancel(job.id)}>Dừng</Btn> : <Btn tone="primary" icon="brush" onClick={draw}>Vẽ thử</Btn>}
            </div>
          ) : (
            <p className="text-sm text-on-surface-variant">Thêm hình toàn thân cho một nhân vật thì mới vẽ thử được.</p>
          )}
          {drawing && <p className="text-sm text-on-surface-variant" role="status">{job.label}…</p>}
          {job?.status === "error" && <p className="text-sm text-red-300">{job.error}</p>}
          {sample && (
            <figure className="flex flex-col gap-2">
              <img src={sample.url} alt="Hình AI vừa vẽ thử" className="w-full max-w-md rounded-lg" />
              <figcaption className="text-sm text-on-surface-variant">Vẽ trên {PLACE[sample.host] ?? sample.host}, hết {sample.seconds} giây.</figcaption>
            </figure>
          )}
        </div>
      </div>
    </section>
  );
}
