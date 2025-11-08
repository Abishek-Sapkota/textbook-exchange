import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { BookCover } from "../components/BookCover";
import { ListingFields } from "../components/ListingFields";
import { listingValues } from "../lib/listingValues";
import { listing, renderApp } from "./helpers";

const withPhoto = { ...listing, photo: "/media/listings/a.jpg" };

beforeEach(() => {
  URL.createObjectURL = vi.fn(() => "blob:new");
  URL.revokeObjectURL = vi.fn();
});

function editForm(initial = withPhoto) {
  const { container } = renderApp(
    <form>
      <ListingFields error={null} initial={initial} />
    </form>,
  );
  return () => listingValues(container.querySelector("form")!);
}

it("shows the photo when there is one and a drawn cover when there is not", () => {
  const { container, unmount } = renderApp(<BookCover listing={withPhoto} main />);
  expect(screen.getByRole("img")).toHaveAttribute("src", withPhoto.photo);
  expect(container.querySelector("svg")).toBeNull();
  unmount();
  renderApp(<BookCover listing={listing} main />);
  expect(screen.queryByRole("img")).toBeNull();
  expect(screen.getByRole("heading", { name: listing.book.title })).toBeInTheDocument();
});

it("keeps, replaces or removes the photo", async () => {
  const values = editForm();
  expect(values()).not.toHaveProperty("photo");

  await userEvent.click(screen.getByRole("checkbox", { name: "Remove the photo" }));
  expect(values()).toHaveProperty("photo", null);
  expect(screen.queryByRole("img")).toBeNull();

  const file = new File(["x"], "new.jpg", { type: "image/jpeg" });
  await userEvent.upload(screen.getByLabelText(/Replace the photo/), file);
  expect(values()).toHaveProperty("photo", file);
  expect(screen.getByRole("img", { name: "The photo you picked" })).toHaveAttribute("src", "blob:new");
});
