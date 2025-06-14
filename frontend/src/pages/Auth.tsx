import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { FormEvent } from "react";
import { Link, Navigate, useSearchParams } from "react-router";
import { api } from "../api/client";
import { ME, PRIVATE, useColleges, useMe } from "../api/queries";
import type { Me } from "../api/types";
import { CollegeSelect } from "../components/CollegeSelect";
import { fieldError, FormError, TextField } from "../components/ui";
import { useTitle } from "../lib/hooks";
import { safeNext } from "../lib/safeNext";

function useSignIn(path: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: object) => api.post<Me>(path, body),
    onSuccess: (me) => {
      client.removeQueries({ queryKey: [PRIVATE] });
      client.setQueryData(ME, me);
    },
  });
}

const values = (event: FormEvent<HTMLFormElement>) => {
  event.preventDefault();
  return Object.fromEntries(new FormData(event.currentTarget)) as Record<string, string>;
};

export function Login() {
  useTitle("Log in");
  const me = useMe();
  const [params] = useSearchParams();
  const login = useSignIn("/auth/login/");

  if (me.data) return <Navigate to={safeNext(params.get("next"))} replace />;

  return (
    <div className="narrow">
      <h1>Log in</h1>
      <form className="stack" onSubmit={(event) => login.mutate(values(event))}>
        <FormError error={login.error} fields={["email", "password"]} />
        <TextField label="Email" name="email" type="email" autoComplete="email" required error={fieldError(login.error, "email")} />
        <TextField label="Password" name="password" type="password" autoComplete="current-password" required error={fieldError(login.error, "password")} />
        <button className="button" disabled={login.isPending}>
          Log in
        </button>
      </form>
      <p>
        New here? <Link to={`/register?${params}`}>Create an account</Link>.
      </p>
    </div>
  );
}

export function Register() {
  useTitle("Create an account");
  const me = useMe();
  const [params] = useSearchParams();
  const colleges = useColleges();
  const register = useSignIn("/auth/register/");

  if (me.data) return <Navigate to={safeNext(params.get("next"))} replace />;

  function submit(event: FormEvent<HTMLFormElement>) {
    const { college_id, ...rest } = values(event);
    register.mutate(college_id ? { ...rest, college_id: Number(college_id) } : rest);
  }

  return (
    <div className="narrow">
      <h1>Create an account</h1>
      <form className="stack" onSubmit={submit}>
        <FormError error={register.error} fields={["display_name", "email", "password", "college_id"]} />
        <TextField label="Name shown to others" name="display_name" autoComplete="nickname" required maxLength={60} error={fieldError(register.error, "display_name")} />
        <TextField label="Email" name="email" type="email" autoComplete="email" required error={fieldError(register.error, "email")} />
        <TextField label="Password" name="password" type="password" autoComplete="new-password" required minLength={8} hint="At least 8 characters." error={fieldError(register.error, "password")} />
        <CollegeSelect colleges={colleges.data ?? []} error={fieldError(register.error, "college_id")} />
        <button className="button" disabled={register.isPending}>
          Create account
        </button>
      </form>
      <p>
        Have an account? <Link to={`/login?${params}`}>Log in</Link>.
      </p>
    </div>
  );
}
