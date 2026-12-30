import type { MachineKind } from "./api";

export const MOVED = "Space này chỉ đọc giọng nên app đã chuyển nó sang mục Máy đọc giọng riêng.";

/** Tên và lời giới thiệu ngắn của từng máy. */
export const MACHINES: Record<MachineKind, { name: string; icon: string; about: string; url: string }> = {
  kaggle: { name: "Kaggle", icon: "cloud", about: "Miễn phí khoảng 30 giờ mỗi tuần. Bạn phải tự bật máy trước khi dùng.", url: "ten-cua-ban.ngrok-free.dev" },
  modal: { name: "Modal", icon: "bolt", about: "Tự bật khi cần, tính tiền theo thời gian máy chạy.", url: "ten-ban--yue2-music-worker-serve.modal.run" },
  huggingface: { name: "Hugging Face", icon: "hub", about: "Space tạo nhạc bạn tự cài. Chưa vẽ phim được.", url: "ten-ban-yue2-music.hf.space" },
};
