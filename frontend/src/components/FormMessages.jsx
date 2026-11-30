export default function FormMessages({ error, success }) {
  return (
    <>
      {error && (
        <div className="form-message error" role="alert">
          {error}
        </div>
      )}
      {success && (
        <div className="form-message success" role="status">
          {success}
        </div>
      )}
    </>
  );
}
