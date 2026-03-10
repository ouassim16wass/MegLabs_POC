"use client";

import { useEffect } from "react";

export default function Error({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error("Application error:", error);
  }, [error]);

  return (
    <div className="min-h-screen bg-slate-950 flex items-center justify-center">
      <div className="text-center space-y-4">
        <h1 className="text-6xl font-bold text-red-500/50">500</h1>
        <h2 className="text-xl font-semibold text-white">Une erreur est survenue</h2>
        <p className="text-slate-400 text-sm max-w-md">
          {error.message || "Une erreur inattendue s'est produite. Veuillez reessayer."}
        </p>
        <div className="flex gap-3 justify-center pt-4">
          <button
            onClick={reset}
            className="px-6 py-2.5 bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium rounded-lg transition"
          >
            Reessayer
          </button>
          <a
            href="/dashboard"
            className="px-6 py-2.5 bg-slate-800 hover:bg-slate-700 text-slate-300 text-sm font-medium rounded-lg transition"
          >
            Retour au dashboard
          </a>
        </div>
      </div>
    </div>
  );
}
