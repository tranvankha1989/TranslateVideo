import { toast } from "sonner";

/** Hình đang nằm trong bộ nhớ tạm; không có hoặc không đọc được thì tự báo cho người dùng. */
export async function clipboardImage(): Promise<File | undefined> {
  try {
    for (const item of await navigator.clipboard.read()) {
      const type = item.types.find((t) => t.startsWith("image/"));
      if (type) return new File([await item.getType(type)], "hinh", { type });
    }
    toast.error("Chưa có hình trong bộ nhớ tạm. Hãy bấm chuột phải vào hình AI vẽ, chọn Sao chép hình ảnh.");
  } catch {
    toast.error("Trình duyệt không cho đọc hình. Hãy bấm Ctrl+V hoặc chọn file hình.");
  }
}
