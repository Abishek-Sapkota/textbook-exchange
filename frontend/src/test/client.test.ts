import { describe, expect, it, vi } from "vitest";
import { api, ApiError, parseError } from "../api/client";
import { json } from "./helpers";

const stubFetch = (...responses: (() => Response)[]) => {
  const fetch = vi.fn<typeof globalThis.fetch>();
  for (const response of responses) fetch.mockImplementationOnce(async () => response());
  vi.stubGlobal("fetch", fetch);
  return fetch;
};
const headers = (init?: RequestInit) => init?.headers as Record<string, string>;

describe("errors", () => {
  it("separates field messages from form messages", () => {
    const error = parseError(400, { email: ["Already taken."], non_field_errors: ["Try again."] });
    expect(error.fields).toEqual({ email: "Already taken." });
    expect(error.message).toBe("Try again.");
    expect(parseError(403, { detail: "Not allowed." }).message).toBe("Not allowed.");
    expect(parseError(400, ["Bad."]).message).toBe("Bad.");
  });

  it("copes with a non-JSON server error", async () => {
    stubFetch(() => new Response("<h1>boom</h1>", { status: 500 }));
    await expect(api.get("/colleges/")).rejects.toMatchObject({
      status: 500,
      message: "Something broke on our side. Try again in a minute.",
    });
  });

  it("reports a network failure", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("offline")));
    await expect(api.get("/colleges/")).rejects.toBeInstanceOf(ApiError);
  });
});

it("sends JSON, or a form when there is a file", async () => {
  document.cookie = "csrftoken=t";
  const fetch = stubFetch(
    () => json({}),
    () => json({}),
  );
  await api.patch("/listings/1/", { photo: null });
  expect(fetch.mock.calls[0]?.[1]?.body).toBe('{"photo":null}');

  const photo = new File(["x"], "a.jpg", { type: "image/jpeg" });
  await api.post("/listings/", { price_npr: 300, photo });
  const init = fetch.mock.calls[1]?.[1];
  expect(headers(init)["Content-Type"]).toBeUndefined();
  expect(Object.fromEntries(init?.body as FormData)).toEqual({ price_npr: "300", photo });
});

describe("CSRF", () => {
  it("fetches the cookie before the first write", async () => {
    const fetch = stubFetch(
      () => {
        document.cookie = "csrftoken=first";
        return new Response(null, { status: 204 });
      },
      () => new Response(null, { status: 204 }),
    );
    await api.post("/auth/logout/");
    expect(fetch.mock.calls[0]?.[0]).toBe("/api/auth/csrf/");
    expect(headers(fetch.mock.calls[1]?.[1])["X-CSRFToken"]).toBe("first");
  });

  it("reads the cookie again on each write, since login rotates it", async () => {
    const fetch = stubFetch(
      () => json({}),
      () => json({}),
    );
    document.cookie = "csrftoken=before";
    await api.post("/auth/login/", {});
    document.cookie = "csrftoken=after";
    await api.post("/wanted/", {});
    expect(fetch.mock.calls.map(([, init]) => headers(init)["X-CSRFToken"])).toEqual(["before", "after"]);
  });

  it("sends no token on reads", async () => {
    document.cookie = "csrftoken=secret";
    const fetch = stubFetch(() => json([]));
    await api.get("/colleges/");
    expect(headers(fetch.mock.calls[0]?.[1])["X-CSRFToken"]).toBeUndefined();
  });
});
