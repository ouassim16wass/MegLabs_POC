"use client";

import Link from "next/link";
import { Button } from "@/components/ui/button";

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-slate-900 to-blue-950 text-white">
      {/* Nav */}
      <nav className="flex items-center justify-between px-8 py-4 border-b border-white/10">
        <h1 className="text-2xl font-bold tracking-tight">
          Data<span className="text-blue-400">Vox</span>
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
      <section className="flex flex-col items-center justify-center px-8 py-32 text-center">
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
          DataVox transforme vos fichiers en rapports complets, modeles
          predictifs et recommandations actionnables — sans code, en quelques
          minutes.
        </p>
        <div className="flex gap-4 mt-10">
          <Link href="/signup">
            <Button size="lg" className="bg-blue-600 hover:bg-blue-700 text-base px-8">
              Essayer gratuitement
            </Button>
          </Link>
          <Button size="lg" variant="outline" className="text-base px-8 border-white/20 hover:bg-white/5">
            Voir la demo
          </Button>
        </div>
      </section>

      {/* Features */}
      <section className="px-8 py-24 border-t border-white/10">
        <div className="max-w-6xl mx-auto">
          <h3 className="text-3xl font-bold text-center mb-16">
            Tout ce qu&apos;un data scientist fait.{" "}
            <span className="text-slate-400">Automatiquement.</span>
          </h3>
          <div className="grid gap-8 md:grid-cols-3">
            {[
              {
                title: "Upload & Profiling Auto",
                desc: "Deposez vos CSV/Excel. L'IA detecte les types, profile chaque colonne, et evalue la qualite de vos donnees en secondes.",
              },
              {
                title: "Chat Analytique",
                desc: "Posez vos questions en francais. L'IA genere le SQL, execute l'analyse, et explique les resultats avec des graphiques.",
              },
              {
                title: "Machine Learning",
                desc: "Classification, segmentation, prevision — l'IA choisit le bon modele, l'entraine, et vous explique les resultats.",
              },
              {
                title: "Tests Statistiques",
                desc: "Chaque resultat est valide par des tests (t-test, ANOVA, Chi2) avec des p-values expliquees en langage courant.",
              },
              {
                title: "Rapports Complets",
                desc: "Rapports structures avec resume executif, analyses, recommandations actionnables et export PDF.",
              },
              {
                title: "Agents IA Specialises",
                desc: "6 agents collaborent : Donnees, Analyste, ML, Visualisation, Redacteur, et un Orchestrateur central.",
              },
            ].map((f, i) => (
              <div
                key={i}
                className="p-6 rounded-xl bg-white/5 border border-white/10 hover:border-blue-500/30 transition"
              >
                <h4 className="text-lg font-semibold mb-2">{f.title}</h4>
                <p className="text-sm text-slate-400">{f.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Pricing */}
      <section className="px-8 py-24 border-t border-white/10">
        <div className="max-w-5xl mx-auto text-center">
          <h3 className="text-3xl font-bold mb-16">Tarifs</h3>
          <div className="grid gap-6 md:grid-cols-4">
            {[
              { name: "Starter", price: "49", target: "Freelance", features: ["1 workspace", "5 datasets", "Rapports PDF", "ML standards"] },
              { name: "Business", price: "149", target: "PME / Equipes", features: ["5 workspaces", "Datasets illimites", "Tous les ML", "Alertes"], popular: true },
              { name: "Cabinet", price: "399", target: "Cabinets de conseil", features: ["Workspaces illimites", "White-label", "API access", "Support prioritaire"] },
              { name: "Enterprise", price: "Sur devis", target: "Grandes orgs", features: ["On-premise", "SLA garanti", "Integrations custom", "Equipe dediee"] },
            ].map((p, i) => (
              <div
                key={i}
                className={`p-6 rounded-xl border ${
                  p.popular
                    ? "bg-blue-600/10 border-blue-500/40"
                    : "bg-white/5 border-white/10"
                }`}
              >
                {p.popular && (
                  <div className="text-xs font-semibold text-blue-400 mb-2 uppercase">
                    Populaire
                  </div>
                )}
                <h4 className="text-lg font-bold">{p.name}</h4>
                <p className="text-sm text-slate-400 mb-3">{p.target}</p>
                <div className="text-3xl font-bold mb-4">
                  {p.price.includes("devis") ? p.price : `${p.price}\u20AC`}
                  {!p.price.includes("devis") && (
                    <span className="text-sm text-slate-400 font-normal">/mois</span>
                  )}
                </div>
                <ul className="text-sm text-slate-300 space-y-2 text-left">
                  {p.features.map((f, j) => (
                    <li key={j}>&#10003; {f}</li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="px-8 py-8 border-t border-white/10 text-center text-sm text-slate-500">
        DataVox &copy; 2025 — Intelligence Analytique Augmentee par Agents IA
      </footer>
    </div>
  );
}
