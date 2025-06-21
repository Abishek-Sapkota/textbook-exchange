import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { api } from "../api/client";
import { PRIVATE, useNotifications } from "../api/queries";
import type { Notification } from "../api/types";
import { Empty, ErrorState, FormError, Loading, Pager } from "../components/ui";
import { formatAge } from "../lib/format";
import { useTitle } from "../lib/hooks";

// The text before and after the book's title.
const TEXT: Record<Notification["kind"], [string, string]> = {
  wanted_match: ["Someone listed", ", a book you wanted."],
  reserved: ["Someone reserved your copy of", "."],
  cancelled: ["The reservation on", " was cancelled."],
  expired: ["Time ran out on the reservation for", "."],
  completed: ["The seller marked", " as sold to you."],
};

export function Notifications() {
  useTitle("Notifications");
  const [page, setPage] = useState(1);
  const list = useNotifications(page);
  const client = useQueryClient();
  const read = useMutation({
    mutationFn: () => api.post("/notifications/read/"),
    onSuccess: () => client.invalidateQueries({ queryKey: [PRIVATE, "notifications"] }),
  });

  return (
    <div className="narrow">
      <h1>Notifications</h1>
      <FormError error={read.error} />
      {list.isPending && <Loading label="Loading notifications" />}
      {list.isError && <ErrorState error={list.error} retry={() => void list.refetch()} />}
      {list.data?.count === 0 && <Empty>Nothing yet. Reservations and wanted books show up here.</Empty>}
      {list.data && (
        <>
          {list.data.results.some((item) => !item.read_at) && (
            <button type="button" className="button secondary" disabled={read.isPending} onClick={() => read.mutate()}>
              Mark all as read
            </button>
          )}
          <ul className="cards">
            {list.data.results.map((item) => (
              <li key={item.id} className={item.read_at ? undefined : "unread"}>
                <p>
                  {!item.read_at && <span className="tag">New</span>} {TEXT[item.kind][0]}{" "}
                  <Link to={`/listings/${item.listing.id}`}>{item.listing.book.title}</Link>
                  {TEXT[item.kind][1]}
                </p>
                <p className="muted">{formatAge(item.created_at)}</p>
              </li>
            ))}
          </ul>
          <Pager data={list.data} page={page} onPage={setPage} />
        </>
      )}
    </div>
  );
}
