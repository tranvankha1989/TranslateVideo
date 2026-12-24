import { useEffect, useState } from "react";
import { Btn, Modal } from "@/features/film/components/ui";
import { API_BASE_URL } from "@/constants/api";
import { APP_VERSION } from "@/constants/version";

/** Vừa cập nhật xong mà chưa mở lại app: giao diện đã mới nhưng máy chủ bên trong vẫn chạy bản cũ,
 *  các tính năng mới sẽ báo lỗi. /health trả về đúng phiên bản máy chủ đang chạy nên chỉ cần so hai số. */
export function RestartNotice() {
  const [stale, setStale] = useState(false);

  useEffect(() => {
    fetch(`${API_BASE_URL}/health`)
      .then((r) => r.json())
      .then((d) => setStale(typeof d?.version === "string" && d.version !== APP_VERSION))
      .catch(() => undefined);
  }, []);

  if (!stale) return null;
  return (
    <Modal
      title="Mở lại app để dùng bản mới"
      onClose={() => setStale(false)}
      footer={<><Btn onClick={() => setStale(false)}>Để sau</Btn><Btn tone="primary" icon="power_settings_new" onClick={() => window.close()}>Tắt app</Btn></>}
    >
      <p className="text-sm text-on-surface-variant leading-relaxed">
        Bản {APP_VERSION} đã tải xong, nhưng phần máy chủ bên trong vẫn đang chạy bản cũ nên các tính năng mới chưa dùng được.
        Hãy tắt app rồi mở lại. Nếu đang dịch video hoặc tạo nhạc thì đợi xong đã nhé.
      </p>
    </Modal>
  );
}
