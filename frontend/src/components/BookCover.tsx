import type { Listing } from "../api/types";
import { coverArt, coverColour } from "../lib/coverArt";
import { formatPrice } from "../lib/format";

interface Props {
  listing: Listing;
  /** On the book's own page: a drawn cover holds the h1, and a photo is described. */
  main?: boolean;
}

/** The seller's photo, or a printed jacket drawn in its place, with a price sticker. */
export function BookCover({ listing, main = false }: Props) {
  const { book, photo, price_npr } = listing;
  const sticker = <p className="sticker">{formatPrice(price_npr)}</p>;

  if (photo) {
    return (
      <div className="cover photo">
        <img src={photo} alt={main ? `The seller's copy of ${book.title}` : ""} loading={main ? "eager" : "lazy"} />
        {sticker}
      </div>
    );
  }
  return (
    <div className={`cover jacket-${coverColour(book)}`}>
      {main ? (
        <h1 className="cover-title">{book.title}</h1>
      ) : (
        // The title is repeated next to the cover.
        <span className="cover-title" aria-hidden="true">
          {book.title}
        </span>
      )}
      <svg viewBox="0 0 100 100" aria-hidden="true">
        <path d={coverArt(book)} />
      </svg>
      {sticker}
    </div>
  );
}
