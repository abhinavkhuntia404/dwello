"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  Building2,
  CloudSun,
  Cpu,
  FlaskConical,
  Gauge,
  HeartPulse,
  Menu,
  Network,
  Pause,
  Play,
  RotateCcw,
  Settings,
  ShieldCheck,
  SkipForward,
  SlidersHorizontal,
  X,
} from "lucide-react";
import { useSimulationStore } from "@/stores/simulationStore";
import { useSimulationSocket } from "@/hooks/useSimulationSocket";

const NAV_ITEMS = [
  { href: "/overview", label: "Overview", icon: Activity },
  { href: "/city-twin", label: "City Twin", icon: Building2 },
  { href: "/grid", label: "Grid", icon: Network },
  { href: "/scenarios", label: "Scenario Studio", icon: SlidersHorizontal },
  { href: "/automation", label: "Automation", icon: ShieldCheck },
  { href: "/agents", label: "Intelligence", icon: Cpu },
  { href: "/weather", label: "Weather", icon: CloudSun },
  { href: "/behaviour", label: "Behaviour", icon: Gauge },
  { href: "/research", label: "Research", icon: FlaskConical },
  { href: "/asset-health", label: "Asset Health", icon: HeartPulse },
  { href: "/settings", label: "Settings", icon: Settings },
];

