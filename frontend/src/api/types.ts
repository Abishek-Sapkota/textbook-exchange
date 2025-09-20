export interface College {
  id: number;
  name: string;
  city: string;
}

export interface Course {
  id: number;
  program: string;
  semester: number;
  name: string;
}

export interface User {
  id: number;
  display_name: string;
  college: College | null;
}

export interface Me extends User {
  email: string;
}

export interface Book {
  id: number;
  title: string;
  authors: string;
  edition: string;
  isbn13: string | null;
  courses: Course[];
}

export const CONDITIONS = ["new", "good", "fair", "worn"] as const;
export type Condition = (typeof CONDITIONS)[number];

export interface Listing {
  id: number;
  seller: User;
  book: Book;
  condition: Condition;
  price_npr: number;
  description: string;
  photo: string | null;
  status: "active" | "reserved" | "sold" | "withdrawn";
  created_at: string;
}

export interface Reservation {
  id: number;
  listing: Listing;
  buyer: User;
  status: "held" | "completed" | "cancelled" | "expired";
  expires_at: string;
  created_at: string;
}

export interface Wanted {
  id: number;
  book: Book;
  max_price_npr: number | null;
  created_at: string;
}

export interface Message {
  id: number;
  sender: User;
  body: string;
  created_at: string;
}

export interface Conversation {
  id: number;
  listing: Listing;
  buyer: User;
  last_message: Message | null;
}

export interface Notification {
  id: number;
  kind: "wanted_match" | "reserved" | "cancelled" | "expired" | "completed";
  listing: Listing;
  read_at: string | null;
  created_at: string;
}

export interface Page<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}
