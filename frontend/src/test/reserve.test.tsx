import { useQuery } from "@tanstack/react-query";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { BuyerActions } from "../pages/ListingDetail";
import { json, listing, me, renderApp } from "./helpers";

it("says someone else reserved it and refreshes the listing", async () => {
  document.cookie = "csrftoken=t";
  vi.stubGlobal("fetch", vi.fn(async () => json({ detail: "Not available." }, 409)));
  const load = vi.fn(async () => (load.mock.calls.length > 1 ? { ...listing, status: "reserved" as const } : listing));

  function Harness() {
    const { data } = useQuery({ queryKey: ["listing", listing.id], queryFn: load });
    return data ? <BuyerActions listing={data} me={me} /> : null;
  }
  renderApp(<Harness />);

  await userEvent.click(await screen.findByRole("button", { name: "Reserve this book" }));

  expect(await screen.findByRole("alert")).toHaveTextContent("Someone else just reserved this book.");
  await vi.waitFor(() => expect(screen.queryByRole("button", { name: "Reserve this book" })).toBeNull());
  expect(load).toHaveBeenCalledTimes(2);
});
