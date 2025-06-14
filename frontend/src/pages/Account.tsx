import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { FormEvent } from "react";
import { api } from "../api/client";
import { ME, useColleges } from "../api/queries";
import type { Me } from "../api/types";
import { CollegeSelect } from "../components/CollegeSelect";
import { ErrorState, fieldError, FormError, Loading, TextField } from "../components/ui";
import { useTitle } from "../lib/hooks";

export function Account({ me }: { me: Me }) {
  useTitle("Account");
  return (
    <div className="narrow">
      <h1>Account</h1>
      <p className="muted">{me.email}</p>
      <Profile me={me} />
      <Password />
    </div>
  );
}

function Profile({ me }: { me: Me }) {
  const client = useQueryClient();
  const colleges = useColleges();
  const save = useMutation({
    mutationFn: (body: object) => api.patch<Me>("/auth/me/", body),
    onSuccess: (updated) => client.setQueryData(ME, updated),
  });

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const college = String(data.get("college_id"));
    save.mutate({
      display_name: String(data.get("display_name")),
      college_id: college ? Number(college) : null,
    });
  }

  // Without the options, saving would clear the college.
  if (colleges.isPending) return <Loading />;
  if (colleges.isError) return <ErrorState error={colleges.error} retry={() => void colleges.refetch()} />;

  return (
    <form className="stack" onSubmit={submit} aria-labelledby="profile">
      <h2 id="profile">Profile</h2>
      <FormError error={save.error} fields={["display_name", "college_id"]} />
      <TextField label="Name shown to others" name="display_name" required maxLength={60} defaultValue={me.display_name} error={fieldError(save.error, "display_name")} />
      <CollegeSelect colleges={colleges.data} initial={me.college?.id} error={fieldError(save.error, "college_id")} />
      <button className="button" disabled={save.isPending}>
        Save profile
      </button>
      {save.isSuccess && <p role="status">Profile saved.</p>}
    </form>
  );
}

function Password() {
  const change = useMutation({
    mutationFn: (body: object) => api.post("/auth/password/", body),
  });

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    change.mutate(Object.fromEntries(new FormData(form)), { onSuccess: () => form.reset() });
  }

  return (
    <form className="stack" onSubmit={submit} aria-labelledby="password">
      <h2 id="password">Password</h2>
      <FormError error={change.error} fields={["current_password", "new_password"]} />
      <TextField label="Current password" name="current_password" type="password" autoComplete="current-password" required error={fieldError(change.error, "current_password")} />
      <TextField label="New password" name="new_password" type="password" autoComplete="new-password" required minLength={8} error={fieldError(change.error, "new_password")} />
      <button className="button" disabled={change.isPending}>
        Change password
      </button>
      {change.isSuccess && <p role="status">Password changed.</p>}
    </form>
  );
}
