"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import { ArrowRight, Github, Instagram, Linkedin } from "lucide-react";
import { ScrollEnergyBackground } from "@/components/landing/ScrollEnergyBackground";
import { useTransitionStore } from "@/stores/transitionStore";

type MiniScenarioKey = "heatwave" | "solar_drop" | "ev_surge";

const MINI_SCENARIOS: Record<
  MiniScenarioKey,
  {
    label: string;
    demandMw: string;
    solarMw: string;
    batteryAction: string;
    minVoltagePu: string;
    status: string;
    note: string;
  }
> = {
  heatwave: {
    label: "Heatwave (+8°C)",
    demandMw: "5.42 MW (+24%)",
    solarMw: "1.48 MW",
    batteryAction: "Discharge 640 kW",
    minVoltagePu: "0.961 p.u.",
    status: "COORDINATED",
    note: "Cooling load rises across Residential & Commercial zones; BESS discharges to hold tail-bus voltage above 0.95 p.u.",
  },
  solar_drop: {
    label: "Solar Generation Drop (-40%)",
    demandMw: "4.38 MW",
    solarMw: "0.89 MW (-40%)",
    batteryAction: "Discharge 510 kW",
    minVoltagePu: "0.964 p.u.",
    status: "COORDINATED",
    note: "Sudden cloud cover attenuates rooftop PV; storage and grid import rebalance net feeder power flow.",
  },
  ev_surge: {
    label: "EV Charging Surge (+60%)",
    demandMw: "5.15 MW (+18%)",
    solarMw: "1.42 MW",
    batteryAction: "Discharge 480 kW + Shift 220 kW Flex EV",
    minVoltagePu: "0.958 p.u.",
    status: "COORDINATED",
    note: "Flexible EV sessions defer within departure windows while BESS shaves the evening feeder peak.",
  },
};

