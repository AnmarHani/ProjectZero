/** SPDX-License-Identifier: AGPL-3.0-only */

/** Requests of the browser and of the live server, over `fetch`. An upload that reports progress needs XMLHttpRequest. */

export type HttpProgress = { loaded: number; total?: number; progress?: number };

export type HttpConfig = {
  method?: string;
  url?: string;
  baseURL?: string;
  headers?: Record<string, string | undefined>;
  /** Added to the address. An empty value is left out, a list becomes `name[]=a&name[]=b`. */
  params?: unknown;
  data?: unknown;
  responseType?: "json" | "text" | "blob" | "arraybuffer";
  /** Sends cookies also to another origin. Without it, only to our own. */
  withCredentials?: boolean;
  /** Milliseconds until the whole answer has to be there. */
  timeout?: number;
  signal?: AbortSignal;
  /** Which answers are no error. `null` accepts all of them. */
  validateStatus?: ((status: number) => boolean) | null;
  /** 0 gives back a redirect instead of following it. Browsers hide where it leads. */
  maxRedirects?: 0;
  onUploadProgress?: (progress: HttpProgress) => void;
};

/* oxlint-disable-next-line @typescript-eslint/no-explicit-any -- the callers name the type of their answer */
export type HttpResponse<T = any> = {
  data: T;
  status: number;
  statusText: string;
  /** Names in small letters. */
  headers: Record<string, string>;
  config: HttpConfig;
};

export class HttpError extends Error {
  readonly status?: number;

  constructor(
    message: string,
    readonly code: "ERR_NETWORK" | "ERR_CANCELED" | "ECONNABORTED" | "ERR_BAD_REQUEST" | "ERR_BAD_RESPONSE",
    readonly config: HttpConfig,
    readonly response?: HttpResponse
  ) {
    super(message);
    this.name = "HttpError";
    this.status = response?.status;
  }
}

export const isHttpError = (error: unknown): error is HttpError => error instanceof HttpError;

const ABSOLUTE = /^([a-z][a-z\d+\-.]*:)?\/\//i;

const isPlain = (value: unknown): value is Record<string, unknown> =>
  Object.prototype.toString.call(value) === "[object Object]";

function pairs(name: string, value: unknown): [string, string][] {
  if (value === undefined || value === null) return [];
  if (value instanceof Date) return [[name, value.toISOString()]];
  if (Array.isArray(value))
    return value.flatMap((each, at) =>
      pairs(isPlain(each) || Array.isArray(each) ? `${name}[${at}]` : `${name}[]`, each)
    );
  if (isPlain(value)) return Object.entries(value).flatMap(([key, each]) => pairs(`${name}[${key}]`, each));
  return [[name, String(value as string | number | boolean)]];
}

/** The full address, with the parameters behind it. */
export function addressOf({ url = "", baseURL = "", params }: HttpConfig): string {
  const address = baseURL && !ABSOLUTE.test(url) ? `${baseURL.replace(/\/+$/, "")}/${url.replace(/^\/+/, "")}` : url;
  if (!params) return address;
  const query =
    params instanceof URLSearchParams
      ? params
      : new URLSearchParams(Object.entries(params).flatMap(([name, value]) => pairs(name, value)));
  const text = query.toString();
  if (!text) return address;
  const [path] = address.split("#", 1);
  return `${path}${path.includes("?") ? "&" : "?"}${text}`;
}

