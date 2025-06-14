import type { College } from "../api/types";
import { Field } from "./ui";

export function CollegeSelect({
  colleges,
  initial,
  error,
}: {
  colleges: College[];
  initial?: number;
  error?: string;
}) {
  return (
    <Field label="College (optional)" error={error}>
      {(props) => (
        // The key applies the saved college once the options have loaded.
        <select {...props} key={colleges.length} name="college_id" defaultValue={initial ?? ""}>
          <option value="">Not set</option>
          {colleges.map((college) => (
            <option key={college.id} value={college.id}>
              {college.name}, {college.city}
            </option>
          ))}
        </select>
      )}
    </Field>
  );
}
