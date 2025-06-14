import { act, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { Thread } from "../pages/Chat";
import { conversation, FakeSocket, json, me, message, renderApp } from "./helpers";

beforeEach(() => {
  FakeSocket.all = [];
  vi.stubGlobal("WebSocket", FakeSocket);
});

const page = (ids: number[], next: string | null = null) =>
  json({ count: ids.length, next, previous: null, results: ids.map((id) => message(id)) });

const rendered = () =>
  within(screen.getByRole("log"))
    .getAllByText(/^message \d+$/)
    .map((node) => node.textContent);

it("shows each message once across history, socket and reconnect", async () => {
  let history = [() => page([2, 1])];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      const number = Number(new URL(url, "http://localhost").searchParams.get("page"));
      return history[number - 1]!();
    }),
  );
  renderApp(<Thread conversation={conversation} me={me} />);
  await screen.findByText("message 2");

  vi.useFakeTimers();
  try {
    await act(async () => {
      FakeSocket.all[0]!.open();
      FakeSocket.all[0]!.receive(message(2));
    });
    expect(rendered()).toEqual(["message 1", "message 2"]);

    // While disconnected, two pages' worth arrived.
    history = [() => page([5, 4], "?page=2"), () => page([3, 2], "?page=3")];
    await act(async () => {
      FakeSocket.all[0]!.close();
      await vi.advanceTimersByTimeAsync(1000);
    });
    expect(FakeSocket.all).toHaveLength(2);
    await act(async () => {
      FakeSocket.all[1]!.open();
      FakeSocket.all[1]!.receive(message(5));
    });
    await act(() => vi.advanceTimersByTimeAsync(0));
    expect(rendered()).toEqual([1, 2, 3, 4, 5].map((id) => `message ${id}`));
  } finally {
    vi.useRealTimers();
  }
});

it("keeps the text of a message the server refused", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => page([])));
  renderApp(<Thread conversation={conversation} me={me} />);
  act(() => FakeSocket.all[0]!.open());

  const box = screen.getByRole("textbox", { name: "Your message" });
  await userEvent.type(box, "Is it still available?{Enter}");
  expect(box).toHaveValue("");
  act(() => FakeSocket.all[0]!.receive({ error: "Too many messages." }));

  expect(screen.getByRole("alert")).toHaveTextContent("Too many messages.");
  expect(box).toHaveValue("Is it still available?");
});

it("shows HTML in a message as text", async () => {
  const body = '<img src=x onerror="alert(1)"><b>bold</b>';
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => json({ count: 1, next: null, previous: null, results: [message(1, body)] })),
  );
  const { container } = renderApp(<Thread conversation={conversation} me={me} />);

  expect(await screen.findByText(body)).toBeInTheDocument();
  expect(container.querySelector("img, b")).toBeNull();
});
