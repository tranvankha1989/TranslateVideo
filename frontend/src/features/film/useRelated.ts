import { useEffect, useState } from "react";
import { filmApi } from "./api";
import type { Related } from "./types";

const NONE: Related = { places: [], signs: [] };
const known = new Map<string, Related>();

/** Nơi chốn và hoạt cảnh hợp với lời văn. Đang gõ thì đợi ngừng tay mới hỏi máy chủ. */
export function useRelated(projectId: string, text: string): Related {
  const key = text.trim().slice(0, 2000);
  const [found, setFound] = useState<Related>(known.get(key) ?? NONE);
  useEffect(() => {
    let live = true;
    const ready = key ? known.get(key) : NONE;
    const timer = setTimeout(async () => {
      try {
        const got = ready ?? (await filmApi.suggestPictures(projectId, key)).related;
        known.set(key, got);
        if (live) setFound(got);
      } catch {
        // Không hỏi được thì chỉ hiện món đang chọn, người dùng vẫn mở được danh sách đủ
      }
    }, ready ? 0 : 500);
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [projectId, key]);
  return found;
}
