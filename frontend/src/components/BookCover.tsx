import type { Book } from "../api/types";

/** A cloth-bound cover set in type, standing in for a photo. Decorative: the text is repeated nearby. */
export function BookCover({ book }: { book: Book }) {
  return (
    <div className={`cover cloth-${book.id % 5}`} aria-hidden="true">
      <span className="cover-title">{book.title}</span>
      <span className="cover-author">{book.authors}</span>
    </div>
  );
}
