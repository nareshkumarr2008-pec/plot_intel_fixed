import { describe, it, expect, vi, afterEach } from "vitest";
import { errorText, getJSON, userText, UNAVAILABLE } from "./api.js";

afterEach(() => vi.unstubAllGlobals());

describe("messages never show a server address", () => {
  it("replaces a message that names one of our servers", () => {
    expect(UNAVAILABLE).toBe("This service isn't available right now. Try again in a minute.");
    for (const text of [
      "The document service is not running (http://127.0.0.1:8001)",
      "The document fetcher at http://localhost:8001 is not reachable",
      "connect to fetcher:8001 refused",
      "10.0.3.7 did not answer",
    ])
      expect(userText(text)).toBe(UNAVAILABLE);
  });

  it("keeps ordinary messages, government site names and times", () => {
    for (const text of [
      "The government portal took too long to respond (request timed out). Click Refresh or try again.",
      "Read the patta on eservices.tn.gov.in.",
      "Invalid search id.",
      "Try again after 10:30.",
    ])
      expect(userText(text)).toBe(text);
  });

  it("gives a plain line when the server sends no detail", () => {
    expect(errorText(undefined, 503)).toBe(UNAVAILABLE);
    expect(errorText(undefined, 404)).toBe("Something went wrong. Try again in a minute.");
    expect(errorText("The document fetcher at http://127.0.0.1:8001 is not reachable", 503)).toBe(UNAVAILABLE);
  });

  it("does not put the address it asked in a GET error", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => ({ ok: false, status: 502, json: async () => ({}) })));
    await expect(getJSON("http://127.0.0.1:8000/api/find")).rejects.toThrow(UNAVAILABLE);
  });
});
