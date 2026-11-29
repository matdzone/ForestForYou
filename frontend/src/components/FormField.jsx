// Labelled input of an authentication form.
export default function FormField({ label, value, onChange, ...inputProps }) {
  return (
    <label className="auth-label">
      {label}
      <input
        value={value}
        onChange={(event) => onChange(event.target.value)}
        required
        {...inputProps}
      />
    </label>
  );
}
