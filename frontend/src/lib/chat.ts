import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, query } from "../api/client";
import { ME } from "../api/queries";
import type { Message, Page } from "../api/types";

/** Combines batches from history and the socket: one entry per id, oldest first. */
export function mergeMessages(current: Message[], incoming: Message[]): Message[] {
  const byId = new Map(current.map((message) => [message.id, message]));
  for (const message of incoming) byId.set(message.id, message);
  return [...byId.values()].sort((a, b) => a.id - b.id);
}

export const reconnectDelay = (attempt: number) => Math.min(1000 * 2 ** attempt, 30_000);

export function useChat(conversationId: number, onRejected: () => void) {
  const client = useQueryClient();
  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<ApiError | null>(null);
  const [sendError, setSendError] = useState<string | null>(null);
  const [connected, setConnected] = useState(false);
  const [olderPage, setOlderPage] = useState<number | null>(null);
  const socket = useRef<WebSocket | null>(null);
  const known = useRef<Message[]>([]);

  const add = useCallback((incoming: Message[]) => {
    known.current = mergeMessages(known.current, incoming);
    setMessages(known.current);
  }, []);

  const fetchPage = useCallback(
    (page: number) =>
      api.get<Page<Message>>(`/conversations/${conversationId}/messages/${query({ page })}`),
    [conversationId],
  );

  // Walks back from the newest page until it meets something already on screen, so a long
  // disconnection leaves no hole.
  const sync = useCallback(async () => {
    const before = new Set(known.current.map((message) => message.id));
    try {
      for (let page = 1; ; page++) {
        const data = await fetchPage(page);
        add(data.results);
        if (before.size === 0) {
          setOlderPage(data.next ? 2 : null);
          break;
        }
        if (!data.next || data.results.some((message) => before.has(message.id))) break;
      }
      setLoadError(null);
    } catch (error) {
      setLoadError(error as ApiError);
    } finally {
      setLoading(false);
    }
  }, [add, fetchPage]);

  useEffect(() => {
    let stopped = false;
    let attempt = 0;
    let timer: ReturnType<typeof setTimeout>;

    function connect() {
      const scheme = window.location.protocol === "https:" ? "wss" : "ws";
      const ws = new WebSocket(`${scheme}://${window.location.host}/ws/conversations/${conversationId}/`);
      socket.current = ws;
      ws.onopen = () => {
        attempt = 0;
        setConnected(true);
        void sync();
      };
      ws.onmessage = (event: MessageEvent<string>) => {
        const data = JSON.parse(event.data) as Message | { error: unknown };
        if ("error" in data) {
          setSendError(String(data.error));
          onRejected();
        } else add([data]);
      };
      ws.onclose = () => {
        if (stopped) return;
        setConnected(false);
        // The server closes the socket when the session ends, so check we are still logged in.
        void client.invalidateQueries({ queryKey: ME });
        timer = setTimeout(connect, reconnectDelay(attempt++));
      };
    }

    // sync only sets state after awaiting the server, which the rule cannot see.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void sync();
    connect();
    return () => {
      stopped = true;
      clearTimeout(timer);
      socket.current?.close();
    };
  }, [conversationId, add, sync, client, onRejected]);

  const sendMessage = useCallback((body: string): boolean => {
    if (socket.current?.readyState !== WebSocket.OPEN) return false;
    setSendError(null);
    socket.current.send(JSON.stringify({ body }));
    return true;
  }, []);

  const loadOlder = useCallback(async () => {
    if (!olderPage) return;
    try {
      const data = await fetchPage(olderPage);
      add(data.results);
      setOlderPage(data.next ? olderPage + 1 : null);
      setLoadError(null);
    } catch (error) {
      setLoadError(error as ApiError);
    }
  }, [olderPage, fetchPage, add]);

  return {
    messages,
    loading,
    loadError,
    sendError,
    connected,
    hasOlder: olderPage !== null,
    loadOlder,
    sendMessage,
    retry: sync,
  };
}