function bodyOf(method: string, data: unknown, headers: Headers): BodyInit | undefined {
  if (method === "GET" || method === "HEAD" || data === undefined || data === null) {
    headers.delete("Content-Type");
    return undefined;
  }
  if (data instanceof FormData) {
    // Only the browser knows the boundary between the parts.
    headers.delete("Content-Type");
    return data;
  }
  if (typeof data === "string" || data instanceof URLSearchParams) {
    if (!headers.has("Content-Type")) headers.set("Content-Type", "application/x-www-form-urlencoded");
    return data;
  }
  if (data instanceof Blob || data instanceof ArrayBuffer || ArrayBuffer.isView(data)) return data as BodyInit;
  if (!headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  return JSON.stringify(data);
}

function parsed(text: string): unknown {
  try {
    return JSON.parse(text);
  } catch {
    return text;
  }
}

async function readBody(answer: Response, type: HttpConfig["responseType"]): Promise<unknown> {
  if (type === "blob") return answer.blob();
  if (type === "arraybuffer") return answer.arrayBuffer();
  const text = await answer.text();
  return type === "text" ? text : parsed(text);
}

/** Like `fetch`, but tells how much of the body has left. */
function sendWithProgress(address: string, init: RequestInit, onProgress: (progress: HttpProgress) => void) {
  return new Promise<Response>((resolve, reject) => {
    const request = new XMLHttpRequest();
    const stop = () => request.abort();
    request.open(init.method ?? "GET", address);
    request.withCredentials = init.credentials === "include";
    request.responseType = "blob";
    new Headers(init.headers).forEach((value, name) => request.setRequestHeader(name, value));
    request.upload.addEventListener("progress", ({ loaded, total, lengthComputable }) =>
      onProgress(lengthComputable ? { loaded, total, progress: loaded / total } : { loaded })
    );
    request.addEventListener("load", () => {
      const headers = new Headers();
      for (const line of request.getAllResponseHeaders().trim().split(/\r?\n/)) {
        const colon = line.indexOf(":");
        if (colon > 0) headers.append(line.slice(0, colon), line.slice(colon + 1).trim());
      }
      // These answers must not have a body.
      const body = [204, 205, 304].includes(request.status) ? null : (request.response as Blob);
      resolve(new Response(body, { status: request.status, statusText: request.statusText, headers }));
    });
    request.addEventListener("error", () => reject(new TypeError("Network Error")));
    request.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")));
    request.addEventListener("loadend", () => init.signal?.removeEventListener("abort", stop));
    if (init.signal?.aborted) return reject(new DOMException("Aborted", "AbortError"));
    init.signal?.addEventListener("abort", stop);
    request.send(init.body as XMLHttpRequestBodyInit | undefined);
  });
}

export async function http(config: HttpConfig): Promise<HttpResponse> {
  const method = (config.method ?? "get").toUpperCase();
  const headers = new Headers({ Accept: "application/json, text/plain, */*" });
  for (const [name, value] of Object.entries(config.headers ?? {})) if (value !== undefined) headers.set(name, value);
  const body = bodyOf(method, config.data, headers);

  const stopped = new AbortController();
  const stop = () => stopped.abort();
  if (config.signal?.aborted) stop();
  config.signal?.addEventListener("abort", stop);
  let isLate = false;
  const timer = config.timeout
    ? setTimeout(() => {
        isLate = true;
        stop();
      }, config.timeout)
    : undefined;

  let response: HttpResponse;
  try {
    const init: RequestInit = {
      method,
      headers,
      body,
      credentials: config.withCredentials ? "include" : "same-origin",
      redirect: config.maxRedirects === 0 ? "manual" : "follow",
      signal: stopped.signal,
    };
    const answer = await (config.onUploadProgress
      ? sendWithProgress(addressOf(config), init, config.onUploadProgress)
      : fetch(addressOf(config), init));
    response = {
      data: await readBody(answer, config.responseType),
      status: answer.status,
      statusText: answer.statusText,
      headers: Object.fromEntries(answer.headers),
      config,
    };
  } catch {
    if (isLate) throw new HttpError(`timeout of ${config.timeout}ms exceeded`, "ECONNABORTED", config);
    if (stopped.signal.aborted) throw new HttpError("canceled", "ERR_CANCELED", config);
    throw new HttpError("Network Error", "ERR_NETWORK", config);
  } finally {
    clearTimeout(timer);
    config.signal?.removeEventListener("abort", stop);
  }

  const { validateStatus = (status: number) => status >= 200 && status < 300 } = config;
  if (validateStatus && !validateStatus(response.status)) {
    const code = response.status < 500 ? "ERR_BAD_REQUEST" : "ERR_BAD_RESPONSE";
    throw new HttpError(`Request failed with status code ${response.status}`, code, config, response);
  }
  return response;
}
