import { fireEvent, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { Browse } from "../pages/Browse";
import { json, renderApp } from "./helpers";

it("sends the filters to the API and keeps focus in the search box", async () => {
  const fetch = vi.fn(async (url: string) => {
    if (url.startsWith("/api/courses/")) return json([{ id: 1, program: "BSc CSIT", semester: 3, name: "DSA" }]);
    if (url.startsWith("/api/colleges/")) return json([]);
    return json({ count: 0, next: null, previous: null, results: [] });
  });
  vi.stubGlobal("fetch", fetch);
  renderApp(<Browse />);

  await screen.findByRole("option", { name: "BSc CSIT" });
  await userEvent.selectOptions(screen.getByRole("combobox", { name: "Program" }), "BSc CSIT");
  const search = screen.getByRole("searchbox");
  await userEvent.type(search, "algorithms{Enter}");

  await vi.waitFor(() =>
    expect(fetch).toHaveBeenCalledWith("/api/listings/?search=algorithms&program=BSc+CSIT&page=1", expect.anything()),
  );
  expect(search).toHaveFocus();
  expect(search).toHaveValue("algorithms");

  await userEvent.selectOptions(screen.getByRole("combobox", { name: "Sort" }), "Cheapest");
  await vi.waitFor(() =>
    expect(fetch).toHaveBeenCalledWith(
      "/api/listings/?search=algorithms&program=BSc+CSIT&sort=price&page=1",
      expect.anything(),
    ),
  );

  await userEvent.click(screen.getByRole("button", { name: "Clear all filters" }));
  expect(search).toHaveValue("");
});

it("opens the condition and price panel when needed and leaves it open", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) =>
      json(url.startsWith("/api/listings/") ? { count: 0, next: null, previous: null, results: [] } : []),
    ),
  );
  const { container } = renderApp(<Browse />);
  const panel = container.querySelector("details")!;

  fireEvent.invalid(container.querySelector("[name=min_price]")!);
  expect(panel.open).toBe(true);

  const condition = screen.getByRole("combobox", { name: "Condition" });
  await userEvent.selectOptions(condition, "Good");
  await userEvent.selectOptions(condition, "Any condition");
  expect(panel.open).toBe(true);
});
