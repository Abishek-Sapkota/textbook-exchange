import { useMutation } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api } from "../api/client";
import { useBookSearch, useCourses } from "../api/queries";
import type { Book } from "../api/types";
import { bookByline } from "../lib/byline";
import { useDebounced } from "../lib/hooks";
import { ErrorState, fieldError, FormError, Loading, TextField } from "./ui";

export function BookPicker({ book, onPick }: { book: Book | null; onPick: (book: Book | null) => void }) {
  const [search, setSearch] = useState("");
  const [adding, setAdding] = useState(false);
  const term = useDebounced(search.trim());
  const books = useBookSearch(term);

  if (book) {
    return (
      <div className="picked">
        <p>
          <strong>{book.title}</strong>
          <br />
          <span className="muted">{bookByline(book)}</span>
        </p>
        <button type="button" className="button secondary" onClick={() => onPick(null)}>
          Change book
        </button>
      </div>
    );
  }

  if (adding) {
    return (
      <NewBook
        title={search}
        onPick={(added) => {
          setAdding(false);
          onPick(added);
        }}
        onCancel={() => setAdding(false)}
      />
    );
  }

  return (
    <div>
      <TextField
        label="Find the book"
        type="search"
        hint="Type a title or a 13-digit ISBN."
        value={search}
        onChange={(event) => setSearch(event.target.value)}
      />
      {term.length >= 2 && (
        <div aria-live="polite">
          {books.isPending && <Loading label="Searching" />}
          {books.isError && <ErrorState error={books.error} retry={() => void books.refetch()} />}
          {books.data && (
            <>
              <ul className="choices">
                {books.data.results.map((result) => (
                  <li key={result.id}>
                    <button type="button" onClick={() => onPick(result)}>
                      <strong>{result.title}</strong>
                      <span className="muted">{bookByline(result)}</span>
                    </button>
                  </li>
                ))}
              </ul>
              {books.data.results.length === 0 && <p>We don't have that one. You can add it below.</p>}
              {books.data.next && <p className="muted">Lots of matches. Type a bit more of the title.</p>}
            </>
          )}
        </div>
      )}
      <button type="button" className="link-button" onClick={() => setAdding(true)}>
        Can't find it? Add the book
      </button>
    </div>
  );
}

function NewBook({
  title,
  onPick,
  onCancel,
}: {
  title: string;
  onPick: (book: Book) => void;
  onCancel: () => void;
}) {
  const courses = useCourses();
  const [program, setProgram] = useState("");
  const [courseIds, setCourseIds] = useState<number[]>([]);
  const create = useMutation({
    mutationFn: (body: object) => api.post<Book>("/books/", body),
    onSuccess: onPick,
  });

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const value = (name: string) => String(form.get(name) ?? "").trim();
    create.mutate({
      title: value("title"),
      authors: value("authors"),
      edition: value("edition"),
      isbn13: value("isbn13").replace(/[\s-]/g, "") || null,
      course_ids: courseIds,
    });
  }

  const programs = [...new Set(courses.data?.map((course) => course.program))];

  return (
    <form onSubmit={submit} className="stack">
      <h2>Add a book</h2>
      <FormError error={create.error} fields={["title", "authors", "edition", "isbn13"]} />
      <TextField label="Title" name="title" required maxLength={200} defaultValue={title} error={fieldError(create.error, "title")} />
      <TextField label="Authors" name="authors" required maxLength={200} error={fieldError(create.error, "authors")} />
      <TextField label="Edition (optional)" name="edition" maxLength={40} error={fieldError(create.error, "edition")} />
      <TextField label="ISBN-13 (optional)" name="isbn13" inputMode="numeric" error={fieldError(create.error, "isbn13")} />
      {courses.isError && <ErrorState error={courses.error} retry={() => void courses.refetch()} />}
      {programs.length > 0 && (
        <fieldset>
          <legend>Courses that use it (optional)</legend>
          <select aria-label="Program" value={program} onChange={(event) => setProgram(event.target.value)}>
            <option value="">Choose a program</option>
            {programs.map((name) => (
              <option key={name}>{name}</option>
            ))}
          </select>
          <div className="checks">
            {courses.data
              ?.filter((course) => course.program === program || courseIds.includes(course.id))
              .map((course) => (
                <label key={course.id}>
                  <input
                    type="checkbox"
                    checked={courseIds.includes(course.id)}
                    onChange={(event) =>
                      setCourseIds((ids) =>
                        event.target.checked ? [...ids, course.id] : ids.filter((id) => id !== course.id),
                      )
                    }
                  />
                  {course.name} <span className="muted">(semester {course.semester})</span>
                </label>
              ))}
          </div>
        </fieldset>
      )}
      <p className="actions">
        <button className="button" disabled={create.isPending}>
          Add book
        </button>
        <button type="button" className="button secondary" onClick={onCancel}>
          Back to search
        </button>
      </p>
    </form>
  );
}
