import { CONDITIONS, type Listing } from "../api/types";
import { CONDITION_LABELS } from "../lib/format";
import { PhotoInput } from "./PhotoInput";
import { Field, fieldError, TextField } from "./ui";

export function ListingFields({ error, initial }: { error: Error | null; initial?: Listing }) {
  return (
    <>
      <Field label="Condition" error={fieldError(error, "condition")}>
        {(props) => (
          <select {...props} name="condition" required defaultValue={initial?.condition ?? ""}>
            <option value="" disabled>
              Choose one
            </option>
            {CONDITIONS.map((condition) => (
              <option key={condition} value={condition}>
                {CONDITION_LABELS[condition]}
              </option>
            ))}
          </select>
        )}
      </Field>
      <TextField
        label="Price (Rs.)"
        name="price_npr"
        type="number"
        min={0}
        step={1}
        required
        defaultValue={initial?.price_npr}
        error={fieldError(error, "price_npr")}
      />
      <Field label="Description (optional)" error={fieldError(error, "description")} hint="Markings, missing pages, where you can meet.">
        {(props) => (
          <textarea {...props} name="description" rows={4} maxLength={1000} defaultValue={initial?.description} />
        )}
      </Field>
      <PhotoInput current={initial?.photo} error={fieldError(error, "photo")} />
    </>
  );
}
