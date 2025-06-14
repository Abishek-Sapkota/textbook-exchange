import { MutationCache, QueryCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Link, Route, Routes } from "react-router";
import { ApiError } from "./api/client";
import { ME } from "./api/queries";
import { Layout } from "./components/Layout";
import { Empty, RequireAuth } from "./components/ui";
import { Account } from "./pages/Account";
import { Login, Register } from "./pages/Auth";
import { Browse } from "./pages/Browse";
import { Chat } from "./pages/Chat";
import { ListingDetail } from "./pages/ListingDetail";
import { Messages } from "./pages/Messages";
import { MyBooks } from "./pages/MyBooks";
import { Notifications } from "./pages/Notifications";
import { Sell } from "./pages/Sell";
import { Wanted } from "./pages/Wanted";

// A 403 elsewhere may mean the session ended, so check who is logged in again.
const onError = (error: Error) => {
  if (error instanceof ApiError && error.status === 403) {
    void queryClient.invalidateQueries({ queryKey: ME });
  }
};

const queryClient: QueryClient = new QueryClient({
  queryCache: new QueryCache({ onError }),
  mutationCache: new MutationCache({ onError }),
  defaultOptions: {
    queries: {
      retry: (failures, error) =>
        failures < 2 && !(error instanceof ApiError && error.status >= 400 && error.status < 500),
    },
  },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route element={<Layout />}>
            <Route index element={<Browse />} />
            <Route path="listings/:id" element={<ListingDetail />} />
            <Route path="login" element={<Login />} />
            <Route path="register" element={<Register />} />
            <Route path="sell" element={<RequireAuth>{() => <Sell />}</RequireAuth>} />
            <Route path="my-books" element={<RequireAuth>{() => <MyBooks />}</RequireAuth>} />
            <Route path="wanted" element={<RequireAuth>{() => <Wanted />}</RequireAuth>} />
            <Route path="messages" element={<RequireAuth>{(me) => <Messages me={me} />}</RequireAuth>} />
            <Route path="messages/:id" element={<RequireAuth>{(me) => <Chat me={me} />}</RequireAuth>} />
            <Route path="notifications" element={<RequireAuth>{() => <Notifications />}</RequireAuth>} />
            <Route path="account" element={<RequireAuth>{(me) => <Account me={me} />}</RequireAuth>} />
            <Route
              path="*"
              element={
                <Empty>
                  <h1>Page not found</h1>
                  <p>
                    <Link to="/">Back to the books</Link>
                  </p>
                </Empty>
              }
            />
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
