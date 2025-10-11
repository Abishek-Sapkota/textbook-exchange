import { describe, expect, it } from "vitest";
import { mergeMessages, reconnectDelay } from "../lib/chat";
import { coverArt } from "../lib/coverArt";
import { formatCountdown, formatPrice } from "../lib/format";
import { safeNext } from "../lib/safeNext";
import { listing, message } from "./helpers";

describe("formatPrice", () => {
  it.each([
    [0, "Rs. 0"],
    [950, "Rs. 950"],
    [1500, "Rs. 1,500"],
    [125000, "Rs. 1,25,000"],
    [12500000, "Rs. 1,25,00,000"],
  ])("formats %i", (value, expected) => expect(formatPrice(value)).toBe(expected));
});

it("formats a countdown and never goes negative", () => {
  expect(formatCountdown(3_723_000)).toBe("1h 02m 03s");
  expect(formatCountdown(-5)).toBe("0h 00m 00s");
});

it("merges messages by id, oldest first", () => {
  const merged = mergeMessages([message(2), message(1)], [message(3), message(2)]);
  expect(merged.map((m) => m.id)).toEqual([1, 2, 3]);
});

it("backs off up to 30 seconds", () => {
  expect([0, 1, 2, 10].map(reconnectDelay)).toEqual([1000, 2000, 4000, 30000]);
});

describe("safeNext", () => {
  it("keeps a path on this site", () => {
    expect(safeNext("/listings/4?x=1")).toBe("/listings/4?x=1");
  });
  it.each([null, "", "https://evil.example", "//evil.example", "/\\evil.example", "/\t/evil.example", "javascript:alert(1)"])(
    "rejects %j",
    (next) => expect(safeNext(next)).toBe("/"),
  );
});

it("picks a cover drawing from the title, then the courses, then a plain book", () => {
  const art = (title: string, course?: string) =>
    coverArt({
      ...listing.book,
      title,
      courses: course ? [{ id: 1, program: "BCA", semester: 1, name: course }] : [],
    });
  const plain = art("Muna Madan");
  expect(art("Engineering Physics", "Business Statistics")).toBe(art("Physics"));
  expect(art("A First Course", "Business Statistics")).toBe(art("Statistics"));
  expect(new Set([plain, art("Physics"), art("Statistics")]).size).toBe(3);
});
