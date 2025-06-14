import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, ApiError, query } from "./client";
import type { Book, College, Conversation, Course, Me, Notification, Page } from "./types";

// Every query that holds one user's data starts with "private", so logout can drop them together.
export const PRIVATE = "private";
export const ME = ["me"] as const;

export function useMe() {
  const client = useQueryClient();
  return useQuery({
    queryKey: ME,
    queryFn: async (): Promise<Me | null> => {
      try {
        return await api.get<Me>("/auth/me/");
      } catch (error) {
        if (error instanceof ApiError && error.status === 403) {
          client.removeQueries({ queryKey: [PRIVATE] });
          return null;
        }
        throw error;
      }
    },
    staleTime: 60_000,
  });
}

export const useColleges = () =>
  useQuery({
    queryKey: ["colleges"],
    queryFn: () => api.get<College[]>("/colleges/"),
    staleTime: Infinity,
  });

export const useCourses = () =>
  useQuery({
    queryKey: ["courses"],
    queryFn: () => api.get<Course[]>("/courses/"),
    staleTime: Infinity,
  });

export const useBookSearch = (search: string) =>
  useQuery({
    queryKey: ["books", search],
    queryFn: () => api.get<Page<Book>>(`/books/${query({ search })}`),
    enabled: search.length >= 2,
    placeholderData: keepPreviousData,
  });

export const useNotifications = (page: number, enabled = true) =>
  useQuery({
    queryKey: [PRIVATE, "notifications", page],
    queryFn: () => api.get<Page<Notification>>(`/notifications/${query({ page })}`),
    enabled,
    refetchInterval: 60_000,
  });

// The contract has no single-conversation endpoint, so look through the list.
export const useConversation = (id: number) =>
  useQuery({
    queryKey: [PRIVATE, "conversation", id],
    queryFn: async () => {
      for (let page = 1; ; page++) {
        const data = await api.get<Page<Conversation>>(`/conversations/${query({ page })}`);
        const found = data.results.find((conversation) => conversation.id === id);
        if (found) return found;
        if (!data.next) throw new ApiError(404, "We could not find that conversation.");
      }
    },
  });