const SPEEDS = [1, 5, 10, 30, 60];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const {
    simulation,
    wsConnected,
    backendHealth,
    healthError,
    actionPending,
    refreshHealth,
    initOrAttachSimulation,
    start,
    pause,
    step,
    reset,
    setSpeed,
  } = useSimulationStore();

  useEffect(() => {
    void refreshHealth();
    void initOrAttachSimulation();
  }, [refreshHealth, initOrAttachSimulation]);

  // Auto-retry connection if backend is still booting when dashboard opens
  useEffect(() => {
    if (backendHealth && simulation) return;
    const timer = setInterval(() => {
      if (!useSimulationStore.getState().backendHealth) {
        void refreshHealth();
      }
      if (!useSimulationStore.getState().simulation) {
        void initOrAttachSimulation();
      }
    }, 2500);
    return () => clearInterval(timer);
  }, [backendHealth, simulation, refreshHealth, initOrAttachSimulation]);

  useSimulationSocket(simulation?.id);

  const isRunning = simulation?.status === "running";
  const systemHealthLabel = backendHealth
    ? wsConnected
      ? "LIVE WS"
      : backendHealth.database_connected
        ? "BACKEND ONLINE"
        : "DB DEGRADED"
    : healthError
      ? "BACKEND OFFLINE"
      : "CHECKING";

  const systemHealthDot = backendHealth?.database_connected
    ? "bg-muted-green"
    : healthError
      ? "bg-muted-red"
      : "bg-subdued-amber";

  return (
    <div className="min-h-screen flex bg-warm-ivory text-deep-graphite">
      {/* Desktop Left Navigation Rail (228px) */}
      <aside className="hidden lg:flex lg:w-[228px] lg:flex-col lg:fixed lg:inset-y-0 bg-soft-warm-grey border-r border-neutral-border">
        <div className="h-12 px-4 flex items-center justify-between border-b border-neutral-border">
          <Link href="/" className="flex items-center gap-2 hover:opacity-80">
            <span className="inline-block w-2 h-2 rounded-full bg-primary-30" />
            <span className="text-[15px] font-medium tracking-tight text-deep-graphite">
              DWELLO
            </span>
          </Link>
          <span className="font-mono text-[11px] text-muted-grey">v0.2</span>
        </div>

        <nav className="flex-1 px-2.5 py-3 space-y-0.5 overflow-y-auto">
          {NAV_ITEMS.map((item) => {
            const active = pathname === item.href;
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-2.5 px-2.5 py-1.5 rounded-[6px] text-[13px] font-medium transition-colors duration-150 ${
                  active
                    ? "bg-clean-white text-primary-30 border border-neutral-border"
                    : "text-muted-grey hover:text-deep-graphite hover:bg-warm-ivory"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" strokeWidth={1.75} />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="p-3 border-t border-neutral-border text-[11px] text-muted-grey space-y-1">
          <div className="uppercase tracking-[0.6px] font-medium">
            Environment
          </div>
          <div className="font-mono text-deep-graphite">SIMULATION-ONLY</div>
        </div>
      </aside>

      {/* Mobile Navigation Drawer */}
      {mobileNavOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-deep-graphite/30"
            onClick={() => setMobileNavOpen(false)}
          />
          <aside className="relative w-64 max-w-full bg-soft-warm-grey border-r border-neutral-border flex flex-col z-10">
            <div className="h-12 px-4 flex items-center justify-between border-b border-neutral-border">
              <span className="text-[15px] font-medium">DWELLO</span>
              <button
                type="button"
                onClick={() => setMobileNavOpen(false)}
                className="p-1 text-muted-grey hover:text-deep-graphite"
                aria-label="Close navigation"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <nav className="flex-1 p-2.5 space-y-0.5 overflow-y-auto">
              {NAV_ITEMS.map((item) => {
                const active = pathname === item.href;
                const Icon = item.icon;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={() => setMobileNavOpen(false)}
                    className={`flex items-center gap-2.5 px-2.5 py-2 rounded-[6px] text-[13px] font-medium ${
                      active
                        ? "bg-clean-white text-primary-30 border border-neutral-border"
                        : "text-muted-grey hover:text-deep-graphite"
                    }`}
                  >
                    <Icon className="w-4 h-4 shrink-0" strokeWidth={1.75} />
                    <span>{item.label}</span>
                  </Link>
                );
              })}
            </nav>
          </aside>
        </div>
      )}

      {/* Main Column */}
      <div className="flex-1 lg:pl-[228px] flex flex-col min-w-0">
        {/* Persistent Top Simulation Toolbar (48px) */}
        <header className="h-12 sticky top-0 z-30 bg-clean-white border-b border-neutral-border px-4 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileNavOpen(true)}
              className="lg:hidden p-1.5 rounded-[6px] border border-neutral-border text-deep-graphite"
              aria-label="Open navigation"
            >
              <Menu className="w-4 h-4" />
            </button>
            <span className="text-[13px] font-medium text-deep-graphite truncate">
              {simulation?.name ?? "Bengaluru Urban Energy Test"}
            </span>
            <span className="hidden sm:inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-cool-mist border border-neutral-border text-[11px] font-mono text-deep-graphite">
              <span className={`w-1.5 h-1.5 rounded-full ${systemHealthDot}`} />
              {systemHealthLabel}
            </span>
          </div>

          <div className="flex items-center gap-3 text-[12px] font-mono text-muted-grey shrink-0">
            <span className="hidden md:inline">
              STATE:{" "}
              <strong className="text-deep-graphite uppercase">
                {simulation?.status ?? "offline"}
              </strong>
            </span>
            <span className="hidden sm:inline">
              TICK:{" "}
              <strong className="text-deep-graphite">
                {simulation?.tick ?? 0}
              </strong>
            </span>
            <label className="hidden xl:inline-flex items-center gap-1">
              <span>SPEED:</span>
              <select
                value={simulation?.speed_multiplier ?? 1}
                disabled={!simulation}
                onChange={(e) => void setSpeed(Number(e.target.value))}
                className="bg-cool-mist border border-neutral-border rounded-[4px] px-1.5 py-0.5 text-[12px] text-deep-graphite"
                aria-label="Simulation speed"
              >
                {SPEEDS.map((s) => (
                  <option key={s} value={s}>
                    {s}×
                  </option>
                ))}
              </select>
            </label>
            <span className="hidden xl:inline">
              SEED:{" "}
              <strong className="text-deep-graphite">
                {simulation?.seed ?? 20261127}
              </strong>
            </span>
            <span className="hidden md:inline">
              MODE:{" "}
              <strong className="text-primary-30">
                {simulation?.operating_mode ?? "OBSERVE_ONLY"}
              </strong>
            </span>
            <span className="hidden lg:inline">
              EVENTS:{" "}
              <strong className="text-deep-graphite">
                {simulation?.active_event_count ?? 0}
              </strong>
            </span>

            <div className="flex items-center gap-1 pl-2 border-l border-neutral-border">
              <button
                type="button"
                disabled={!simulation || actionPending}
                onClick={() => void (isRunning ? pause() : start())}
                title={isRunning ? "Pause simulation" : "Start simulation"}
                aria-label={isRunning ? "Pause simulation" : "Start simulation"}
                className="p-1.5 rounded-[6px] border border-neutral-border text-deep-graphite hover:bg-cool-mist disabled:opacity-40"
              >
                {isRunning ? (
                  <Pause className="w-3.5 h-3.5" />
                ) : (
                  <Play className="w-3.5 h-3.5" />
                )}
              </button>
              <button
                type="button"
                disabled={!simulation || isRunning || actionPending}
                onClick={() => void step()}
                title="Advance one simulation tick"
                aria-label="Step one tick"
                className="p-1.5 rounded-[6px] border border-neutral-border text-deep-graphite hover:bg-cool-mist disabled:opacity-40"
              >
                <SkipForward className="w-3.5 h-3.5" />
              </button>
              <button
                type="button"
                disabled={!simulation || actionPending}
                onClick={() => void reset()}
                title="Reset simulation"
                aria-label="Reset simulation"
                className="p-1.5 rounded-[6px] border border-neutral-border text-deep-graphite hover:bg-cool-mist disabled:opacity-40"
              >
                <RotateCcw className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        </header>

        {/* Main Analytical Canvas */}
        <main className="flex-1 w-full max-w-[1360px] mx-auto px-4 sm:px-8 py-6">
          {children}
        </main>
      </div>
    </div>
  );
}
