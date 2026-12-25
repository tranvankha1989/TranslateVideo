import { useEffect, useState } from "react";
import { Btn, Modal } from "@/features/film/components/ui";
import { API_BASE_URL } from "@/constants/api";
import { APP_VERSION } from "@/constants/version";
import { useRestartApp } from "@/hooks/useRestartApp";

/** Vừa cập nhật xong mà chưa mở lại app: giao diện đã mới nhưng máy chủ bên trong vẫn chạy bản cũ,
 *  các tính năng mới sẽ báo lỗi. /health trả về đúng phiên bản máy chủ đang chạy nên chỉ cần so hai số. */
export function RestartNotice() {
  const [stale, setStale] = useState(false);
  const { state, busy, restart } = useRestartApp();

  useEffect(() => {
    fetch(`${API_BASE_URL}/health`)
      .then((r) => r.json())
      .then((d) => setStale(typeof d?.version === "string" && d.version !== APP_VERSION))
      .catch(() => undefined);
  }, []);

  if (!stale) return null;
  const manual = state === "manual";
  return (
    <Modal
      title="Mở lại app để dùng bản mới"
      onClose={() => setStale(false)}
      footer={
        <>
          <Btn onClick={() => setStale(false)}>Để sau</Btn>
          {manual ? (
            <Btn tone="primary" icon="power_settings_new" onClick={() => window.close()}>Tắt app</Btn>
          ) : (
            <Btn tone="primary" icon="restart_alt" disabled={state === "closing"} onClick={() => restart(busy.length > 0)}>
              {state === "closing" ? "Đang mở lại..." : busy.length ? "Vẫn mở lại ngay" : "Mở lại app"}
            </Btn>
          )}
        </>
      }
    >
      <p className="text-sm text-on-surface-variant leading-relaxed">
        {manual
          ? "Lần này app chưa tự mở lại được. Bạn bấm Tắt app rồi mở lại từ biểu tượng ngoài màn hình nhé."
          : busy.length
            ? `Đang có việc chạy dở: ${busy.join(", ")}. Mở lại bây giờ thì việc đó phải làm lại từ đầu.`
            : `Bản ${APP_VERSION} đã tải xong. App cần tắt vài giây rồi tự mở lại để dùng được các tính năng mới.`}
      </p>
    </Modal>
  );
}
