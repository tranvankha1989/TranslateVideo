import { create } from "zustand";

/** Một lời gọi máy chủ đang chờ trả lời. */
export interface Pending {
  id: number;
  label: string;
  since: number;
}

interface ActivityState {
  pending: Pending[];
  begin: (label: string) => number;
  end: (id: number) => void;
}

let next = 1;

export const useActivityStore = create<ActivityState>((set) => ({
  pending: [],
  begin: (label) => {
    const id = next++;
    set((s) => ({ pending: [...s.pending, { id, label, since: Date.now() }] }));
    return id;
  },
  end: (id) => set((s) => ({ pending: s.pending.filter((p) => p.id !== id) })),
}));

// Tên dễ hiểu cho từng việc; dòng nào khớp trước thì dùng dòng đó
const NAMES: [RegExp, string][] = [
  [/\/voices\/clone/, "Đang tạo giọng mới"],
  [/\/voices\/(random|save-random)/, "Đang tạo giọng ngẫu nhiên"],
  [/\/tts\/stitch/, "Đang ghép giọng đọc"],
  [/\/tts/, "Đang tạo giọng đọc"],
  [/\/caption\/transcribe/, "Đang nghe và chép lời video"],
  [/\/caption\/export/, "Đang xuất video có phụ đề"],
  [/\/caption\/(align-script|optimize-chunks|trim-silences)/, "Đang chỉnh phụ đề"],
  [/\/bgm\/mix/, "Đang trộn nhạc nền"],
  [/studio-(redub|add)-segment|synthesize/, "Đang đọc lại câu"],
  [/studio-quick-remux/, "Đang ghép lại video"],
  [/separate-vocal/, "Đang tách giọng và nhạc"],
  [/\/translate\//, "Đang dịch"],
  [/\/music\/generate/, "Đang gửi bài hát đi"],
  [/\/music\/tracks\/[^/]+\/singer/, "Đang đổi giọng hát"],
  [/\/music\/worker|\/hardware\/test/, "Đang thử kết nối máy chủ"],
  [/\/film\/.*\/voices\/suggest/, "AI đang chọn giọng"],
  [/\/film\/.*\/weapons\/suggest/, "AI đang chọn vũ khí"],
  [/\/film\/.*character-preview/, "Đang vẽ nhân vật"],
  [/\/film\/.*\/(sheet|read|form\/read|characters\/read)$/, "Đang đọc nội dung bạn đưa vào"],
  [/\/film\/.*\/move/, "Đang chuyển thư mục phim"],
  [/perform-update/, "Đang tải bản cập nhật"],
  [/check-update/, "Đang kiểm tra bản mới"],
  [/upload|\/images|\/songs/, "Đang tải file lên"],
];
// Việc chạy ngầm người dùng không bấm, hoặc hộp thoại của Windows đang chờ người dùng
const QUIET = /heartbeat|tab-closed|\/sync\/|\/cancel|folders\/pick|browse-directory|open-|\/show$|\/log/;

/** Đếm mọi lời gọi máy chủ do người dùng bấm, để màn hình luôn cho biết app đang làm gì. */
export function watchRequests() {
  const original = window.fetch.bind(window);
  window.fetch = async (input, init) => {
    const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    const method = (init?.method ?? (input instanceof Request ? input.method : "GET")).toUpperCase();
    const path = url.split("?")[0];
    if (method === "GET" || !path.includes("/api/") || QUIET.test(path)) return original(input, init);
    const { begin, end } = useActivityStore.getState();
    const id = begin(NAMES.find(([test]) => test.test(path))?.[1] ?? "Đang xử lý");
    try {
      return await original(input, init);
    } finally {
      end(id);
    }
  };
}
