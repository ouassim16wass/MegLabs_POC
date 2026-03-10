import Link from "next/link";

export default function NotFound() {
  return (
    <div className="min-h-screen bg-slate-950 flex items-center justify-center">
      <div className="text-center space-y-4">
        <h1 className="text-6xl font-bold text-slate-700">404</h1>
        <h2 className="text-xl font-semibold text-white">Page introuvable</h2>
        <p className="text-slate-400 text-sm max-w-md">
          La page que vous recherchez n&apos;existe pas ou a ete deplacee.
        </p>
        <div className="flex gap-3 justify-center pt-4">
          <Link
            href="/dashboard"
            className="px-6 py-2.5 bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium rounded-lg transition"
          >
            Retour au dashboard
          </Link>
          <Link
            href="/"
            className="px-6 py-2.5 bg-slate-800 hover:bg-slate-700 text-slate-300 text-sm font-medium rounded-lg transition"
          >
            Page d&apos;accueil
          </Link>
        </div>
      </div>
    </div>
  );
}
