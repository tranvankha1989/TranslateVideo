import { useCallback, useState } from "react";

/** Chữ đang soạn, giữ lại khi bấm tạo, sang trang khác hay tắt app. Chưa gõ gì thì dùng `initial`. */
export function useDraft(key: string, initial = ""): [string, (v: string) => void] {
  const [text, setText] = useState(() => {
    try {
      return localStorage.getItem(key) ?? initial;
    } catch {
      return initial;
    }
  });
  const change = useCallback(
    (v: string) => {
      setText(v);
      try {
        localStorage.setItem(key, v);
      } catch {
        /* bộ nhớ trình duyệt đầy: vẫn soạn tiếp được, chỉ là không giữ lại */
      }
    },
    [key],
  );
  return [text, change];
}
