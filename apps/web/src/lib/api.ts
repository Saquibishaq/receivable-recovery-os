export class ApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

export async function apiFetch<T = unknown>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const headers = new Headers(options.headers);
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(path, {
    ...options,
    headers,
    credentials: "include",
    cache: "no-store",
  });

  if (!res.ok) {
    let code = "REQUEST_FAILED";
    let message = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail?.code) code = data.detail.code;
      if (data?.detail?.message) message = data.detail.message;
      else if (typeof data?.detail === "string") message = data.detail;
    } catch {
      // ignore non-json error body
    }
    throw new ApiError(res.status, code, message);
  }

  return (await res.json()) as T;
}

export interface Organization {
  id: string;
  name: string;
  legal_name: string | null;
  business_type: string | null;
  gstin: string | null;
  country: string;
  timezone: string;
  default_currency: string;
  fiscal_year_start_month: number;
  due_soon_window_days: number;
  allow_invoice_number_reuse: boolean;
  onboarding_completed: boolean;
  role: string;
}

export interface AuthMe {
  user: { id: string; email: string; display_name: string };
  active_organization: Organization | null;
  organizations: Organization[];
}
