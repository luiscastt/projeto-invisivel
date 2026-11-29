import { useQuery } from "@tanstack/react-query";
export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}
export async function api<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body && !(options.body instanceof FormData))
    headers.set("Content-Type", "application/json");
  let response: Response;
  try {
    response = await fetch("/api/v1" + path, {
      ...options,
      headers,
      credentials: "omit",
      cache: "no-store",
    });
  } catch {
    throw new ApiError(
      0,
      "Não foi possível alcançar o servidor. Confira sua conexão.",
    );
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const detail =
      typeof body.detail === "string"
        ? body.detail
        : Array.isArray(body.detail)
          ? body.detail.map((x: { msg?: string }) => x.msg).join(" · ")
          : "Falha ao consultar o serviço (" + response.status + ").";
    throw new ApiError(response.status, detail);
  }
  return response.status === 204 ? (undefined as T) : response.json();
}
export function useApi<T>(path: string, enabled = true) {
  return useQuery<T, Error>({
    queryKey: [path],
    queryFn: () => api<T>(path),
    enabled,
  });
}
export function params(
  values: Record<string, string | number | boolean | undefined>,
) {
  const q = new URLSearchParams();
  Object.entries(values).forEach(([k, v]) => {
    if (v !== "" && v !== undefined) q.set(k, String(v));
  });
  return q.toString();
}
