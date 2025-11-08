import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router";
import { api } from "../api/client";
import { PRIVATE } from "../api/queries";
import type { Book, Listing } from "../api/types";
import { BookPicker } from "../components/BookPicker";
import { ListingFields } from "../components/ListingFields";
import { FormError } from "../components/ui";
import { useTitle } from "../lib/hooks";
import { listingValues } from "../lib/listingValues";

export function Sell() {
  useTitle("Sell a book");
  const [book, setBook] = useState<Book | null>(null);
  const navigate = useNavigate();
  const client = useQueryClient();
  const create = useMutation({
    mutationFn: (body: object) => api.post<Listing>("/listings/", body),
    onSuccess: (listing) => {
      void client.invalidateQueries({ queryKey: ["listings"] });
      void client.invalidateQueries({ queryKey: [PRIVATE] });
      return navigate(`/listings/${listing.id}`);
    },
  });

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (book) create.mutate({ book_id: book.id, ...listingValues(event.currentTarget) });
  }

  return (
    <div className="narrow">
      <h1>Sell a book</h1>
      <h2>1. Which book?</h2>
      <BookPicker book={book} onPick={setBook} />
      {book && (
        <form onSubmit={submit} className="stack">
          <h2>2. Your copy</h2>
          <FormError error={create.error} fields={["condition", "price_npr", "description", "photo"]} />
          <ListingFields error={create.error} />
          <button className="button" disabled={create.isPending}>
            List for sale
          </button>
        </form>
      )}
    </div>
  );
}
