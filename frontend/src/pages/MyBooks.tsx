import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { api, query } from "../api/client";
import { PRIVATE } from "../api/queries";
import type { Listing, Page, Reservation } from "../api/types";
import { BookCover } from "../components/BookCover";
import { Empty, ErrorState, FormError, Loading, Pager } from "../components/ui";
import { formatCountdown, formatTime, LISTING_STATUS, RESERVATION_STATUS } from "../lib/format";
import { useNow, useTitle } from "../lib/hooks";

export function MyBooks() {
  useTitle("My books");
  return (
    <>
      <h1>My books</h1>
      <PagedSection<Listing>
        title="Books I'm selling"
        name="listings"
        path="/listings/"
        params={{ mine: true }}
        empty={
          <p>
            You haven't listed anything. <Link to="/sell">Sell a book</Link>.
          </p>
        }
        listing={(listing) => listing}
        item={(listing) => (
          <>
            <h3>
              <Link to={`/listings/${listing.id}`}>{listing.book.title}</Link>
            </h3>
            <p>
              <span className="tag">{LISTING_STATUS[listing.status]}</span>
            </p>
          </>
        )}
      />
      <PagedSection<Reservation>
        title="Books I reserved"
        name="buying"
        path="/reservations/"
        params={{ role: "buyer" }}
        empty={
          <p>
            You haven't reserved anything. <Link to="/">Look for a book</Link>.
          </p>
        }
        listing={(reservation) => reservation.listing}
        item={(reservation) => <ReservationItem reservation={reservation} role="buyer" />}
      />
      <PagedSection<Reservation>
        title="Reserved by buyers"
        name="selling"
        path="/reservations/"
        params={{ role: "seller" }}
        empty={<p>When someone reserves one of your books, it shows up here.</p>}
        listing={(reservation) => reservation.listing}
        item={(reservation) => <ReservationItem reservation={reservation} role="seller" />}
      />
    </>
  );
}

interface SectionProps<T> {
  title: string;
  name: string;
  path: string;
  params: Record<string, string | boolean>;
  empty: ReactNode;
  listing: (entry: T) => Listing;
  item: (entry: T) => ReactNode;
}

function PagedSection<T extends { id: number }>({ title, name, path, params, empty, listing, item }: SectionProps<T>) {
  const [page, setPage] = useState(1);
  const list = useQuery({
    queryKey: [PRIVATE, name, page],
    queryFn: () => api.get<Page<T>>(`${path}${query({ ...params, page })}`),
    placeholderData: keepPreviousData,
  });

  return (
    <section>
      <h2>{title}</h2>
      {list.isPending && <Loading label={`Loading ${title.toLowerCase()}`} />}
      {list.isError && <ErrorState error={list.error} retry={() => void list.refetch()} />}
      {list.data?.count === 0 && <Empty>{empty}</Empty>}
      {list.data && (
        <>
          <ul className="cards">
            {list.data.results.map((entry) => (
              <li key={entry.id} className="with-cover">
                <div>{item(entry)}</div>
                <BookCover listing={listing(entry)} />
              </li>
            ))}
          </ul>
          <Pager data={list.data} page={page} onPage={setPage} />
        </>
      )}
    </section>
  );
}

function ReservationItem({ reservation, role }: { reservation: Reservation; role: "buyer" | "seller" }) {
  const client = useQueryClient();
  const now = useNow();
  const left = new Date(reservation.expires_at).getTime() - now;
  const held = reservation.status === "held";
  const expired = held && left <= 0;

  const refresh = () => {
    void client.invalidateQueries({ queryKey: [PRIVATE] });
    void client.invalidateQueries({ queryKey: ["listing", reservation.listing.id] });
    void client.invalidateQueries({ queryKey: ["listings"] });
  };
  const act = useMutation({
    mutationFn: (action: "cancel" | "complete") => api.post(`/reservations/${reservation.id}/${action}/`),
    onSettled: refresh,
  });

  // The server expires holds on a schedule, so ask again once the clock runs out.
  useEffect(() => {
    if (expired) void client.invalidateQueries({ queryKey: [PRIVATE] });
  }, [expired, client]);

  return (
    <>
      <h3>
        <Link to={`/listings/${reservation.listing.id}`}>{reservation.listing.book.title}</Link>
      </h3>
      <p>
        {role === "buyer"
          ? `Seller: ${reservation.listing.seller.display_name}`
          : `Buyer: ${reservation.buyer.display_name}`}
      </p>
      {held && !expired && (
        <p>
          Held until {formatTime(reservation.expires_at)}: <strong className="countdown">{formatCountdown(left)}</strong> left
        </p>
      )}
      {expired && <p className="notice">Time ran out on this one.</p>}
      {!held && <p className="tag">{RESERVATION_STATUS[reservation.status]}</p>}
      <FormError error={act.error} />
      {held && !expired && (
        <p className="actions">
          {role === "seller" && (
            <button type="button" className="button" disabled={act.isPending} onClick={() => act.mutate("complete")}>
              Mark as sold
            </button>
          )}
          <button type="button" className="button secondary" disabled={act.isPending} onClick={() => act.mutate("cancel")}>
            Cancel reservation
          </button>
        </p>
      )}
    </>
  );
}
