/** A redirect target from the URL, accepted only if it is a path on this site. */
export function safeNext(next: string | null): string {
  // Browsers treat "\" as "/" and drop tabs and newlines, so "/\evil.com" leaves the site.
  // eslint-disable-next-line no-control-regex
  if (!next || !next.startsWith("/") || next.startsWith("//") || /[\\\u0000-\u001f]/.test(next)) {
    return "/";
  }
  return next;
}
