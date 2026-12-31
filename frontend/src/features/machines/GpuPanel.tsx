import { useCallback, useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { toast } from "sonner";
import { Btn, Icon, Select } from "@/features/film/components/ui";
import { useMusicStore } from "@/store/useMusicStore";
import { useTTSStore } from "@/store/useTTSStore";
import { machinesApi, type Machine, type MachineCheck, type MachineKind, type MachinesInfo, type VoiceChoice } from "./api";
import { MachineDialog, VoiceMachineDialog } from "./MachineDialogs";
import { MACHINES, MOVED } from "./machines";

/** Nơi duy nhất cài máy GPU cho cả app: bước 1 cài máy, bước 2 chọn việc nào dùng máy nào. */
export function GpuPanel() {
  const timers = useRef<Partial<Record<MachineKind, number>>>({});
  useEffect(() => {
    const all = timers.current;
    return () => Object.values(all).forEach(clearTimeout); // rời trang thì thôi hỏi, để máy Modal được tắt
  }, []);
  const hardware = useTTSStore((s) => s.hardwareConfig);
  const fetchHardware = useTTSStore((s) => s.fetchHardwareSettings);
  const updateHardware = useTTSStore((s) => s.updateHardwareSettings);
  const refreshMusic = useMusicStore((s) => s.refreshHealth);
  const [info, setInfo] = useState<MachinesInfo | null>(null);
  const [failed, setFailed] = useState(false);
  const [checks, setChecks] = useState<Partial<Record<MachineKind, MachineCheck | "busy">>>({});
  const testOwn = useTTSStore((s) => s.testRemoteGpuConnection);
  const [own, setOwn] = useState<{ ok: boolean; error?: string } | "busy" | null>(null);
  const [editing, setEditing] = useState<MachineKind | "own" | null>(null);

  const load = useCallback(async () => {
    try {
      setInfo(await machinesApi.get());
      setFailed(false);
    } catch {
      setFailed(true);
    }
    void fetchHardware();
  }, [fetchHardware]);
  useEffect(() => {
    let on = true;
    machinesApi.get().then((x) => on && setInfo(x), () => on && setFailed(true));
    void fetchHardware();
    return () => {
      on = false;
    };
  }, [fetchHardware]);

  if (!info)
    return (
      <section className="p-6 rounded-3xl bg-surface-variant/20 border border-white/10 flex items-center gap-4">
        <p className="text-sm text-on-surface-variant mr-auto">{failed ? "Chưa đọc được cài đặt máy GPU." : "Đang xem các máy GPU…"}</p>
        {failed && <Btn icon="refresh" onClick={load}>Thử lại</Btn>}
      </section>
    );

  const check = async (kind: MachineKind, again = 0) => {
    clearTimeout(timers.current[kind]);
    if (!again) setChecks((c) => ({ ...c, [kind]: "busy" }));
    let got: MachineCheck;
    try {
      got = await machinesApi.check(kind);
    } catch (e) {
      got = { ok: false, error: (e as Error).message };
    }
    setChecks((c) => ({ ...c, [kind]: got.moved ? undefined : got }));
    if (got.ok && again < MOST_AGAIN && [got.music, got.voice, got.draw].some((p) => p?.wait)) {
      timers.current[kind] = window.setTimeout(() => void check(kind, again + 1), AGAIN_MS);
    }
    if (got.moved) {
      toast.success(MOVED);
      await load();
      void refreshMusic();
    }
  };
  const checkOwn = async () => {
    setOwn("busy");
    const got = await testOwn(hardware.remote_gpu_url || "");
    setOwn({ ok: got.ok, error: got.error });
  };

  const applied = async (next: MachinesInfo) => {
    setInfo(next);
    await fetchHardware();
    void refreshMusic();
  };
  const use = async (body: { music?: MachineKind; voice?: VoiceChoice }) => {
    try {
      await applied(await machinesApi.use(body));
      toast.success("Đã đổi máy.");
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  const setLines = async (n: number) => {
    const ok = await updateHardware({
      use_remote_gpu: hardware.use_remote_gpu, remote_gpu_url: hardware.remote_gpu_url || "", remote_gpu_shared: !!hardware.remote_gpu_shared, remote_concurrency: n,
    });
    if (!ok) toast.error("Chưa lưu được, hãy thử lại.");
  };

  const byKind = Object.fromEntries(info.machines.map((m) => [m.kind, m])) as Record<MachineKind, Machine>;
  const ready = info.machines.filter((m) => m.url);
  const ownUrl = hardware.remote_gpu_url || "";
  const musicName = info.music ? MACHINES[info.music].name : null;
  const drawHint = byKind.kaggle.url
    ? byKind.modal.url ? "Kaggle bận hoặc tắt thì sang Modal, không được nữa thì hỏi bạn có vẽ trên máy tính này không." : "Kaggle tắt thì app hỏi bạn có vẽ trên máy tính này không."
    : byKind.modal.url ? "Chưa cài Kaggle nên app gọi Modal, máy tính tiền. Cài Kaggle ở trên để vẽ miễn phí." : "Chưa cài máy nào nên app sẽ hỏi bạn có vẽ trên máy tính này không.";

  const shown = info.machines.filter((m) => m.kind !== "huggingface" || m.url);

  return (
    <section className="p-6 rounded-3xl bg-surface-variant/20 border border-white/10 flex flex-col gap-8">
      <header>
        <h2 className="text-lg font-bold text-on-surface">Máy GPU</h2>
        <p className="text-sm text-on-surface-variant mt-1 max-w-prose leading-relaxed">Mỗi máy chỉ cài một lần, rồi dùng chung cho tạo nhạc, đọc giọng và vẽ phim.</p>
      </header>

      <div className="flex flex-col gap-3">
        <h3 className="font-semibold text-on-surface">1. Các máy của bạn</h3>
        <ul className="rounded-2xl bg-black/20 divide-y divide-white/5">
          {shown.map((m) => (
            <MachineRow
              key={m.kind}
              icon={MACHINES[m.kind].icon}
              name={MACHINES[m.kind].name}
              about={MACHINES[m.kind].about}
              detail={m.url ? <CheckLine check={checks[m.kind]} /> : <State icon="radio_button_unchecked" text="Chưa cài" />}
            >
              {m.kind === "kaggle" && m.notebook_url && (
                <Btn tone="ghost" icon="open_in_new" onClick={() => window.open(m.notebook_url, "_blank", "noopener")}>Mở Kaggle</Btn>
              )}
              {m.url && <Btn icon="network_check" busy={checks[m.kind] === "busy"} onClick={() => check(m.kind)}>Kiểm tra</Btn>}
              <Btn tone={m.url ? "soft" : "primary"} onClick={() => setEditing(m.kind)}>{m.url ? "Sửa" : "Cài đặt"}</Btn>
            </MachineRow>
          ))}
          {ownUrl && (
            <MachineRow icon="record_voice_over" name="Máy đọc giọng riêng" about="Google Colab hoặc Hugging Face, chỉ để đọc giọng." detail={own && own !== "busy" && own.ok ? <State icon="check_circle" tone="text-emerald-300" text="Đọc giọng" /> : <CheckLine check={own ?? undefined} />}>
              <Btn icon="network_check" busy={own === "busy"} onClick={checkOwn}>Kiểm tra</Btn>
              <Btn onClick={() => setEditing("own")}>Sửa</Btn>
            </MachineRow>
          )}
          <MachineRow
            icon="computer"
            name="Máy tính này"
            about={hardware.cuda_available ? `Card ${hardware.cuda_device_name || "NVIDIA"}. Chậm hơn máy trên mạng.` : "Bản app này đọc giọng bằng CPU nên rất chậm."}
            detail={<State icon="check_circle" tone="text-emerald-300" text={info.local.ok ? "Luôn dùng được" : `Đọc giọng được. Vẽ phim thì không: ${info.local.reason}`} />}
          />
        </ul>
        <div className="flex flex-wrap gap-2">
          {!byKind.huggingface.url && <Btn tone="ghost" icon="add" onClick={() => setEditing("huggingface")}>Thêm máy Hugging Face</Btn>}
          {!ownUrl && <Btn tone="ghost" icon="add" onClick={() => setEditing("own")}>Thêm máy đọc giọng riêng</Btn>}
        </div>
      </div>

      <div className="flex flex-col gap-3">
        <h3 className="font-semibold text-on-surface">2. Việc nào dùng máy nào</h3>
        <ul className="rounded-2xl bg-black/20 divide-y divide-white/5">
          <JobRow icon="music_note" name="Tạo nhạc" hint={info.music === "modal" ? "Modal tính tiền theo thời gian máy chạy." : info.music === "kaggle" ? "Nhớ bật máy trên Kaggle trước khi tạo nhạc." : undefined}>
            <Select
              label="Máy tạo nhạc"
              value={info.music ?? ""}
              disabled={!ready.length}
              options={[...(info.music ? [] : [{ value: "", label: ready.length ? "Chọn máy…" : "Chưa có máy" }]), ...ready.map((m) => ({ value: m.kind as string, label: MACHINES[m.kind].name }))]}
              onChange={(v) => v && use({ music: v as MachineKind })}
            />
          </JobRow>
          <JobRow icon="record_voice_over" name="Đọc giọng, bóc phụ đề" hint={info.voice === "shared" ? "Bài hát được làm trước, đọc giọng đợi máy rảnh." : undefined}>
            <Select
              label="Máy đọc giọng"
              value={info.voice}
              options={[
                { value: "local", label: "Máy tính này" },
                ...(musicName || info.voice === "shared" ? [{ value: "shared" as const, label: `${musicName ?? "Máy"} (chung với tạo nhạc)` }] : []),
                ...(ownUrl || info.voice === "own" ? [{ value: "own" as const, label: "Máy đọc giọng riêng" }] : []),
              ]}
              onChange={(voice) => use({ voice })}
            />
          </JobRow>
          <JobRow icon="brush" name="Vẽ phim" hint={drawHint}>
            <p className="text-sm text-on-surface sm:text-right">App tự chọn</p>
          </JobRow>
        </ul>
        {info.voice !== "local" && (
          <details className="text-sm text-on-surface-variant">
            <summary className="cursor-pointer min-h-10 flex items-center">Tuỳ chỉnh thêm</summary>
            <div className="flex flex-wrap items-center gap-4">
              <span className="flex-1 min-w-48">Số câu gửi đọc cùng lúc. Nên để 2.</span>
              <Select
                label="Số câu gửi đọc cùng lúc"
                className="w-24"
                value={String(hardware.remote_concurrency || 2)}
                options={["1", "2", "3", "4"].map((v) => ({ value: v, label: v }))}
                onChange={(v) => setLines(Number(v))}
              />
            </div>
          </details>
        )}
      </div>

      {editing === "own" && <VoiceMachineDialog onClose={() => setEditing(null)} onSaved={async () => { setOwn(null); await load(); }} />}
      {editing && editing !== "own" && (
        <MachineDialog
          machine={byKind[editing]}
          onClose={() => setEditing(null)}
          onSaved={async (next) => {
            const kind = editing;
            await applied(next);
            setChecks((c) => ({ ...c, [kind]: undefined }));
            if (kind !== "modal" && next.machines.find((m) => m.kind === kind)?.url) void check(kind); // hỏi Modal là bật máy, tính tiền
          }}
        />
      )}
    </section>
  );
}

function MachineRow({ icon, name, about, detail, children }: { icon: string; name: string; about: string; detail: ReactNode; children?: ReactNode }) {
  return (
    <li className="p-4 flex flex-col sm:flex-row sm:items-center gap-4">
      <div className="flex items-start gap-4 flex-1 min-w-0">
        <Icon name={icon} className="text-primary mt-0.5" />
        <div className="min-w-0 flex flex-col gap-1">
          <h4 className="font-semibold text-on-surface">{name}</h4>
          <p className="text-sm text-on-surface-variant leading-relaxed">{about}</p>
          {detail}
        </div>
      </div>
      {children && <div className="flex flex-wrap gap-2 sm:justify-end">{children}</div>}
    </li>
  );
}

function JobRow({ icon, name, hint, children }: { icon: string; name: string; hint?: string; children: ReactNode }) {
  return (
    <li className="p-4 flex flex-col sm:flex-row sm:items-center gap-4">
      <div className="flex items-start gap-4 flex-1 min-w-0">
        <Icon name={icon} className="text-primary mt-0.5" />
        <div className="min-w-0 flex flex-col gap-1">
          <h4 className="font-semibold text-on-surface">{name}</h4>
          {hint && <p className="text-sm text-on-surface-variant leading-relaxed">{hint}</p>}
        </div>
      </div>
      <div className="sm:w-64 shrink-0">{children}</div>
    </li>
  );
}

function State({ icon, text, tone = "text-on-surface-variant" }: { icon: string; text: string; tone?: string }) {
  return (
    <p className={`text-sm flex items-start gap-2 ${tone}`}>
      <Icon name={icon} className="text-base mt-0.5" />
      <span className="min-w-0">{text}</span>
    </p>
  );
}

/** Máy đang nạp thì tự hỏi lại, nhiều nhất chừng 10 phút. */
const AGAIN_MS = 15_000;
const MOST_AGAIN = 40;

const PARTS = { music: "Tạo nhạc", voice: "Đọc giọng", draw: "Vẽ phim" } as const;

/** Kết quả hỏi thử: máy đang bật không, từng việc làm được chưa. */
function CheckLine({ check }: { check?: MachineCheck | "busy" }) {
  if (!check) return <State icon="link" text="Đã có địa chỉ" />;
  if (check === "busy") return <State icon="hourglass_top" text="Đang hỏi máy, có thể mất vài phút…" />;
  if (!check.ok) return <State icon="cloud_off" tone="text-red-300" text={check.error || "Chưa kết nối được."} />;
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1" aria-label="Kết quả kiểm tra">
      {(Object.keys(PARTS) as (keyof typeof PARTS)[]).map((k) => {
        const part = check[k];
        return (
          <li key={k}>
            <State icon={part?.ok ? "check_circle" : part?.wait ? "hourglass_top" : "error"} tone={part?.ok ? "text-emerald-300" : "text-amber-300"} text={part?.ok ? PARTS[k] : `${PARTS[k]}: ${part?.text ?? "chưa rõ"}`} />
          </li>
        );
      })}
    </ul>
  );
}
