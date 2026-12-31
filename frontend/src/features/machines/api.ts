import { API_BASE_URL } from "@/constants/api";

export type MachineKind = "kaggle" | "modal" | "huggingface";
export type VoiceChoice = "local" | "shared" | "own";

export interface Machine {
  kind: MachineKind;
  url: string;
  key_set: boolean;
  notebook_url: string;
}

export interface MachinesInfo {
  machines: Machine[];
  /** Máy đang tạo nhạc; null là chưa có. */
  music: MachineKind | null;
  voice: VoiceChoice;
  /** Vẽ phim ngay trên máy tính này. */
  local: { ok: boolean; reason: string; installed: boolean; download_gb: number };
  /** Space chỉ đọc giọng nên app đã chuyển sang ô máy đọc giọng riêng. */
  moved?: boolean;
}

export interface PartState {
  ok: boolean;
  /** Đang nạp hoặc đang cài: hỏi lại sau sẽ xong. */
  wait?: boolean;
  text: string;
}

export interface MachineCheck {
  ok: boolean;
  moved?: boolean;
  error?: string;
  gpu?: string | null;
  count?: number;
  music?: PartState;
  voice?: PartState;
  draw?: PartState;
}

async function request<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE_URL}/api/settings${path}`, {
      method,
      ...(body === undefined ? {} : { headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
    });
  } catch {
    throw new Error("App chưa sẵn sàng. Hãy tắt app rồi mở lại.");
  }
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Chưa lưu được, hãy thử lại.");
  return data as T;
}

export const machinesApi = {
  get: () => request<MachinesInfo>("/machines"),
  save: (kind: MachineKind, body: { url: string; key?: string; notebook_url?: string }) => request<MachinesInfo>(`/machines/${kind}`, "PUT", body),
  use: (body: { music?: MachineKind; voice?: VoiceChoice }) => request<MachinesInfo>("/machine-use", "PUT", body),
  check: (kind: MachineKind) => request<MachineCheck>(`/machines/${kind}/check`, "POST"),
  checkToken: (hf_token: string | null) => request<{ ok: boolean; account?: string; error?: string }>("/hardware/check-hf-token", "POST", { hf_token }),
};
