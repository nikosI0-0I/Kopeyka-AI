import { api, getTokens, saveTokens, setWorkspace } from "../api";
const response = (status, body) => ({
  status,
  ok: status >= 200 && status < 300,
  json: async () => body,
});
beforeEach(() => {
  localStorage.clear();
  setWorkspace(null);
  global.fetch = jest.fn();
  saveTokens({ access_token: "expired", refresh_token: "refresh" });
});
afterEach(() => {
  jest.restoreAllMocks();
});
test("401 rotates tokens and retries with the new Authorization header", async () => {
  fetch
    .mockResolvedValueOnce(response(401, {}))
    .mockResolvedValueOnce(
      response(200, {
        access_token: "new-access",
        refresh_token: "new-refresh",
      }),
    )
    .mockResolvedValueOnce(response(200, { id: 1 }));
  expect(await api("/users/me")).toEqual({ id: 1 });
  expect(fetch.mock.calls[1][0]).toBe("/api/auth/refresh");
  expect(fetch.mock.calls[2][1].headers.Authorization).toBe(
    "Bearer new-access",
  );
  expect(getTokens().refresh_token).toBe("new-refresh");
});
test("failed refresh clears expired credentials", async () => {
  fetch
    .mockResolvedValueOnce(response(401, {}))
    .mockResolvedValueOnce(response(401, { detail: "Expired session" }));
  await expect(api("/transactions")).rejects.toThrow("Expired session");
  expect(getTokens()).toBeNull();
});
test("refresh network errors preserve session for retry", async () => {
  fetch
    .mockResolvedValueOnce(response(401, {}))
    .mockRejectedValueOnce(new TypeError("Network unavailable"));
  await expect(api("/transactions")).rejects.toThrow("Network unavailable");
  expect(getTokens().refresh_token).toBe("refresh");
});
test("simultaneous 401 responses share one refresh", async () => {
  let refreshCalls = 0;
  fetch.mockImplementation(async (url, options) => {
    if (url.endsWith("/auth/refresh")) {
      refreshCalls++;
      return response(200, { access_token: "new", refresh_token: "next" });
    }
    return options.headers.Authorization === "Bearer expired"
      ? response(401, {})
      : response(200, []);
  });
  await Promise.all([api("/transactions"), api("/categories")]);
  expect(refreshCalls).toBe(1);
});
test("no refresh loop when the replacement access token is rejected", async () => {
  fetch
    .mockResolvedValueOnce(response(401, {}))
    .mockResolvedValueOnce(
      response(200, { access_token: "bad", refresh_token: "next" }),
    )
    .mockResolvedValueOnce(response(401, { detail: "Disabled account" }));
  await expect(api("/users/me")).rejects.toThrow("Disabled account");
  expect(fetch).toHaveBeenCalledTimes(3);
  expect(getTokens()).toBeNull();
});
