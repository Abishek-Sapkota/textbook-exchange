import { useEffect, useState } from "react";
import { Field } from "./ui";

export function PhotoInput({ current, error }: { current?: string | null; error?: string }) {
  const [picked, setPicked] = useState<string | null>(null);
  const [removing, setRemoving] = useState(false);
  useEffect(() => () => {
    if (picked) URL.revokeObjectURL(picked);
  }, [picked]);
  const shown = picked ?? (removing ? null : current);

  return (
    <div className="photo-input">
      {shown && <img src={shown} alt={picked ? "The photo you picked" : "The current photo"} />}
      <Field
        label={current ? "Replace the photo (optional)" : "Photo (optional)"}
        error={error}
        hint="JPEG, PNG or WebP, up to 10 MB. Without one, we draw a cover."
      >
        {(props) => (
          <input
            {...props}
            type="file"
            name="photo"
            accept="image/jpeg,image/png,image/webp"
            onChange={(event) => {
              const file = event.target.files?.[0];
              setPicked(file ? URL.createObjectURL(file) : null);
            }}
          />
        )}
      </Field>
      {current && !picked && (
        <div className="checks">
          <label>
            <input
              type="checkbox"
              name="remove_photo"
              checked={removing}
              onChange={(event) => setRemoving(event.target.checked)}
            />
            Remove the photo
          </label>
        </div>
      )}
    </div>
  );
}
