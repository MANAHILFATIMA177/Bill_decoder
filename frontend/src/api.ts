import type { Bill, BillSummary, Health, QA } from "./types";

export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message); }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`/api${path}`, init);
  } catch {
    throw new ApiError("Cannot reach the server. Check your connection and try again.", 0);
  }
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") msg = body.detail;
      else if (Array.isArray(body.detail)) msg = body.detail.map((d: { msg: string }) => d.msg).join("; ");
    } catch { /* non-JSON error body */ }
    throw new ApiError(msg, res.status);
  }
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
}

export const api = {
  health: () => request<Health>("/health"),
  questions: () => request<string[]>("/questions"),
  listBills: () => request<BillSummary[]>("/bills"),
  getBill: (id: string) => request<Bill>(`/bills/${id}`),
  uploadBill: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<Bill>("/bills", { method: "POST", body: form });
  },
  addSamples: () => request<Bill[]>("/samples", { method: "POST" }),
  deleteBill: (id: string) => request<void>(`/bills/${id}`, { method: "DELETE" }),
  ask: (id: string, question: string) =>
    request<QA>(`/bills/${id}/questions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    }),
  imageUrl: (id: string) => `/api/bills/${id}/image`,
};
