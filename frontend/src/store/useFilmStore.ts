import { create } from "zustand";
import { toast } from "sonner";
import { filmApi } from "@/features/film/api";
import type { FilmJob } from "@/features/film/types";
import { notifyTask } from "@/utils/taskNotify";

interface FilmStore {
  jobs: FilmJob[];
  /** Ghi nhận việc vừa bắt đầu để giao diện hiện ngay, không đợi lượt hỏi sau. */
  track: (job: FilmJob) => void;
  refresh: () => Promise<void>;
}

export const isJobActive = (j: FilmJob) => j.status === "queued" || j.status === "running";

const DONE_TEXT: Record<FilmJob["kind"], string> = {
  ai: "Biên kịch AI đã làm xong.",
  import: "Đã chia xong kịch bản thành từng tập, mời bạn xem lại.",
  panels: "",
  render: "Đã dựng xong các cảnh.",
  frames: "Đã vẽ xong các khung hình, mời bạn xem.",
  draw: "Đã vẽ thử xong.",
  join: "Đã ghép xong tập phim!",
};

function announce(job: FilmJob) {
  if (job.status === "error") {
    toast.error(job.error || "Có lỗi khi làm phim.");
    if (job.kind !== "panels") notifyTask("Làm phim gặp lỗi", job.error, "attention");
  } else if (job.status === "done" && DONE_TEXT[job.kind]) {
    toast.success(DONE_TEXT[job.kind]);
    notifyTask("Làm phim", DONE_TEXT[job.kind]);
  }
}

let asking = false; // máy chủ trả lời chậm thì đợi, hỏi chồng lên nhau sẽ báo "xong" nhiều lần

export const useFilmStore = create<FilmStore>()((set, get) => ({
  jobs: [],
  track: (job) => set((s) => ({ jobs: [...s.jobs.filter((j) => j.id !== job.id), job] })),
  refresh: async () => {
    if (asking) return;
    asking = true;
    const before = new Set(get().jobs.filter(isJobActive).map((j) => j.id));
    const jobs = await filmApi.jobs().finally(() => { asking = false; });
    set({ jobs });
    for (const j of jobs) if (before.has(j.id) && !isJobActive(j)) announce(j);
  },
}));
