import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter } from "react-router";
import type { Conversation, Listing, Me, Message } from "../api/types";

export const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

export function renderApp(ui: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}

export const me: Me = { id: 2, display_name: "Sita", college: null, email: "sita@example.com" };

export const listing: Listing = {
  id: 7,
  seller: { id: 1, display_name: "Ram", college: null },
  book: { id: 3, title: "Data Structures", authors: "A. Author", edition: "", isbn13: null, courses: [] },
  condition: "good",
  price_npr: 450,
  description: "",
  photo: null,
  status: "active",
  created_at: "2026-12-01T00:00:00Z",
};

export const conversation: Conversation = { id: 5, listing, buyer: me, last_message: null };

export const message = (id: number, body = `message ${id}`): Message => ({
  id,
  sender: listing.seller,
  body,
  created_at: "2026-12-01T00:00:00Z",
});

export class FakeSocket {
  static OPEN = 1;
  static all: FakeSocket[] = [];
  readyState = 0;
  onopen: (() => void) | null = null;
  onclose: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  url: string;
  constructor(url: string) {
    this.url = url;
    FakeSocket.all.push(this);
  }
  send() {}
  close() {
    this.readyState = 3;
    this.onclose?.();
  }
  open() {
    this.readyState = 1;
    this.onopen?.();
  }
  receive(data: unknown) {
    this.onmessage?.({ data: JSON.stringify(data) });
  }
}
