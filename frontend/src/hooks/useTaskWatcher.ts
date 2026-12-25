import { useEffect, useRef } from "react";
import { useLocation } from "react-router-dom";
import { toast } from "sonner";
import { API_BASE_URL } from "@/constants/api";
import { isActive } from "@/features/music/types";
import { isJobActive, useFilmStore } from "@/store/useFilmStore";
import { useMusicStore } from "@/store/useMusicStore";
import { useVideoTranslateStore } from "@/store/useVideoTranslateStore";
import { notifyTask } from "@/utils/taskNotify";

const VIDEO_POLL_MS = 3000;
const MUSIC_POLL_MS = 5000;
const FILM_POLL_MS = 1500;

/** Báo kết quả tác vụ dịch video (dùng chung cho trang Dịch Video và lúc đang ở trang khác). */
export function announceVideoTask(status: string, error?: string | null) {
  if (status === "completed") {
    toast.success("🎉 Video đã hoàn tất dịch & lồng tiếng!");
    notifyTask("Video đã hoàn tất", "Video đã dịch và lồng tiếng xong. Nhấp để xem.");
  } else if (status === "waiting_manual_translation") {
    toast.success("✅ Đã tạo phụ đề gốc thành công! Sang Bước 2 để dịch kịch bản.");
    notifyTask("Phụ đề gốc đã sẵn sàng", "Mở app để dịch kịch bản ở Bước 2.", "attention");
  } else if (status === "failed") {
    const message = error || "Quá trình dịch video gặp sự cố";
    toast.error(message);
    notifyTask("Dịch video gặp lỗi", message, "attention");
  }
}

/** Theo dõi tác vụ chạy ở Backend khi người dùng đã rời trang của tác vụ đó. */
export function useTaskWatcher() {
  const { pathname } = useLocation();
  const taskId = useVideoTranslateStore((s) => s.taskId);
  const isProcessing = useVideoTranslateStore((s) => s.isProcessing);
  const tracks = useMusicStore((s) => s.tracks);
  const hasActiveTrack = tracks.some((t) => isActive(t.status) || t.singing != null);

  // Trang Dịch Video tự hỏi trạng thái khi đang mở; ở trang khác thì hỏi tại đây
  const watchVideo = isProcessing && !!taskId && pathname !== "/video-translate";
  useEffect(() => {
    if (!watchVideo) return;
    let stopped = false;
    const id = setInterval(async () => {
      try {
        const res = await fetch(`${API_BASE_URL}/api/video-translate/status/${taskId}`);
        if (res.status === 404) clearInterval(id); // Backend đã khởi động lại, tác vụ không còn
        if (!res.ok) return;
        const data = await res.json();
        const store = useVideoTranslateStore.getState();
        if (stopped || store.taskId !== taskId || !store.isProcessing) return;
        store.setTaskStatus(data);
        if (["completed", "waiting_manual_translation", "failed"].includes(data.status)) {
          store.setIsProcessing(false);
          store.setIsRedubbing(false);
          announceVideoTask(data.status, data.error);
        }
      } catch {
        /* backend tạm thời không phản hồi: thử lại ở lượt sau */
      }
    }, VIDEO_POLL_MS);
    return () => {
      stopped = true;
      clearInterval(id);
    };
  }, [watchVideo, taskId]);

  // Trang Tạo nhạc tự làm mới danh sách khi đang mở
  const watchMusic = hasActiveTrack && pathname !== "/music";
  useEffect(() => {
    if (!watchMusic) return;
    const id = setInterval(() => {
      useMusicStore.getState().refreshTracks().catch(() => {});
    }, MUSIC_POLL_MS);
    return () => clearInterval(id);
  }, [watchMusic]);

  // Mở app lên mà máy chủ còn đang làm dở việc gì thì hiện ra ngay
  useEffect(() => {
    useFilmStore.getState().refresh().catch(() => {});
  }, []);

  // Việc làm phim: hỏi ở một chỗ này cho mọi trang, có việc đang chạy mới hỏi
  const watchFilm = useFilmStore((s) => s.jobs.some(isJobActive));
  useEffect(() => {
    if (!watchFilm) return;
    const id = setInterval(() => {
      useFilmStore.getState().refresh().catch(() => {});
    }, FILM_POLL_MS);
    return () => clearInterval(id);
  }, [watchFilm]);

  // Báo khi một bài đang tạo chuyển sang hoàn tất hoặc lỗi
  const seenActive = useRef(new Set<string>());
  useEffect(() => {
    for (const t of tracks) {
      if (isActive(t.status)) {
        seenActive.current.add(t.id);
      } else if (seenActive.current.delete(t.id)) {
        if (t.status === "completed") {
          const review = t.lines === "review";
          toast.success(review ? `Bài "${t.title}" đã hát xong. Vào nghe và duyệt từng câu nhé.` : `Bài "${t.title}" đã tạo xong!`);
          notifyTask(review ? "Bài hát chờ bạn duyệt" : "Bài hát đã tạo xong", review ? `"${t.title}" đã hát xong, chờ duyệt từng câu.` : `"${t.title}" đã sẵn sàng để nghe.`);
        } else if (t.status === "failed") {
          toast.error(`Bài "${t.title}" tạo không thành công.`);
          notifyTask("Tạo nhạc gặp lỗi", `"${t.title}" tạo không thành công.`, "attention");
        }
      }
    }
  }, [tracks]);
}
