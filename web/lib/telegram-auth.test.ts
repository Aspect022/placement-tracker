import { describe, expect, it } from "vitest";
import { signTelegramPayload, verifyTelegramLogin } from "./telegram-auth";

// Fake token: only used to sign test payloads.
const TOKEN = "123456:TEST-TOKEN-not-real";
const NOW = 1_796_000_000;

const fields = {
  id: "424242",
  first_name: "Test",
  username: "test_student",
  auth_date: String(NOW - 60),
};

const signed = (f: Record<string, string>, token = TOKEN) => ({ ...f, hash: signTelegramPayload(f, token) });

describe("verifyTelegramLogin", () => {
  it("accepts a correctly signed, fresh payload", () => {
    const user = verifyTelegramLogin(signed(fields), TOKEN, NOW);
    expect(user).toMatchObject({ id: 424242, first_name: "Test", username: "test_student" });
  });

  it("rejects a tampered id", () => {
    const p = signed(fields);
    expect(verifyTelegramLogin({ ...p, id: "999" }, TOKEN, NOW)).toBeNull();
  });

  it("rejects a payload signed with another bot's token", () => {
    expect(verifyTelegramLogin(signed(fields, "999:OTHER"), TOKEN, NOW)).toBeNull();
  });

  it("rejects payloads older than 24 hours", () => {
    const old = { ...fields, auth_date: String(NOW - 25 * 3600) };
    expect(verifyTelegramLogin(signed(old), TOKEN, NOW)).toBeNull();
  });

  it("rejects a missing or malformed hash", () => {
    expect(verifyTelegramLogin(fields, TOKEN, NOW)).toBeNull();
    expect(verifyTelegramLogin({ ...fields, hash: "zz" }, TOKEN, NOW)).toBeNull();
  });

  it("ignores unknown extra query parameters", () => {
    const p = { ...signed(fields), next: "/feed" };
    expect(verifyTelegramLogin(p, TOKEN, NOW)?.id).toBe(424242);
  });

  it("rejects when no bot token is configured", () => {
    expect(verifyTelegramLogin(signed(fields), "", NOW)).toBeNull();
  });
});
