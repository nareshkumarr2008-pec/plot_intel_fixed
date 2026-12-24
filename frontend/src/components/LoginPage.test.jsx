import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor, fireEvent } from "@testing-library/react";

const calls = [];
let statusResp = { configured: true, logged_in: false, has_env_creds: true, mobile_hint: "90••••••50" };
let fetcherReachable = true;
vi.mock("../lib/api.js", () => ({
  enc: encodeURIComponent,
  getJSON: vi.fn(),
  api: vi.fn(async (path, body) => {
    calls.push([path, body]);
    if (path === "/api/docs/status") return { reachable: fetcherReachable };
    if (path === "/api/docs/tngis/status") return statusResp;
    if (path === "/api/docs/tngis/login") {
      return { status: "captcha", captcha_image_base64: "ZmFrZQ==" };
    }
    if (path === "/api/docs/tngis/submit-login") {
      statusResp = { configured: true, logged_in: true, has_env_creds: true, mobile_hint: "98••••••10" };
      return { status: "logged_in" };
    }
    if (path === "/api/docs/tngis/logout") {
      statusResp = { configured: true, logged_in: false, has_env_creds: true, mobile_hint: "90••••••50" };
      return { status: "logged_out" };
    }
    if (path === "/api/docs/tngis/register/start") {
      return { status: "captcha", step: 1, captcha_image_base64: "data:image/png;base64,ZmFrZQ==" };
    }
    if (path === "/api/docs/tngis/register/step1") {
      return { status: "step2" };
    }
    if (path === "/api/docs/tngis/register/step2") {
      return { status: "step3" };
    }
    if (path === "/api/docs/tngis/register/send-otp") {
      return { status: "otp_sent", message: "Enter OTP sent to 9876543210" };
    }
    if (path === "/api/docs/tngis/register/verify-otp") {
      return { status: "verified" };
    }
    if (path === "/api/docs/tngis/register/complete") {
      return { status: "registered", mobile: body.mobile };
    }
    throw new Error("unexpected " + path);
  }),
}));

const { useStore } = await import("../store/useStore.js");
const { default: LoginPage } = await import("./LoginPage.jsx");

describe("<LoginPage>", () => {
  beforeEach(() => {
    calls.length = 0;
    fetcherReachable = true;
    statusResp = { configured: true, logged_in: false, has_env_creds: true, mobile_hint: "90••••••50" };
    useStore.setState({ tngis: { configured: true, loggedIn: false } });
  });

  it("shows a retry state when the document service is unavailable", async () => {
    fetcherReachable = false;
    render(<LoginPage />);

    await waitFor(() => expect(document.getElementById("loginServiceUnavailable")).toBeTruthy());
    expect(document.getElementById("tngisAuthPanel")).toBeNull();

    fetcherReachable = true;
    fireEvent.click(document.getElementById("loginRetryService"));
    await waitFor(() => expect(document.getElementById("tngisAuthPanel")).toBeTruthy());
  });

  it("shows Existing User and New User immediately without auto-skipping, completes captcha login, and allows logout", async () => {
    render(<LoginPage />);

    await waitFor(() => expect(document.getElementById("tngisAuthPanel")).toBeTruthy());
    expect(document.getElementById("gModeExisting")).toBeTruthy();
    expect(document.getElementById("gModeNew")).toBeTruthy();
    expect(document.getElementById("gUseEnv")).toBeNull();

    fireEvent.change(document.getElementById("gMob"), { target: { value: "9876543210" } });
    fireEvent.change(document.getElementById("gPwd"), { target: { value: "secret123" } });
    fireEvent.click(document.getElementById("gCredsGo"));

    await waitFor(() => expect(screen.getByLabelText(/GI Viewer captcha/i)).toBeTruthy());
    expect(calls.find((c) => c[0] === "/api/docs/tngis/login")?.[1]).toEqual({
      mobile: "9876543210",
      password: "secret123",
    });

    fireEvent.change(screen.getByLabelText(/GI Viewer captcha/i), { target: { value: "ab12" } });
    fireEvent.click(screen.getByRole("button", { name: "Log in" }));

    await waitFor(() => expect(document.getElementById("loginSignedInBox")).toBeTruthy());
    expect(useStore.getState().tngis.loggedIn).toBe(true);

    fireEvent.click(document.getElementById("loginSwitchBtn"));
    await waitFor(() => expect(document.getElementById("tngisAuthPanel")).toBeTruthy());
    expect(useStore.getState().tngis.loggedIn).toBe(false);
  });

  it("creates a New User account in-app across Steps 1-3 + OTP and signs in with the new credentials", async () => {
    render(<LoginPage />);
    await waitFor(() => expect(document.getElementById("gModeNew")).toBeTruthy());

    fireEvent.click(document.getElementById("gModeNew"));
    await waitFor(() => expect(document.getElementById("regCaptchaImg")).toBeTruthy());

    // Step 1
    fireEvent.change(document.getElementById("regTitle"), { target: { value: "Mr" } });
    fireEvent.change(document.getElementById("regFullName"), { target: { value: "Arun Kumar" } });
    fireEvent.change(document.getElementById("regDob"), { target: { value: "1992-05-10" } });
    fireEvent.change(document.getElementById("regGuardian"), { target: { value: "Kumar" } });
    fireEvent.change(document.getElementById("regCapInput"), { target: { value: "pDryRW" } });
    fireEvent.click(document.getElementById("regStep1Go"));

    // Step 2
    await waitFor(() => expect(document.getElementById("regPlot")).toBeTruthy());
    fireEvent.change(document.getElementById("regPlot"), { target: { value: "12" } });
    fireEvent.change(document.getElementById("regBuilding"), { target: { value: "First St" } });
    fireEvent.change(document.getElementById("regAddr1"), { target: { value: "Sirumathur" } });
    fireEvent.click(document.getElementById("regStep2Go"));

    // Step 3 + OTP
    await waitFor(() => expect(document.getElementById("regMob")).toBeTruthy());
    fireEvent.change(document.getElementById("regMob"), { target: { value: "9876543210" } });
    fireEvent.click(document.getElementById("regSendOtp"));

    await waitFor(() => expect(document.getElementById("regOtp")).toBeTruthy());
    fireEvent.change(document.getElementById("regOtp"), { target: { value: "123456" } });
    fireEvent.click(document.getElementById("regVerifyOtp"));

    await waitFor(() => expect(document.getElementById("regMobVerified")).toBeTruthy());
    fireEvent.change(document.getElementById("regEmail"), { target: { value: "arun@example.com" } });
    fireEvent.change(document.getElementById("regEmail2"), { target: { value: "arun@example.com" } });
    fireEvent.change(document.getElementById("regPwd"), { target: { value: "Password@1" } });
    fireEvent.change(document.getElementById("regPwd2"), { target: { value: "Password@1" } });
    fireEvent.click(document.getElementById("regCompleteBtn"));

    await waitFor(() => expect(document.getElementById("regSuccessBox")).toBeTruthy());
    fireEvent.click(document.getElementById("regSignInNow"));

    await waitFor(() =>
      expect(calls.find((c) => c[0] === "/api/docs/tngis/login")?.[1]).toEqual({
        mobile: "9876543210",
        password: "Password@1",
      }),
    );
  });
});
