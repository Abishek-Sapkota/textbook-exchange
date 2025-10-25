import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useEffect, useRef, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router";
import { api, query } from "../api/client";
import { useColleges, useCourses } from "../api/queries";
import { CONDITIONS, type Listing, type Page } from "../api/types";
import { BookCover } from "../components/BookCover";
import { Empty, ErrorState, Field, Loading, Pager, TextField } from "../components/ui";
import { bookByline } from "../lib/byline";
import { CONDITION_LABELS, formatAge } from "../lib/format";
import { useTitle } from "../lib/hooks";

const FILTERS = ["search", "college", "program", "semester", "condition", "min_price", "max_price"];
const MORE = ["condition", "min_price", "max_price"];
const TYPED = ["search", "min_price", "max_price"];

export function Browse() {
  useTitle("Used textbooks");
  const [params, setParams] = useSearchParams();
  const page = Number(params.get("page")) || 1;
  const apiParams = Object.fromEntries([...FILTERS, "sort"].map((name) => [name, params.get(name)]));
  const listings = useQuery({
    queryKey: ["listings", apiParams, page],
    queryFn: () => api.get<Page<Listing>>(`/listings/${query({ ...apiParams, page })}`),
    placeholderData: keepPreviousData,
  });
  const colleges = useColleges();
  const courses = useCourses();
  const programs = [...new Set(courses.data?.map((course) => course.program))];

  // Keeps the typed fields in step with the URL (back button, clear) without remounting them,
  // which would lose keyboard focus.
  const form = useRef<HTMLFormElement>(null);
  const typed = JSON.stringify(TYPED.map((name) => params.get(name) ?? ""));
  useEffect(() => {
    const values = JSON.parse(typed) as string[];
    TYPED.forEach((name, index) => {
      const input = form.current?.elements.namedItem(name) as HTMLInputElement;
      input.value = values[index] ?? "";
    });
  }, [typed]);

  // Opens the panel when its filters are in use, but never closes it on someone using it.
  const more = useRef<HTMLDetailsElement>(null);
  const moreInUse = MORE.some((name) => params.has(name));
  useEffect(() => {
    if (moreInUse && more.current) more.current.open = true;
  }, [moreInUse]);

  function update(changes: Record<string, string>) {
    setParams((current) => {
      const next = new URLSearchParams(current);
      for (const [name, value] of Object.entries(changes)) {
        if (value) next.set(name, value);
        else next.delete(name);
      }
      if (!("page" in changes)) next.delete("page");
      return next;
    });
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    update(Object.fromEntries(TYPED.map((name) => [name, String(data.get(name) ?? "").trim()])));
  }

  const select = (label: string, name: string, any: string, options: [string | number, string][]) => (
    <Field label={label}>
      {(props) => (
        // The key applies the URL value once the options have loaded.
        <select
          {...props}
          key={options.length}
          value={params.get(name) ?? ""}
          onChange={(event) => update({ [name]: event.target.value })}
        >
          <option value="">{any}</option>
          {options.map(([value, text]) => (
            <option key={value} value={value}>
              {text}
            </option>
          ))}
        </select>
      )}
    </Field>
  );

  const filtered = FILTERS.some((name) => params.has(name));

  return (
    <>
      <form ref={form} onSubmit={submit} role="search">
        <div className="hero">
          <h1>Last year's books, this year's price</h1>
          <div>
            <label htmlFor="search">Title or ISBN</label>
            <div className="search-main">
              <input id="search" type="search" name="search" defaultValue={params.get("search") ?? ""} />
              <button className="button">Search</button>
            </div>
          </div>
        </div>
        <div className="filters">
          {select("College", "college", "Any college", colleges.data?.map((c) => [c.id, c.name]) ?? [])}
          {select("Program", "program", "Any program", programs.map((name) => [name, name]))}
          {select("Semester", "semester", "Any semester", Array.from({ length: 10 }, (_, i) => [i + 1, `Semester ${i + 1}`]))}
          {select("Sort", "sort", params.has("search") ? "Best match" : "Newest", [["price", "Cheapest"]])}
        </div>
        <details
          ref={more}
          className="more"
          // A closed panel would hide the field that is stopping the search.
          onInvalidCapture={(event) => {
            event.currentTarget.open = true;
          }}
        >
          <summary>Condition and price</summary>
          <div className="filters">
            {select("Condition", "condition", "Any condition", CONDITIONS.map((c) => [c, CONDITION_LABELS[c]]))}
            <TextField label="Min price (Rs.)" name="min_price" type="number" min={0} defaultValue={params.get("min_price") ?? ""} />
            <TextField label="Max price (Rs.)" name="max_price" type="number" min={0} defaultValue={params.get("max_price") ?? ""} />
            <button className="button secondary">Apply</button>
          </div>
        </details>
        {filtered && (
          <button type="button" className="link-button" onClick={() => setParams({})}>
            Clear all filters
          </button>
        )}
        {(colleges.isError || courses.isError) && (
          <p className="error-text" role="alert">
            Some filter choices did not load. Reload the page to try again.
          </p>
        )}
      </form>

      {listings.isPending && <Loading label="Looking through the shelves" />}
      {listings.isError && (
        <>
          <ErrorState error={listings.error} retry={() => void listings.refetch()} />
          {page > 1 && (
            <button type="button" className="link-button" onClick={() => update({ page: "" })}>
              Go to the first page
            </button>
          )}
        </>
      )}
      {listings.data && (
        <section aria-label="Results" aria-busy={listings.isFetching}>
          <p className="count" role="status">
            {listings.data.count} {listings.data.count === 1 ? "book" : "books"} for sale
          </p>
          {listings.data.count === 0 && (
            <Empty>
              <p>{filtered ? "No books match that search." : "Nobody is selling anything yet."}</p>
              <p>
                <Link to="/wanted">Add it to your wanted list</Link> or <Link to="/sell">sell a book</Link>.
              </p>
            </Empty>
          )}
          <ul className="shelf">
            {listings.data.results.map((listing) => (
              <li key={listing.id} className="book">
                {/* Heading first, so the price is read after the book it belongs to. */}
                <h2>
                  <Link to={`/listings/${listing.id}`}>{listing.book.title}</Link>
                </h2>
                <BookCover listing={listing} />
                <p>{bookByline(listing.book)}</p>
                <p className="muted">
                  {CONDITION_LABELS[listing.condition]} · {listing.seller.college?.name ?? "College not given"} ·{" "}
                  {formatAge(listing.created_at)}
                </p>
              </li>
            ))}
          </ul>
          <Pager data={listings.data} page={page} onPage={(next) => update({ page: String(next) })} />
        </section>
      )}
    </>
  );
}
