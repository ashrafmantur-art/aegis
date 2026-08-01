"use client";

import Link from "next/link";
import dynamic from "next/dynamic";
import { motion } from "framer-motion";
import {
  Fingerprint,
  Binary,
  Radar,
  FileSearch,
  Network,
  ArrowRight,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Logo, BRAND_NAME } from "@/components/brand/logo";

const ThreatCore3D = dynamic(
  () => import("@/components/background/threat-core-3d").then((m) => m.ThreatCore3D),
  { ssr: false },
);

const FAMILIES = [
  "Trojan", "Virus", "Spyware", "Rootkit", "Backdoor", "Ransomware",
  "Downloader", "Dropper", "Botnet", "Keylogger", "Adware", "Cryptominer",
];

const PIPELINE = [
  {
    icon: Fingerprint,
    title: "Identity & hashing",
    body: "MD5, SHA1, and SHA256 computed the moment a file lands, before anything else runs.",
  },
  {
    icon: Binary,
    title: "Static structure",
    body: "PE headers, sections, imports, compiler fingerprint, entropy, and embedded strings, parsed with pefile and LIEF.",
  },
  {
    icon: Radar,
    title: "YARA & heuristics",
    body: "Pattern-matched against a YARA ruleset for packers, injection APIs, ransom-note strings, and dropper indicators.",
  },
  {
    icon: FileSearch,
    title: "ML classification",
    body: "A trained Random Forest / XGBoost model scores the sample against 12 malware families, or a transparent heuristic fallback when no model is loaded.",
  },
  {
    icon: Network,
    title: "MITRE ATT&CK mapping",
    body: "Every verdict is tied back to the techniques it exhibits, not just a label.",
  },
];

export default function LandingPage() {
  return (
    <div className="relative min-h-screen overflow-x-hidden bg-void">
      {/* --- Nav --- */}
      <header className="relative z-20 flex items-center justify-between px-6 py-5 md:px-12">
        <Logo size="md" />
        <nav className="flex items-center gap-3">
          <Link href="/login">
            <Button variant="ghost" size="sm">Sign in</Button>
          </Link>
          <Link href="/register">
            <Button size="sm">Get started</Button>
          </Link>
        </nav>
      </header>

      {/* --- Hero --- */}
      <section className="relative">
        <div className="pointer-events-none absolute inset-0 -z-10">
          <div className="absolute right-[-10%] top-[-5%] h-[600px] w-[600px] opacity-90 md:right-[2%]">
            <ThreatCore3D className="h-full w-full" />
          </div>
        </div>

        <div className="mx-auto grid max-w-6xl grid-cols-1 gap-10 px-6 pb-24 pt-10 md:grid-cols-2 md:px-12 md:pt-24">
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6 }}
          >
            <span className="inline-flex items-center gap-2 rounded-full border border-line bg-abyss-2/60 px-3 py-1 text-xs font-medium text-haze">
              <span className="h-1.5 w-1.5 rounded-full bg-spectre animate-pulse-glow" />
              Static analysis engine · 12 malware families
            </span>
            <h1 className="mt-6 font-display text-4xl font-bold leading-[1.1] text-mist md:text-5xl">
              Know what a file
              <br />
              <span className="neon-text-gradient">actually is</span> before you run it.
            </h1>
            <p className="mt-5 max-w-lg text-base leading-relaxed text-haze">
              {BRAND_NAME} parses a file&rsquo;s structure the way an analyst would: hashes,
              entropy, PE headers, imports, and embedded strings, then scores it against a
              trained classifier and a YARA ruleset for a family prediction, risk level, and a
              MITRE ATT&CK mapping. No sandbox required.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Link href="/register">
                <Button size="lg">
                  Start scanning <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
              <Link href="/login">
                <Button size="lg" variant="outline">Sign in</Button>
              </Link>
            </div>
          </motion.div>
        </div>
      </section>

      {/* --- Pipeline --- */}
      <section className="relative mx-auto max-w-6xl px-6 pb-24 md:px-12">
        <h2 className="font-display text-2xl font-semibold text-mist">
          One upload, a full forensic pipeline
        </h2>
        <p className="mt-2 max-w-xl text-sm text-haze">
          Every stage below runs against the file you submit and shows up on its own line of the
          report — no step is skipped or simulated.
        </p>
        <div className="mt-8 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {PIPELINE.map((step, i) => (
            <motion.div
              key={step.title}
              initial={{ opacity: 0, y: 12 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, margin: "-60px" }}
              transition={{ duration: 0.4, delay: i * 0.05 }}
              className="glass-panel rounded-2xl p-5"
            >
              <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-xl bg-signal/10">
                <step.icon className="h-5 w-5 text-signal-bright" />
              </div>
              <h3 className="font-display text-sm font-semibold text-mist">{step.title}</h3>
              <p className="mt-1.5 text-sm leading-relaxed text-haze">{step.body}</p>
            </motion.div>
          ))}
        </div>
      </section>

      {/* --- Families --- */}
      <section className="relative mx-auto max-w-6xl px-6 pb-28 md:px-12">
        <div className="glass-panel rounded-2xl p-8">
          <h2 className="font-display text-xl font-semibold text-mist">
            Trained to recognize twelve malware families
          </h2>
          <p className="mt-2 max-w-2xl text-sm text-haze">
            Plus benign. Each family carries its own base risk level and MITRE ATT&CK techniques
            in the report — see the Threat Intelligence page after signing in for the full
            reference.
          </p>
          <div className="mt-6 flex flex-wrap gap-2">
            {FAMILIES.map((f) => (
              <span
                key={f}
                className="rounded-full border border-line bg-abyss-2/60 px-3.5 py-1.5 text-xs font-medium text-mist"
              >
                {f}
              </span>
            ))}
          </div>
        </div>
      </section>

      <footer className="border-t border-line px-6 py-8 text-center text-xs text-haze md:px-12">
        {BRAND_NAME} — static analysis only. Built for academic / portfolio use.
      </footer>
    </div>
  );
}
