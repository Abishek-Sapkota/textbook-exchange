import type { Condition, Listing, Reservation } from "../api/types";

const rupees = new Intl.NumberFormat("en-IN");

export const formatPrice = (npr: number) => `Rs. ${rupees.format(npr)}`;

const relative = new Intl.RelativeTimeFormat("en", { numeric: "auto" });
const UNITS: [Intl.RelativeTimeFormatUnit, number][] = [
  ["year", 31_536_000],
  ["month", 2_592_000],
  ["week", 604_800],
  ["day", 86_400],
  ["hour", 3600],
  ["minute", 60],
];

export function formatAge(iso: string, now = Date.now()): string {
  const seconds = (now - new Date(iso).getTime()) / 1000;
  for (const [unit, size] of UNITS) {
    if (seconds >= size) return relative.format(-Math.floor(seconds / size), unit);
  }
  return "just now";
}

export const formatTime = (iso: string) =>
  new Date(iso).toLocaleString("en-GB", {
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
  });

export function formatCountdown(milliseconds: number): string {
  const total = Math.max(0, Math.floor(milliseconds / 1000));
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const seconds = total % 60;
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${hours}h ${pad(minutes)}m ${pad(seconds)}s`;
}

export const CONDITION_LABELS: Record<Condition, string> = {
  new: "Like new",
  good: "Good",
  fair: "Fair",
  worn: "Well worn",
};

export const LISTING_STATUS: Record<Listing["status"], string> = {
  active: "For sale",
  reserved: "Reserved",
  sold: "Sold",
  withdrawn: "Withdrawn",
};

export const RESERVATION_STATUS: Record<Reservation["status"], string> = {
  held: "On hold",
  completed: "Sold",
  cancelled: "Cancelled",
  expired: "Expired",
};
