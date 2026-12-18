export const API_URL = import.meta.env.VITE_API_URL || "https://enterprise-clm-api.onrender.com";
const TOKEN_KEY = "ec_employee_token";

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string | null) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), 20000);
  const parent = options.signal;
  if (parent) {
    if (parent.aborted) controller.abort();
    else parent.addEventListener("abort", () => controller.abort(), { once: true });
  }
  try {
    const response = await fetch(`${API_URL}${path}`, { ...options, headers, signal: controller.signal });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const detail = (data as { detail?: unknown }).detail;
      throw new Error(typeof detail === "string" ? detail : "The request could not be completed.");
    }
    return data as T;
  } catch (error) {
    if (error instanceof Error && error.name === "AbortError") {
      throw new Error("The server took too long to answer. Sign in again.");
    }
    if (error instanceof Error) throw error;
    throw new Error("The server could not be reached.");
  } finally {
    window.clearTimeout(timer);
  }
}

export async function openDocument(versionId: number) {
  const response = await fetch(`${API_URL}/employee/documents/${versionId}`, {
    headers: { Authorization: `Bearer ${getToken() || ""}` },
  });
  if (!response.ok) throw new Error("The document could not be opened.");
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  window.open(url, "_blank", "noopener");
}
