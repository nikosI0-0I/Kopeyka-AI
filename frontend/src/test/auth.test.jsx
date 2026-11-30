import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import AuthPage from "../pages/AuthPage";
import { AuthProvider, PrivateRoute } from "../auth";
import {
  api,
  getTokens,
  publicRequest,
  saveTokens,
  setWorkspace,
} from "../api";
jest.mock("../api", () => ({
  api: jest.fn(),
  getTokens: jest.fn(),
  publicRequest: jest.fn(),
  saveTokens: jest.fn(),
  setWorkspace: jest.fn(),
}));
const profile = {
  id: 1,
  email: "alex@example.com",
  full_name: "Alex Morgan",
  role: "user",
};
function mount(path = "/login") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<AuthPage />} />
          <Route path="/register" element={<AuthPage register />} />
          <Route element={<PrivateRoute />}>
            <Route path="/dashboard" element={<h1>Private dashboard</h1>} />
          </Route>
          <Route element={<PrivateRoute admin />}>
            <Route path="/admin" element={<h1>Admin controls</h1>} />
          </Route>
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  );
}
beforeEach(() => {
  jest.clearAllMocks();
  getTokens.mockReturnValue(null);
  api.mockResolvedValue(profile);
  publicRequest.mockResolvedValue({
    access_token: "access",
    refresh_token: "refresh",
  });
});
test("unauthenticated visitors are redirected from protected pages", async () => {
  mount("/dashboard");
  expect(
    await screen.findByRole("heading", { name: "Welcome back." }),
  ).toBeInTheDocument();
  expect(screen.queryByText("Private dashboard")).not.toBeInTheDocument();
});
test("login validates email before making requests", async () => {
  mount();
  const user = userEvent.setup();
  await user.type(screen.getByLabelText("Email address"), "bad-email");
  await user.type(screen.getByLabelText("Password"), "secret");
  await user.click(screen.getByRole("button", { name: "Sign in" }));
  expect(screen.getByRole("alert")).toHaveTextContent("valid email");
  expect(publicRequest).not.toHaveBeenCalled();
});
test("successful login stores session and opens dashboard", async () => {
  mount();
  const user = userEvent.setup();
  await user.type(screen.getByLabelText("Email address"), profile.email);
  await user.type(screen.getByLabelText("Password"), "correct-password");
  await user.click(screen.getByRole("button", { name: "Sign in" }));
  expect(await screen.findByText("Private dashboard")).toBeInTheDocument();
  expect(publicRequest).toHaveBeenCalledWith("/auth/login", {
    email: profile.email,
    password: "correct-password",
  });
  expect(saveTokens).toHaveBeenCalled();
  expect(setWorkspace).toHaveBeenCalledWith(1);
});
test("login displays API failures accessibly", async () => {
  publicRequest.mockRejectedValue(new Error("Invalid credentials"));
  mount();
  const user = userEvent.setup();
  await user.type(screen.getByLabelText("Email address"), profile.email);
  await user.type(screen.getByLabelText("Password"), "wrong-password");
  await user.click(screen.getByRole("button", { name: "Sign in" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Invalid credentials",
  );
});
test("registration rejects mismatched passwords", async () => {
  mount("/register");
  const user = userEvent.setup();
  await user.type(screen.getByLabelText("Full name"), profile.full_name);
  await user.type(screen.getByLabelText("Email address"), profile.email);
  await user.type(
    screen.getByLabelText("Password", { exact: true }),
    "correct-password",
  );
  await user.type(
    screen.getByLabelText("Confirm password"),
    "different-password",
  );
  await user.click(screen.getByRole("button", { name: "Create account" }));
  expect(screen.getByRole("alert")).toHaveTextContent("do not match");
  expect(publicRequest).not.toHaveBeenCalled();
});
test("registration sends validated profile then signs in", async () => {
  mount("/register");
  const user = userEvent.setup();
  await user.type(screen.getByLabelText("Full name"), profile.full_name);
  await user.type(screen.getByLabelText("Email address"), profile.email);
  await user.type(
    screen.getByLabelText("Password", { exact: true }),
    "correct-password",
  );
  await user.type(
    screen.getByLabelText("Confirm password"),
    "correct-password",
  );
  await user.click(screen.getByRole("button", { name: "Create account" }));
  expect(await screen.findByText("Private dashboard")).toBeInTheDocument();
  expect(publicRequest).toHaveBeenNthCalledWith(1, "/auth/register", {
    email: profile.email,
    full_name: profile.full_name,
    password: "correct-password",
  });
});
test("ordinary users cannot access the admin page", async () => {
  getTokens.mockReturnValue({ access_token: "access" });
  mount("/admin");
  expect(await screen.findByText("Private dashboard")).toBeInTheDocument();
  expect(screen.queryByText("Admin controls")).not.toBeInTheDocument();
});
test("administrators can access their protected page", async () => {
  getTokens.mockReturnValue({ access_token: "access" });
  api.mockResolvedValue({ ...profile, role: "admin" });
  mount("/admin");
  await waitFor(() =>
    expect(screen.getByText("Admin controls")).toBeInTheDocument(),
  );
});
