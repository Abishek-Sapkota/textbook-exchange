import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { api } from "../api/client";
import { PRIVATE, useNotifications } from "../api/queries";
import type { Notification } from "../api/types";
import { Empty, ErrorState, FormError, Loading, Pager } from "../components/ui";
import { formatAge } from "../lib/format";
import { useTitle } from "../lib/hooks";

const TEXT: Record<Notification["kind"], string> = {
  wanted_match: "A book you want was listed",
  reserved: "A book was reserved",
  cancelled: "A reservation was cancelled",
  expired: "A reservation expired",
  completed: "A sale was completed",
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
      {list.isPending && <Loading />}
      {list.isError && <ErrorState error={list.error} retry={() => void list.refetch()} />}
      {list.data?.count === 0 && <Empty>Nothing new.</Empty>}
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
                  {!item.read_at && <span className="tag">New</span>} {TEXT[item.kind]}:{" "}
                  <Link to={`/listings/${item.listing.id}`}>{item.listing.book.title}</Link>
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
