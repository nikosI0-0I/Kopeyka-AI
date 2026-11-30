import { API_URL } from "./appConfig";

const KEY = "kopeyka.session";
let refreshPromise = null;
let generation = 0;
let workspaceUser = null;
export const setWorkspace = (id) => {
  workspaceUser = id;
};
export function getTokens() {
  try {
    return JSON.parse(localStorage.getItem(KEY));
  } catch {
    return null;
  }
}
export function saveTokens(tokens) {
  generation += 1;
  if (tokens) localStorage.setItem(KEY, JSON.stringify(tokens));
  else localStorage.removeItem(KEY);
  window.dispatchEvent(new Event("kopeyka-auth"));
}
export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}
async function responseData(response) {
  if (response.status === 204) return null;
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = Array.isArray(body.detail)
      ? body.detail.map((item) => item.msg).join(" ")
      : body.detail;
    throw new ApiError(
      detail || "The request could not be completed.",
      response.status,
    );
  }
  return body;
}
export async function publicRequest(path, body) {
  return responseData(
    await fetch(API_URL + path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  );
}
export function refreshTokens() {
  if (refreshPromise) return refreshPromise;
  const original = getTokens();
  const version = generation;
  if (!original?.refresh_token)
    return Promise.reject(new ApiError("Please sign in.", 401));
  refreshPromise = publicRequest("/auth/refresh", {
    refresh_token: original.refresh_token,
  })
    .then((tokens) => {
      if (version !== generation)
        throw new ApiError("Session changed. Please sign in again.", 401);
      saveTokens(tokens);
      return tokens;
    })
    .catch((error) => {
      if (version === generation && [400, 401, 403, 422].includes(error.status))
        saveTokens(null);
      throw error;
    })
    .finally(() => {
      refreshPromise = null;
    });
  return refreshPromise;
}
export async function api(path, options = {}, retry = true) {
  const tokens = getTokens();
  if (!tokens?.access_token) throw new ApiError("Please sign in.", 401);
  const form = options.body instanceof FormData;
  const headers = {
    ...(!form && options.body ? { "Content-Type": "application/json" } : {}),
    ...options.headers,
    Authorization: "Bearer " + tokens.access_token,
    ...(workspaceUser ? { "X-Workspace-User": String(workspaceUser) } : {}),
  };
  const response = await fetch(API_URL + path, {
    ...options,
    headers,
    body: options.body && !form ? JSON.stringify(options.body) : options.body,
  });
  if (response.status === 401 && retry) {
    // A concurrent request may already have rotated the access token.
    if (getTokens()?.access_token === tokens.access_token)
      await refreshTokens();
    return api(path, options, false);
  }
  if (response.status === 401) saveTokens(null);
  return responseData(response);
}