export function LandingPage() {
  const router = useRouter();
  const phase = useTransitionStore((s) => s.phase);
  const startEnterTransition = useTransitionStore(
    (s) => s.startEnterTransition
  );

  const [scrolled, setScrolled] = useState(false);
  const [twinView, setTwinView] = useState<"city" | "engineering">("city");
  const [miniScenario, setMiniScenario] = useState<MiniScenarioKey>("heatwave");

  useEffect(() => {
    router.prefetch("/overview");
  }, [router]);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24);
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  const handleEnterDwello = () => {
    startEnterTransition((route) => router.push(route), "/overview");
  };

  const isCollapsing = phase !== "idle";
  const activeScen = MINI_SCENARIOS[miniScenario];

  return (
    <div className="relative min-h-screen bg-warm-ivory text-deep-graphite overflow-x-hidden">
      <ScrollEnergyBackground />

      {/* Main Content Wrapper that collapses into the Energy Nucleus */}
      <motion.div
        animate={
          isCollapsing
            ? {
                scale: 0.12,
                opacity: 0,
                borderRadius: "48px",
                filter: "blur(3px)",
              }
            : {
                scale: 1,
                opacity: 1,
                borderRadius: "0px",
                filter: "blur(0px)",
              }
        }
        transition={{ duration: 0.55, ease: [0.22, 1, 0.36, 1] }}
        style={{ transformOrigin: "center center" }}
        className="relative z-10"
      >
        {/* SECTION 1 — NAVIGATION */}
        <header
          className={`fixed top-0 inset-x-0 z-40 transition-colors duration-200 ${
            scrolled
              ? "bg-warm-ivory/90 backdrop-blur-sm border-b border-neutral-border"
              : "bg-transparent"
          }`}
        >
          <div className="max-w-[1280px] mx-auto px-6 h-16 flex items-center justify-between">
            <a href="#top" className="flex items-center gap-2.5">
              <svg width="20" height="20" viewBox="0 0 20 20" fill="none" aria-hidden="true">
                <circle cx="10" cy="10" r="2.4" fill="#284A63" />
                <ellipse
                  cx="10"
                  cy="10"
                  rx="8.5"
                  ry="3.4"
                  stroke="#7899B5"
                  strokeWidth="1.2"
                  transform="rotate(-24 10 10)"
                />
                <ellipse
                  cx="10"
                  cy="10"
                  rx="8.5"
                  ry="3.4"
                  stroke="#8BA994"
                  strokeWidth="1.2"
                  transform="rotate(36 10 10)"
                />
              </svg>
              <span className="text-[16px] font-medium tracking-tight">
                DWELLO
              </span>
            </a>

            <nav className="hidden md:flex items-center gap-7 text-[13px] font-medium text-muted-grey">
              <a href="#about" className="hover:text-deep-graphite transition-colors">
                About
              </a>
              <a href="#technology" className="hover:text-deep-graphite transition-colors">
                Technology
              </a>
              <a href="#digital-twin" className="hover:text-deep-graphite transition-colors">
                Digital Twin
              </a>
              <a href="#research" className="hover:text-deep-graphite transition-colors">
                Research
              </a>
              <a href="#vision" className="hover:text-deep-graphite transition-colors">
                Vision
              </a>
            </nav>

            <button
              type="button"
              disabled={phase !== "idle"}
              onClick={handleEnterDwello}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-[6px] bg-primary-30 text-clean-white text-[13px] font-medium hover:bg-primary-40 transition-colors disabled:opacity-60"
            >
              <span>Enter DWELLO</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </header>

        {/* SECTION 2 — HERO */}
        <section
          id="top"
          className="min-h-[92vh] max-w-[1280px] mx-auto px-6 pt-32 pb-20 flex flex-col justify-center"
        >
          <div className="max-w-3xl space-y-6">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-soft-warm-grey border border-neutral-border text-[11px] font-mono uppercase tracking-[0.6px] text-primary-30">
              <span className="w-1.5 h-1.5 rounded-full bg-sage-green" />
              Adaptive Urban Energy Intelligence
            </div>

            <h1 className="text-[40px] sm:text-[56px] leading-[1.08] font-medium tracking-[-1.2px] text-deep-graphite">
              Cities are alive.
              <br />
              Their energy should be intelligent.
            </h1>

            <p className="text-[17px] sm:text-[19px] leading-[1.6] text-muted-grey max-w-2xl">
              DWELLO is an adaptive urban energy intelligence platform that
              studies how cities consume, generate, store and distribute
              electricity — and explores how intelligent coordination can make
              energy systems more responsive.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-2">
              <button
                type="button"
                disabled={phase !== "idle"}
                onClick={handleEnterDwello}
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-[6px] bg-primary-30 text-clean-white text-[14px] font-medium hover:bg-primary-40 transition-colors disabled:opacity-60"
              >
                <span>Enter DWELLO</span>
                <ArrowRight className="w-4 h-4" />
              </button>
              <a
                href="#about"
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-[6px] bg-clean-white border border-neutral-border text-deep-graphite text-[14px] font-medium hover:bg-soft-warm-grey transition-colors"
              >
                Explore DWELLO
              </a>
            </div>
          </div>
        </section>

        {/* SECTION 3 — THE LIVING CITY */}
        <section
          id="about"
          className="max-w-[1280px] mx-auto px-6 py-24 border-t border-neutral-border grid grid-cols-1 lg:grid-cols-12 gap-12 items-center"
        >
          <div className="lg:col-span-5 space-y-4">
            <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
              01 · The Living City
            </div>
            <h2 className="text-[30px] sm:text-[36px] font-medium tracking-[-0.6px]">
              Urban demand shifts every hour.
            </h2>
            <p className="text-[15px] leading-[1.65] text-muted-grey">
              Residential neighbourhoods peak in the evening, commercial
              districts surge during business hours, and industrial feeders
              follow shift schedules. DWELLO models each zone separately with
              temporally correlated dynamics rather than static averages.
            </p>
          </div>

          <div className="lg:col-span-7 bg-clean-white border border-neutral-border rounded-[8px] p-6">
            <svg viewBox="0 0 640 220" className="w-full h-52" role="img" aria-label="Living city energy zones">
              <line x1="60" y1="180" x2="580" y2="180" stroke="#E2E5E3" strokeWidth="1.5" />
              {/* Residential */}
              <rect x="90" y="110" width="80" height="70" fill="#EFEEE8" stroke="#7899B5" strokeWidth="1.5" />
              <text x="130" y="200" textAnchor="middle" fontSize="11" fontFamily="IBM Plex Mono, monospace" fill="#546069">RESIDENTIAL</text>
              {/* Commercial */}
              <rect x="275" y="65" width="90" height="115" fill="#E6F2FF" stroke="#284A63" strokeWidth="1.5" />
              <text x="320" y="200" textAnchor="middle" fontSize="11" fontFamily="IBM Plex Mono, monospace" fill="#284A63">COMMERCIAL</text>
              {/* Industrial */}
              <rect x="460" y="85" width="100" height="95" fill="#EFEEE8" stroke="#8BA994" strokeWidth="1.5" />
              <text x="510" y="200" textAnchor="middle" fontSize="11" fontFamily="IBM Plex Mono, monospace" fill="#314D3C">INDUSTRIAL</text>
              {/* Animated Energy Connections */}
              <path d="M 170 140 Q 220 95 275 120" fill="none" stroke="#7899B5" strokeWidth="1.5" strokeDasharray="4 4" />
              <path d="M 365 120 Q 412 85 460 125" fill="none" stroke="#8BA994" strokeWidth="1.5" strokeDasharray="4 4" />
            </svg>
          </div>
        </section>

        {/* SECTION 4 — HOW DWELLO WORKS */}
        <section
          id="technology"
          className="max-w-[1280px] mx-auto px-6 py-24 border-t border-neutral-border space-y-10"
        >
          <div className="max-w-2xl space-y-3">
            <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
              02 · Intelligence Pipeline
            </div>
            <h2 className="text-[30px] sm:text-[36px] font-medium tracking-[-0.6px]">
              Observe. Understand. Predict. Coordinate. Adapt.
            </h2>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
            {[
              {
                step: "OBSERVE",
                desc: "Ingests weather, zone demand, solar PV, battery SOC, and EV fleet state.",
              },
              {
                step: "UNDERSTAND",
                desc: "Updates the graph Digital Twin and detects persistent behavioural drift.",
              },
              {
                step: "PREDICT",
                desc: "Forecasts +300s demand and solar generation with calibrated uncertainty.",
              },
              {
                step: "COORDINATE",
                desc: "Synthesizes battery, EV, and grid proposals via 9 specialized agents.",
              },
              {
                step: "ADAPT",
                desc: "Validates schedules against AC power-flow constraints before execution.",
              },
            ].map((item) => (
              <div
                key={item.step}
                className="bg-clean-white border border-neutral-border rounded-[8px] p-5 space-y-2"
              >
                <div className="font-mono text-[12px] font-medium text-primary-30">
                  {item.step}
                </div>
                <p className="text-[13px] leading-[1.55] text-muted-grey">
                  {item.desc}
                </p>
              </div>
            ))}
          </div>
        </section>

        {/* SECTION 5 — DIGITAL TWIN */}
        <section
          id="digital-twin"
          className="max-w-[1280px] mx-auto px-6 py-24 border-t border-neutral-border space-y-8"
        >
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
            <div className="space-y-2 max-w-2xl">
              <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
                03 · Digital Twin
              </div>
              <h2 className="text-[30px] sm:text-[36px] font-medium tracking-[-0.6px]">
                A city, represented as a living energy system.
              </h2>
            </div>

            <div className="inline-flex rounded-[6px] border border-neutral-border bg-clean-white p-1 self-start">
              <button
                type="button"
                onClick={() => setTwinView("city")}
                className={`px-3 py-1.5 rounded-[4px] text-[12px] font-medium ${
                  twinView === "city"
                    ? "bg-primary-30 text-clean-white"
                    : "text-muted-grey"
                }`}
              >
                City View
              </button>
              <button
                type="button"
                onClick={() => setTwinView("engineering")}
                className={`px-3 py-1.5 rounded-[4px] text-[12px] font-medium ${
                  twinView === "engineering"
                    ? "bg-primary-30 text-clean-white"
                    : "text-muted-grey"
                }`}
              >
                Engineering View
              </button>
            </div>
          </div>

          <div className="bg-clean-white border border-neutral-border rounded-[8px] p-6">
            {twinView === "city" ? (
              <div className="grid grid-cols-1 md:grid-cols-3 gap-6 text-[13px]">
                <div className="p-4 bg-warm-ivory rounded-[6px] border border-neutral-border space-y-1">
                  <div className="font-mono text-[11px] text-muted-grey">ZONE 01</div>
                  <div className="font-medium">Residential District</div>
                  <div className="text-muted-grey">Rooftop Solar · BESS · EV Hub · Feeder Buses 1–11</div>
                </div>
                <div className="p-4 bg-warm-ivory rounded-[6px] border border-neutral-border space-y-1">
                  <div className="font-mono text-[11px] text-muted-grey">ZONE 02</div>
                  <div className="font-medium">Commercial Core</div>
                  <div className="text-muted-grey">Rooftop Solar · BESS · EV Hub · Feeder Buses 12–21</div>
                </div>
                <div className="p-4 bg-warm-ivory rounded-[6px] border border-neutral-border space-y-1">
                  <div className="font-mono text-[11px] text-muted-grey">ZONE 03</div>
                  <div className="font-medium">Industrial Corridor</div>
                  <div className="text-muted-grey">Rooftop Solar · BESS · EV Hub · Feeder Buses 22–32</div>
                </div>
              </div>
            ) : (
              <div className="space-y-2">
                <div className="text-[12px] font-mono text-muted-grey">
                  IEEE 33-BUS RADIAL DISTRIBUTION SCHEMATIC · 12.66 kV NOMINAL
                </div>
                <svg viewBox="0 0 680 110" className="w-full h-28" role="img" aria-label="Engineering schematic preview">
                  <line x1="30" y1="55" x2="640" y2="55" stroke="#7899B5" strokeWidth="2" />
                  <line x1="120" y1="55" x2="120" y2="90" stroke="#8BA994" strokeWidth="1.8" />
                  <line x1="120" y1="90" x2="260" y2="90" stroke="#8BA994" strokeWidth="1.8" />
                  <line x1="280" y1="55" x2="280" y2="20" stroke="#284A63" strokeWidth="1.8" />
                  <line x1="280" y1="20" x2="450" y2="20" stroke="#284A63" strokeWidth="1.8" />
                  {[30, 120, 200, 280, 360, 440, 520, 600, 640].map((x, idx) => (
                    <circle key={x} cx={x} cy={55} r={5} fill={idx === 0 ? "#26323A" : "#6D9D80"} />
                  ))}
                </svg>
              </div>
            )}
          </div>
        </section>

        {/* SECTION 6 & 7 — PREDICTIVE INTELLIGENCE & ADAPTIVE COORDINATION */}
        <section className="max-w-[1280px] mx-auto px-6 py-24 border-t border-neutral-border grid grid-cols-1 md:grid-cols-2 gap-8">
          <div className="bg-clean-white border border-neutral-border rounded-[8px] p-6 space-y-3">
            <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
              04 · Predictive Intelligence
            </div>
            <h3 className="text-[22px] font-medium">
              Calibrated forecasts, never guessed confidence.
            </h3>
            <p className="text-[14px] leading-[1.6] text-muted-grey">
              DWELLO tracks residual errors between twin predictions and
              observations, computes 95% uncertainty intervals, and validates
              candidate model recalibrations on 30% chronological holdout data
              before promotion.
            </p>
          </div>

          <div className="bg-clean-white border border-neutral-border rounded-[8px] p-6 space-y-3">
            <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
              05 · Adaptive Coordination
            </div>
            <h3 className="text-[22px] font-medium">
              Physics-bounded resource scheduling.
            </h3>
            <p className="text-[14px] leading-[1.6] text-muted-grey">
              Electricity cannot be invented or arbitrarily redirected. Every
              battery, solar, and flexible EV schedule must satisfy power
              balance, SOC limits, departure windows, and AC feeder voltage and
              thermal limits.
            </p>
          </div>
        </section>

        {/* SECTION 8 — AUTONOMOUS GRID RESEARCH (MINIATURE SCENARIO DEMO) */}
        <section
          id="research"
          className="max-w-[1280px] mx-auto px-6 py-24 border-t border-neutral-border space-y-8"
        >
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
            <div className="space-y-2 max-w-2xl">
              <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
                06 · Autonomous Grid Research · Simulated Demonstration
              </div>
              <h2 className="text-[30px] sm:text-[36px] font-medium tracking-[-0.6px]">
                What if a grid could anticipate change?
              </h2>
            </div>

            <span className="font-mono text-[11px] px-2.5 py-1 rounded-full bg-soft-warm-grey border border-neutral-border text-muted-grey self-start">
              SIMULATION MODEL · NOT LIVE UTILITY DATA
            </span>
          </div>

          <div className="bg-clean-white border border-neutral-border rounded-[8px] p-6 space-y-6">
            <div className="flex flex-wrap gap-2">
              {(Object.keys(MINI_SCENARIOS) as MiniScenarioKey[]).map((key) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => setMiniScenario(key)}
                  className={`px-3.5 py-2 rounded-[6px] text-[13px] font-medium border transition-colors ${
                    miniScenario === key
                      ? "bg-primary-30 text-clean-white border-primary-30"
                      : "bg-warm-ivory text-deep-graphite border-neutral-border hover:bg-soft-warm-grey"
                  }`}
                >
                  {MINI_SCENARIOS[key].label}
                </button>
              ))}
            </div>

            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 font-mono">
              <div className="p-4 bg-warm-ivory rounded-[6px] border border-neutral-border">
                <div className="text-[11px] text-muted-grey">CITY DEMAND</div>
                <div className="text-[16px] font-medium mt-1">{activeScen.demandMw}</div>
              </div>
              <div className="p-4 bg-warm-ivory rounded-[6px] border border-neutral-border">
                <div className="text-[11px] text-muted-grey">SOLAR OUTPUT</div>
                <div className="text-[16px] font-medium mt-1">{activeScen.solarMw}</div>
              </div>
              <div className="p-4 bg-warm-ivory rounded-[6px] border border-neutral-border">
                <div className="text-[11px] text-muted-grey">AUTONOMOUS ACTION</div>
                <div className="text-[14px] font-medium mt-1 text-primary-30">
                  {activeScen.batteryAction}
                </div>
              </div>
              <div className="p-4 bg-warm-ivory rounded-[6px] border border-neutral-border">
                <div className="text-[11px] text-muted-grey">MIN BUS VOLTAGE</div>
                <div className="text-[16px] font-medium mt-1 text-secondary-30">
                  {activeScen.minVoltagePu}
                </div>
              </div>
            </div>

            <p className="text-[13px] text-muted-grey">{activeScen.note}</p>
          </div>
        </section>

        {/* SECTION 9 — RESEARCH AND FUTURE VISION */}
        <section
          id="vision"
          className="max-w-[1280px] mx-auto px-6 py-24 border-t border-neutral-border grid grid-cols-1 md:grid-cols-2 gap-10"
        >
          <div className="space-y-3">
            <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
              07 · Current Research Scope (V1)
            </div>
            <h3 className="text-[24px] font-medium">Built and testable today.</h3>
            <ul className="space-y-2 text-[14px] text-muted-grey">
              <li>• Urban energy modelling &amp; AR(1) stochastic demand</li>
              <li>• Graph-based Digital Twin with behavioural drift detection</li>
              <li>• Multi-agent forecasting &amp; IEEE 33-bus AC power-flow validation</li>
              <li>• Reproducible controller benchmarking &amp; Grid Stress Tests</li>
            </ul>
          </div>

          <div className="space-y-3">
            <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
              08 · Long-Term Vision (Future Stages)
            </div>
            <h3 className="text-[24px] font-medium">
              Toward an Adaptive Grid Intelligence Platform.
            </h3>
            <ul className="space-y-2 text-[14px] text-muted-grey">
              <li>• Utility-grade decision support &amp; congestion management</li>
              <li>• Interoperable DER coordination across authorized aggregators</li>
              <li>• Bounded autonomous operations under operator &amp; protection oversight</li>
            </ul>
          </div>
        </section>

        {/* SECTION 10 — FOUNDER SECTION & FOOTER */}
        <footer className="border-t border-neutral-border bg-soft-warm-grey">
          <div className="max-w-[1280px] mx-auto px-6 py-20 space-y-12">
            <div className="max-w-2xl space-y-4">
              <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
                Founder
              </div>
              <h2 className="text-[28px] sm:text-[34px] font-medium tracking-[-0.5px]">
                Built by curiosity. Driven by a slightly unreasonable ambition.
              </h2>
              <div className="space-y-1">
                <div className="text-[16px] font-medium text-deep-graphite">
                  Abhinav Khuntia
                </div>
                <div className="text-[13px] font-mono text-primary-30">
                  Founder &amp; Builder, DWELLO
                </div>
              </div>
              <p className="text-[14px] leading-[1.65] text-muted-grey">
                Currently studying Chemical Engineering and voluntarily making
                life more complicated by exploring electrical grids, artificial
                intelligence, control systems and approximately 47 other things.
              </p>
              <p className="text-[13px] italic text-muted-grey">
                One engineering degree wasn&apos;t enough, apparently.
              </p>

              <div className="flex items-center gap-4 pt-2">
                <a
                  href="https://github.com/abhinavkhuntia404"
                  target="_blank"
                  rel="noopener noreferrer"
                  aria-label="Abhinav Khuntia on GitHub"
                  className="inline-flex items-center gap-1.5 text-[13px] text-deep-graphite hover:text-primary-30"
                >
                  <Github className="w-4 h-4" />
                  <span>GitHub</span>
                </a>
                <a
                  href="https://www.instagram.com/_abhinavkhuntia_/"
                  target="_blank"
                  rel="noopener noreferrer"
                  aria-label="Abhinav Khuntia on Instagram"
                  className="inline-flex items-center gap-1.5 text-[13px] text-deep-graphite hover:text-primary-30"
                >
                  <Instagram className="w-4 h-4" />
                  <span>Instagram</span>
                </a>
                <a
                  href="https://www.linkedin.com/in/abhinav-khuntia-8407172a7/"
                  target="_blank"
                  rel="noopener noreferrer"
                  aria-label="Abhinav Khuntia on LinkedIn"
                  className="inline-flex items-center gap-1.5 text-[13px] text-deep-graphite hover:text-primary-30"
                >
                  <Linkedin className="w-4 h-4" />
                  <span>LinkedIn</span>
                </a>
              </div>
            </div>

            <div className="pt-8 border-t border-neutral-border flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 text-[12px] text-muted-grey">
              <span>Designed and built by Abhinav Khuntia with love.</span>
              <button
                type="button"
                onClick={handleEnterDwello}
                className="font-mono text-primary-30 hover:underline"
              >
                Enter DWELLO Control Room →
              </button>
            </div>
          </div>
        </footer>
      </motion.div>
    </div>
  );
}
