"use client";

import Link from "next/link";
import { Button } from "@/components/ui/button";

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-slate-900 to-blue-950 text-white">
      {/* Nav */}
      <nav className="flex items-center justify-between px-8 py-4 border-b border-white/10">
        <h1 className="text-2xl font-bold tracking-tight">
          Meg<span className="text-blue-400">Labs</span>
        </h1>
        <div className="flex gap-3">
          <Link href="/signin">
            <Button variant="ghost" className="text-white hover:bg-white/10">
              Connexion
            </Button>
          </Link>
          <Link href="/signup">
            <Button className="bg-blue-600 hover:bg-blue-700">
              Commencer gratuitement
            </Button>
          </Link>
        </div>
      </nav>

      {/* Hero */}
      <section className="flex flex-col items-center justify-center px-8 py-32 text-center min-h-[calc(100vh-65px)]">
        <div className="inline-flex items-center gap-2 px-4 py-1.5 mb-6 text-sm font-medium rounded-full bg-blue-500/10 text-blue-300 border border-blue-500/20">
          Propulse par des Agents IA
        </div>
        <h2 className="max-w-4xl text-5xl font-bold leading-tight md:text-7xl">
          Vos donnees.{" "}
          <span className="text-transparent bg-clip-text bg-gradient-to-r from-blue-400 to-cyan-300">
            Analysees par l&apos;IA.
          </span>
        </h2>
        <p className="max-w-2xl mt-6 text-lg text-slate-400 md:text-xl">
          MegLabs transforme vos fichiers en rapports complets, modeles
          predictifs et recommandations actionnables — sans code, en quelques
          minutes.
        </p>
        <div className="flex gap-4 mt-10">
          <Link href="/signup">
            <Button size="lg" className="bg-blue-600 hover:bg-blue-700 text-base px-8">
              Essayer gratuitement
            </Button>
          </Link>
        </div>
      </section>
    </div>
  );
}
