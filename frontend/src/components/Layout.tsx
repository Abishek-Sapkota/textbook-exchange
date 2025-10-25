import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router";
import { api } from "../api/client";
import { ME, PRIVATE, useMe, useNotifications } from "../api/queries";

export function Layout() {
  const me = useMe();
  const navigate = useNavigate();
  const client = useQueryClient();
  const notifications = useNotifications(1, Boolean(me.data));
  const unread = notifications.data?.results.filter((item) => !item.read_at).length ?? 0;

  const logout = useMutation({
    mutationFn: () => api.post("/auth/logout/"),
    onSuccess: async () => {
      await navigate("/");
      client.setQueryData(ME, null);
      client.removeQueries({ queryKey: [PRIVATE] });
    },
  });

  const { pathname } = useLocation();
  const main = useRef<HTMLElement>(null);
  const previous = useRef(pathname);
  useEffect(() => {
    if (previous.current === pathname) return;
    previous.current = pathname;
    main.current?.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }, [pathname]);

  return (
    <>
      <a className="skip" href="#main">
        Skip to content
      </a>
      <header className="masthead">
        <div className="wrap">
          <Link to="/" className="brand">
            Textbook Exchange
          </Link>
          <nav aria-label="Main">
            <NavLink to="/" end>
              Browse
            </NavLink>
            <NavLink to="/sell" className="nav-sell">
              Sell a book
            </NavLink>
            {me.data ? (
              <>
                <NavLink to="/my-books">My books</NavLink>
                <NavLink to="/wanted">Wanted</NavLink>
                <NavLink to="/messages">Messages</NavLink>
                <NavLink to="/notifications">
                  Notifications{unread > 0 && <span className="badge"> {unread} new</span>}
                </NavLink>
                <NavLink to="/account">Account</NavLink>
                <button type="button" onClick={() => logout.mutate()} disabled={logout.isPending}>
                  Log out
                </button>
              </>
            ) : (
              <>
                <NavLink to="/login">Log in</NavLink>
                <NavLink to="/register">Register</NavLink>
              </>
            )}
          </nav>
        </div>
      </header>
      <main id="main" ref={main} tabIndex={-1} className="wrap">
        {logout.isError && (
          <p className="form-error" role="alert">
            Could not log out. {logout.error.message}
          </p>
        )}
        <Outlet />
      </main>
      <footer className="wrap footer muted">
        <p>
          This is a portfolio project. People marked (demo) and the books they sell are made up.{" "}
          <a href="/api/docs/">API docs</a>
        </p>
      </footer>
    </>
  );
}
