import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { api, query } from "../api/client";
import { PRIVATE } from "../api/queries";
import type { Conversation, Me, Page } from "../api/types";
import { Empty, ErrorState, Loading, Pager } from "../components/ui";
import { formatTime } from "../lib/format";
import { useTitle } from "../lib/hooks";

export function Messages({ me }: { me: Me }) {
  useTitle("Messages");
  const [page, setPage] = useState(1);
  const list = useQuery({
    queryKey: [PRIVATE, "conversations", page],
    queryFn: () => api.get<Page<Conversation>>(`/conversations/${query({ page })}`),
    placeholderData: keepPreviousData,
    refetchInterval: 30_000,
  });

  return (
    <div className="narrow">
      <h1>Messages</h1>
      {list.isPending && <Loading label="Loading messages" />}
      {list.isError && <ErrorState error={list.error} retry={() => void list.refetch()} />}
      {list.data?.count === 0 && (
        <Empty>
          <p>
            No messages yet. <Link to="/">Find a book</Link> and ask the seller about it.
          </p>
        </Empty>
      )}
      {list.data && (
        <>
          <ul className="cards">
            {list.data.results.map((conversation) => (
              <li key={conversation.id}>
                <h2>
                  <Link to={`/messages/${conversation.id}`}>
                    {conversation.buyer.id === me.id
                      ? conversation.listing.seller.display_name
                      : conversation.buyer.display_name}{" "}
                    about {conversation.listing.book.title}
                  </Link>
                </h2>
                {conversation.last_message ? (
                  <>
                    <p className="preview">{conversation.last_message.body}</p>
                    <p className="muted">{formatTime(conversation.last_message.created_at)}</p>
                  </>
                ) : (
                  <p className="muted">No messages yet.</p>
                )}
              </li>
            ))}
          </ul>
          <Pager data={list.data} page={page} onPage={setPage} />
        </>
      )}
    </div>
  );
}
