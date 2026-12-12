import { Link } from "react-router";
export default function NotFound() {
  return (
    <main className="grid min-h-screen place-items-center bg-paper p-6 text-center">
      <div>
        <p className="eyebrow">404 · Route not found</p>
        <h1 className="mt-4 text-4xl font-semibold tracking-tight">
          This workspace does not exist.
        </h1>
        <Link
          to="/"
          className="mt-7 inline-flex rounded-full bg-ink px-6 py-3 text-xs font-semibold text-white"
        >
          Return to overview
        </Link>
      </div>
    </main>
  );
}
