export function listingValues(form: HTMLFormElement) {
  const data = new FormData(form);
  return {
    condition: String(data.get("condition")),
    price_npr: Number(data.get("price_npr")),
    description: String(data.get("description")).trim(),
  };
}
