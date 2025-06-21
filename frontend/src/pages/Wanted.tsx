import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link } from "react-router";
import { api, query } from "../api/client";
import { PRIVATE } from "../api/queries";
import type { Book, Page, Wanted as WantedItem } from "../api/types";
import { BookPicker } from "../components/BookPicker";
import { Empty, ErrorState, fieldError, FormError, Loading, Pager, TextField } from "../components/ui";
import { bookByline } from "../lib/byline";
import { formatPrice } from "../lib/format";
import { useTitle } from "../lib/hooks";

export function Wanted() {
  useTitle("Wanted books");
  const client = useQueryClient();
  const [book, setBook] = useState<Book | null>(null);
  const [page, setPage] = useState(1);
  const list = useQuery({
    queryKey: [PRIVATE, "wanted", page],
    queryFn: () => api.get<Page<WantedItem>>(`/wanted/${query({ page })}`),
    placeholderData: keepPreviousData,
  });
  const refresh = () => client.invalidateQueries({ queryKey: [PRIVATE, "wanted"] });
  const add = useMutation({
    mutationFn: (body: object) => api.post<WantedItem>("/wanted/", body),
    onSuccess: () => {
      setBook(null);
      return refresh();
    },
  });
  const remove = useMutation({
    mutationFn: (id: number) => api.delete(`/wanted/${id}/`),
    onSuccess: () => {
      // Removing the only entry on a later page would leave that page missing.
      if (page > 1 && list.data?.results.length === 1) setPage(page - 1);
      return refresh();
    },
  });

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const price = String(new FormData(event.currentTarget).get("max_price_npr"));
    if (book) add.mutate({ book_id: book.id, max_price_npr: price ? Number(price) : null });
  }

  function pick(picked: Book | null) {
    add.reset();
    setBook(picked);
  }

  return (
    <div className="narrow">
      <h1>Wanted books</h1>
      <p>Tell us what you need. You'll get a notification when another student lists it.</p>
      <BookPicker book={book} onPick={pick} />
      {book && (
        <form onSubmit={submit} className="stack">
          <FormError error={add.error} fields={["max_price_npr"]} />
          <TextField label="Most you'd pay, Rs. (optional)" name="max_price_npr" type="number" min={0} error={fieldError(add.error, "max_price_npr")} />
          <button className="button" disabled={add.isPending}>
            Add to my list
          </button>
        </form>
      )}
      <h2>Your list</h2>
      <FormError error={remove.error} />
      {list.isPending && <Loading label="Loading your list" />}
      {list.isError && <ErrorState error={list.error} retry={() => void list.refetch()} />}
      {list.data?.count === 0 && <Empty>Nothing here yet. Find a book above to add it.</Empty>}
      {list.data && (
        <>
          <ul className="cards">
            {list.data.results.map((wanted) => (
              <li key={wanted.id}>
                <h3>
                  <Link to={`/?search=${encodeURIComponent(wanted.book.title)}`}>{wanted.book.title}</Link>
                </h3>
                <p className="muted">{bookByline(wanted.book)}</p>
                <p>{wanted.max_price_npr === null ? "Any price" : `Up to ${formatPrice(wanted.max_price_npr)}`}</p>
                <button
                  type="button"
                  className="button secondary"
                  aria-label={`Remove ${wanted.book.title}`}
                  disabled={remove.isPending}
                  onClick={() => remove.mutate(wanted.id)}
                >
                  Remove
                </button>
              </li>
            ))}
          </ul>
          <Pager data={list.data} page={page} onPage={setPage} />
        </>
      )}
    </div>
  );
}
