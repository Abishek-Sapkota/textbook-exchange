export function listingValues(form: HTMLFormElement) {
  const data = new FormData(form);
  const photo = (form.elements.namedItem("photo") as HTMLInputElement).files?.[0];
  return {
    condition: String(data.get("condition")),
    price_npr: Number(data.get("price_npr")),
    description: String(data.get("description")).trim(),
    // Leaving photo out keeps the current one.
    ...(photo ? { photo } : data.has("remove_photo") && { photo: null }),
  };
}
