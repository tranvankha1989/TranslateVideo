import { playCompletionSound, playNotificationSound } from "@/utils/audioUtils";

// Báo khi tác vụ chạy lâu kết thúc: âm thanh + thông báo Windows (khi người dùng không nhìn vào app).
// Thông báo trong app vẫn do toast ở từng nơi gọi đảm nhiệm.
export type TaskNotifyChannel = "sound" | "popup";

const OFF_KEYS: Record<TaskNotifyChannel, string> = {
  sound: "vt_notify_sound_off",
  popup: "vt_notify_popup_off",
};

export function isNotifyEnabled(channel: TaskNotifyChannel): boolean {
  try {
    return localStorage.getItem(OFF_KEYS[channel]) !== "1";
  } catch {
    return true;
  }
}

export function setNotifyEnabled(channel: TaskNotifyChannel, on: boolean) {
  try {
    if (on) localStorage.removeItem(OFF_KEYS[channel]);
    else localStorage.setItem(OFF_KEYS[channel], "1");
  } catch {}
}

export function showDesktopNotification(title: string, body: string) {
  try {
    if (!("Notification" in window) || Notification.permission !== "granted") return;
    // silent: app tự phát âm thanh riêng, tránh kêu 2 lần
    const notif = new Notification(title, { body, icon: "/app.png", silent: true });
    notif.onclick = () => {
      window.focus();
      notif.close();
    };
  } catch {}
}

const SOUND_GAP_MS = 3000;
let lastSoundAt = 0;

export function notifyTask(title: string, body: string, kind: "done" | "attention" = "done") {
  // Nhiều tác vụ xong cùng lúc (vd. 2 bài nhạc) chỉ kêu 1 lần
  if (isNotifyEnabled("sound") && Date.now() - lastSoundAt > SOUND_GAP_MS) {
    lastSoundAt = Date.now();
    if (kind === "done") playCompletionSound();
    else playNotificationSound();
  }
  if (isNotifyEnabled("popup") && !document.hasFocus()) showDesktopNotification(title, body);
}
