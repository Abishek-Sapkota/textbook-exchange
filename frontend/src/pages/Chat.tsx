import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router";
import { useConversation } from "../api/queries";
import type { Conversation, Me } from "../api/types";
import { ErrorState, Loading } from "../components/ui";
import { useChat } from "../lib/chat";
import { formatPrice, formatTime } from "../lib/format";
import { useTitle } from "../lib/hooks";

export function Chat({ me }: { me: Me }) {
  const { id } = useParams();
  const conversation = useConversation(Number(id));
  useTitle("Conversation");

  if (conversation.isPending) return <Loading />;
  if (conversation.isError) {
    return <ErrorState error={conversation.error} retry={() => void conversation.refetch()} />;
  }
  return <Thread key={conversation.data.id} conversation={conversation.data} me={me} />;
}

export function Thread({ conversation, me }: { conversation: Conversation; me: Me }) {
  const [draft, setDraft] = useState("");
  const lastSent = useRef("");
  const restoreDraft = useCallback(() => setDraft((current) => current || lastSent.current), []);
  const chat = useChat(conversation.id, restoreDraft);
  const log = useRef<HTMLOListElement>(null);
  const newest = chat.messages.at(-1)?.id;
  const { listing, buyer } = conversation;
  const other = buyer.id === me.id ? listing.seller : buyer;

  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [newest]);

  function submit(event: FormEvent | React.KeyboardEvent) {
    event.preventDefault();
    const body = draft.trim();
    if (body && chat.sendMessage(body)) {
      lastSent.current = body;
      setDraft("");
    }
  }

  return (
    <div className="narrow">
      <p>
        <Link to="/messages">All messages</Link>
      </p>
      <h1>{other.display_name}</h1>
      <p>
        About <Link to={`/listings/${listing.id}`}>{listing.book.title}</Link>, {formatPrice(listing.price_npr)}
      </p>
      {chat.loading && <Loading label="Loading messages" />}
      {chat.loadError && <ErrorState error={chat.loadError} retry={() => void chat.retry()} />}
      <ol className="thread" ref={log} role="log" aria-label="Messages" tabIndex={0}>
        {chat.hasOlder && (
          <li>
            <button type="button" className="link-button" onClick={() => void chat.loadOlder()}>
              Load older messages
            </button>
          </li>
        )}
        {!chat.loading && !chat.loadError && chat.messages.length === 0 && (
          <li className="muted">No messages yet. Ask about the book or where to meet.</li>
        )}
        {chat.messages.map((message) => (
          <li key={message.id} className={message.sender.id === me.id ? "message mine" : "message"}>
            <span className="muted">
              {message.sender.id === me.id ? "You" : message.sender.display_name} · {formatTime(message.created_at)}
            </span>
            <p className="user-text">{message.body}</p>
          </li>
        ))}
      </ol>
      <p className="muted" role="status">
        {chat.connected ? "Connected" : "Connecting…"}
      </p>
      {chat.sendError && (
        <p className="form-error" role="alert">
          Message not sent: {chat.sendError}
        </p>
      )}
      <form onSubmit={submit} className="composer">
        <textarea
          aria-label="Your message"
          aria-describedby="composer-hint"
          rows={2}
          maxLength={2000}
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) submit(event);
          }}
        />
        <button className="button" disabled={!chat.connected || !draft.trim()}>
          Send
        </button>
      </form>
      <small id="composer-hint" className="muted">
        Enter sends, Shift+Enter starts a new line.
      </small>
    </div>
  );
}
