import type { Book } from "../api/types";

export const bookByline = (book: Book) =>
  [book.authors, book.edition && `${book.edition} edition`].filter(Boolean).join(" · ");
