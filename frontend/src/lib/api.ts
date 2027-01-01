const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Strategy = {
  id: string;
  name: string;
  description: string | null;
  status: string;
  current_version_id: string | null;
  created_at: string;
  updated_at: string;
};

export type StrategyVersion = {
  id: string;
  version_number: number;
  pine_source: string;
  source_hash: string;
  compiler_version: string;
  compile_status: string;
  created_at: string;
};

export type StrategyDetail = Strategy & { latest_version: StrategyVersion | null };
export type CompilerDiagnostic = { severity: string; code: string; message: string; line: number; column: number };
export type CompileResult = { valid: boolean; language_version: string | null; script_type: string | null; diagnostics: CompilerDiagnostic[]; compiler_stage: string };

export const compilerApi = {
  validate: (pine_source: string) => request<CompileResult>("/compiler/validate", {
    method: "POST", body: JSON.stringify({ pine_source }),
  }),
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}/api${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    cache: "no-store",
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(payload.detail ?? `Request failed (${response.status})`);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export const strategyApi = {
  list: () => request<Strategy[]>("/strategies"),
  get: (id: string) => request<StrategyDetail>(`/strategies/${id}`),
  create: (payload: { name: string; description?: string; pine_source: string }) =>
    request<StrategyDetail>("/strategies", { method: "POST", body: JSON.stringify(payload) }),
  update: (id: string, payload: { name: string; description: string | null }) =>
    request<Strategy>(`/strategies/${id}`, { method: "PUT", body: JSON.stringify(payload) }),
  versions: (id: string) => request<StrategyVersion[]>(`/strategies/${id}/versions`),
  saveVersion: (id: string, pine_source: string) =>
    request<StrategyVersion>(`/strategies/${id}/versions`, {
      method: "POST", body: JSON.stringify({ pine_source }),
    }),
  archive: (id: string) =>
    request<void>(`/strategies/${id}`, { method: "DELETE" }),
};
