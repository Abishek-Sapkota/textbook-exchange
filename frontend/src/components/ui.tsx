import { useId, type ComponentProps, type ReactNode } from "react";
import { Link, useLocation } from "react-router";
import { ApiError } from "../api/client";
import { useMe } from "../api/queries";
import type { Me, Page } from "../api/types";

export const Loading = ({ label = "Loading" }: { label?: string }) => (
  <p className="state" role="status">
    {label}…
  </p>
);

export function ErrorState({ error, retry }: { error: Error; retry?: () => void }) {
  return (
    <div className="state state-error" role="alert">
      <p>{error.message || "Please check the form and try again."}</p>
      {retry && (
        <button type="button" className="button secondary" onClick={retry}>
          Try again
        </button>
      )}
    </div>
  );
}

export const Empty = ({ children }: { children: ReactNode }) => (
  <div className="state">{children}</div>
);

// Fields picked from a list, whose server errors don't say what they are about.
const PICKED: Record<string, string> = { book_id: "Book", course_ids: "Courses" };

/** Shows the form-level message, plus field errors that have no input of their own. */
export function FormError({ error, fields = [] }: { error: Error | null; fields?: string[] }) {
  if (!error) return null;
  const others =
    error instanceof ApiError
      ? Object.entries(error.fields).flatMap(([name, value]) =>
          fields.includes(name) ? [] : [PICKED[name] ? `${PICKED[name]}: ${value}` : value],
        )
      : [];
  const lines = [...new Set([error.message, ...others])].filter(Boolean);
  return (
    <div className="form-error" role="alert">
      {lines.length ? lines.map((line) => <p key={line}>{line}</p>) : <p>Please check the fields below.</p>}
    </div>
  );
}

export const fieldError = (error: Error | null, name: string) =>
  error instanceof ApiError ? error.fields[name] : undefined;

interface FieldProps {
  label: string;
  error?: string;
  hint?: string;
  children: (props: {
    id: string;
    "aria-invalid": boolean;
    "aria-describedby": string | undefined;
  }) => ReactNode;
}

export function Field({ label, error, hint, children }: FieldProps) {
  const id = useId();
  const described = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(" ");
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {children({ id, "aria-invalid": Boolean(error), "aria-describedby": described || undefined })}
      {hint && (
        <small id={`${id}-hint`} className="muted">
          {hint}
        </small>
      )}
      {error && (
        <small id={`${id}-error`} className="error-text">
          {error}
        </small>
      )}
    </div>
  );
}

export function TextField({
  label,
  error,
  hint,
  ...input
}: { label: string; error?: string; hint?: string } & ComponentProps<"input">) {
  return (
    <Field label={label} error={error} hint={hint}>
      {(props) => <input {...props} {...input} />}
    </Field>
  );
}

export function Pager({
  data,
  page,
  onPage,
}: {
  data: Page<unknown>;
  page: number;
  onPage: (page: number) => void;
}) {
  if (!data.next && !data.previous) return null;
  return (
    <nav className="pager" aria-label="Pages">
      <button type="button" className="button secondary" disabled={!data.previous} onClick={() => onPage(page - 1)}>
        Previous
      </button>
      <span>Page {page}</span>
      <button type="button" className="button secondary" disabled={!data.next} onClick={() => onPage(page + 1)}>
        Next
      </button>
    </nav>
  );
}

export function useLoginPath() {
  const { pathname, search } = useLocation();
  return `/login?next=${encodeURIComponent(pathname + search)}`;
}

export function RequireAuth({ children }: { children: (me: Me) => ReactNode }) {
  const me = useMe();
  const login = useLoginPath();
  if (me.isPending) return <Loading />;
  if (me.isError && me.data === undefined) {
    return <ErrorState error={me.error} retry={() => void me.refetch()} />;
  }
  if (!me.data) {
    return (
      <Empty>
        <h1>Log in to continue</h1>
        <p>This page is for your own books and messages.</p>
        <p className="actions">
          <Link className="button" to={login}>
            Log in
          </Link>
          <Link to="/register">Create an account</Link>
        </p>
      </Empty>
    );
  }
  return children(me.data);
}
