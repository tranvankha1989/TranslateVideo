import { Icon } from "./ui";

/** Chỗ của hình nhân vật khi chưa có hình: nói rõ việc cần làm, không vẽ người thay thế. */
export function NoPicture() {
  return (
    <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 p-4 text-center">
      <Icon name="person_add" className="text-3xl text-white/30" />
      <p className="text-sm text-on-surface">Chưa có hình</p>
      <p className="max-w-xs text-xs text-on-surface-variant">Chép câu lệnh vẽ trong phần Hình nhân vật, rồi tải hình anime lên.</p>
    </div>
  );
}
