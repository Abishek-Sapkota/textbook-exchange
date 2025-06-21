import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { api, ApiError } from "../api/client";
import { PRIVATE, useMe } from "../api/queries";
import type { Conversation, Listing, Me, Reservation } from "../api/types";
import { BookCover } from "../components/BookCover";
import { ListingFields } from "../components/ListingFields";
import { ErrorState, FormError, Loading, useLoginPath } from "../components/ui";
import { bookByline } from "../lib/byline";
import { CONDITION_LABELS, formatAge, formatPrice, formatTime } from "../lib/format";
import { useTitle } from "../lib/hooks";
import { listingValues } from "../lib/listingValues";

const STATUS_NOTES = {
  reserved: "This book is on hold.",
  sold: "This book is sold.",
  withdrawn: "The seller took this listing down.",
};

export function ListingDetail() {
  const id = Number(useParams().id);
  const listing = useQuery({
    queryKey: ["listing", id],
    queryFn: () => api.get<Listing>(`/listings/${id}/`),
  });
  useTitle(listing.data?.book.title ?? "Listing");
  const me = useMe();

  if (listing.isPending || me.isPending) return <Loading />;
  if (!listing.data) return <ErrorState error={listing.error!} retry={() => void listing.refetch()} />;

  const { book, seller, status } = listing.data;
  return (
    <article className="detail">
      <BookCover book={book} />
      <div>
        <h1>{book.title}</h1>
        <p>{bookByline(book)}</p>
        <p className="price">{formatPrice(listing.data.price_npr)}</p>
        {(status === "sold" || status === "withdrawn") && <p className="notice">{STATUS_NOTES[status]}</p>}
        <dl>
          <dt>Condition</dt>
          <dd>{CONDITION_LABELS[listing.data.condition]}</dd>
          <dt>Seller</dt>
          <dd>
            {seller.display_name}
            {seller.college && `, ${seller.college.name}, ${seller.college.city}`}
          </dd>
          <dt>Listed</dt>
          <dd>{formatAge(listing.data.created_at)}</dd>
          {book.isbn13 && (
            <>
              <dt>ISBN</dt>
              <dd>{book.isbn13}</dd>
            </>
          )}
          {book.courses.length > 0 && (
            <>
              <dt>Used in</dt>
              <dd>
                {book.courses.map((course) => (
                  <div key={course.id}>
                    {course.name} ({course.program}, semester {course.semester})
                  </div>
                ))}
              </dd>
            </>
          )}
        </dl>
        {listing.data.description && <p className="user-text">{listing.data.description}</p>}
        {me.data?.id === seller.id ? (
          <SellerActions key={id} listing={listing.data} />
        ) : (
          <BuyerActions key={id} listing={listing.data} me={me.data ?? null} />
        )}
      </div>
    </article>
  );
}

export function BuyerActions({ listing, me }: { listing: Listing; me: Me | null }) {
  const client = useQueryClient();
  const navigate = useNavigate();
  const login = useLoginPath();

  const refresh = () => {
    void client.invalidateQueries({ queryKey: ["listing", listing.id] });
    void client.invalidateQueries({ queryKey: ["listings"] });
    void client.invalidateQueries({ queryKey: [PRIVATE] });
  };
  const reserve = useMutation({
    mutationFn: () => api.post<Reservation>(`/listings/${listing.id}/reserve/`),
    onSuccess: refresh,
    onError: refresh,
  });
  const message = useMutation({
    mutationFn: () => api.post<Conversation>("/conversations/", { listing_id: listing.id }),
    onSuccess: (conversation) => navigate(`/messages/${conversation.id}`),
  });

  if (!me) {
    return (
      <p>
        <Link className="button" to={login}>
          Log in to reserve or ask the seller
        </Link>
      </p>
    );
  }

  const conflict = reserve.error instanceof ApiError && reserve.error.status === 409;
  return (
    <div>
      {conflict ? (
        <p className="form-error" role="alert">
          Someone else just reserved this book.
        </p>
      ) : (
        <FormError error={reserve.error} />
      )}
      <FormError error={message.error} />
      {listing.status === "reserved" && !reserve.data && <p className="notice">{STATUS_NOTES.reserved}</p>}
      {reserve.data && (
        <p className="notice" role="status">
          Reserved for you until {formatTime(reserve.data.expires_at)}. See <Link to="/my-books">My books</Link>.
        </p>
      )}
      {listing.status === "active" && !reserve.data && (
        <p className="muted">Reserving holds the book for 48 hours. You and the seller sort out payment yourselves.</p>
      )}
      <p className="actions">
        {listing.status === "active" && !reserve.data && (
          <button type="button" className="button" disabled={reserve.isPending} onClick={() => reserve.mutate()}>
            Reserve this book
          </button>
        )}
        <button type="button" className="button secondary" disabled={message.isPending} onClick={() => message.mutate()}>
          Message the seller
        </button>
      </p>
    </div>
  );
}

function SellerActions({ listing }: { listing: Listing }) {
  const client = useQueryClient();
  const [mode, setMode] = useState<"view" | "edit" | "withdraw">("view");

  const refresh = () => {
    void client.invalidateQueries({ queryKey: ["listing", listing.id] });
    void client.invalidateQueries({ queryKey: ["listings"] });
    void client.invalidateQueries({ queryKey: [PRIVATE] });
  };
  const edit = useMutation({
    mutationFn: (body: object) => api.patch<Listing>(`/listings/${listing.id}/`, body),
    onSuccess: () => setMode("view"),
    onSettled: refresh,
  });
  const withdraw = useMutation({
    mutationFn: () => api.post(`/listings/${listing.id}/withdraw/`),
    onSuccess: () => setMode("view"),
    onSettled: refresh,
  });

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    edit.mutate(listingValues(event.currentTarget));
  }

  // A 409 means the listing changed under us; keep saying so after it reloads.
  if (listing.status !== "active") {
    return (
      <>
        <FormError error={edit.error ?? withdraw.error} />
        {listing.status === "reserved" && <p className="notice">{STATUS_NOTES.reserved}</p>}
        <p className="muted">
          This one is yours.
          {listing.status === "reserved" && (
            <>
              {" "}
              See who reserved it in <Link to="/my-books">My books</Link>.
            </>
          )}
        </p>
      </>
    );
  }

  return (
    <div>
      <FormError error={withdraw.error} />
      {mode === "edit" && (
        <form onSubmit={submit} className="stack">
          <FormError error={edit.error} fields={["condition", "price_npr", "description"]} />
          <ListingFields error={edit.error} initial={listing} />
          <p className="actions">
            <button className="button" disabled={edit.isPending}>
              Save changes
            </button>
            <button type="button" className="button secondary" onClick={() => setMode("view")}>
              Cancel
            </button>
          </p>
        </form>
      )}
      {mode === "view" && (
        <p className="actions">
          <button type="button" className="button" onClick={() => setMode("edit")}>
            Edit listing
          </button>
          <button type="button" className="button secondary" onClick={() => setMode("withdraw")}>
            Withdraw
          </button>
        </p>
      )}
      {mode === "withdraw" && (
        <div className="notice">
          <p>Take this listing down? You can't put it back up, but you can list the book again.</p>
          <p className="actions">
            <button type="button" className="button danger" disabled={withdraw.isPending} onClick={() => withdraw.mutate()}>
              Yes, take it down
            </button>
            <button type="button" className="button secondary" onClick={() => setMode("view")}>
              Keep it
            </button>
          </p>
        </div>
      )}
    </div>
  );
}
