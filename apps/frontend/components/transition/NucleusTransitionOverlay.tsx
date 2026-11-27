"use client";

import React from "react";
import { AnimatePresence, motion } from "framer-motion";
import { useTransitionStore } from "@/stores/transitionStore";

export function NucleusTransitionOverlay() {
  const phase = useTransitionStore((s) => s.phase);
  const reducedMotion = useTransitionStore((s) => s.reducedMotion);

  const active = phase !== "idle";

  return (
    <AnimatePresence>
      {active && (
        <motion.div
          key="dwello-nucleus-overlay"
          initial={{ opacity: 0 }}
          animate={{
            opacity: phase === "revealing" ? 0 : 1,
          }}
          exit={{ opacity: 0 }}
          transition={{
            duration: reducedMotion ? 0.22 : phase === "revealing" ? 0.75 : 0.35,
            ease: [0.22, 1, 0.36, 1],
          }}
          className="fixed inset-0 z-[100] flex items-center justify-center bg-warm-ivory pointer-events-auto overflow-hidden"
          aria-live="polite"
          aria-label="Entering DWELLO Energy Intelligence System"
        >
          {/* Controlled Radial Wave & Energy Network SVG */}
          <svg
            viewBox="-500 -500 1000 1000"
            className="w-full h-full max-w-[1100px] max-h-[1100px]"
            aria-hidden="true"
          >
            {/* Converging / Expanding Radial Lines */}
            {[0, 30, 60, 90, 120, 150, 180, 210, 240, 270, 300, 330].map(
              (deg) => {
                const rad = (deg * Math.PI) / 180;
                const xOuter = Math.cos(rad) * 460;
                const yOuter = Math.sin(rad) * 460;
                return (
                  <motion.line
                    key={deg}
                    x1={0}
                    y1={0}
                    stroke="#7899B5"
                    strokeWidth={1}
                    initial={{ x2: xOuter * 0.9, y2: yOuter * 0.9, opacity: 0.2 }}
                    animate={
                      phase === "collapsing"
                        ? { x2: xOuter * 0.14, y2: yOuter * 0.14, opacity: 0.55 }
                        : phase === "nucleus"
                          ? { x2: xOuter * 0.2, y2: yOuter * 0.2, opacity: 0.35 }
                          : { x2: xOuter, y2: yOuter, opacity: 0.18 }
                    }
                    transition={{ duration: 0.75, ease: [0.22, 1, 0.36, 1] }}
                  />
                );
              }
            )}

            {/* Expanding Controlled Circular Wave */}
            <motion.circle
              cx={0}
              cy={0}
              fill="none"
              stroke="#284A63"
              strokeWidth={1.5}
              initial={{ r: 16, opacity: 0.2 }}
              animate={
                phase === "collapsing"
                  ? { r: 42, opacity: 0.4 }
                  : phase === "nucleus"
                    ? { r: 68, opacity: 0.7 }
                    : { r: 620, opacity: 0.05 }
              }
              transition={{ duration: 0.85, ease: [0.16, 1, 0.3, 1] }}
            />

            {/* Elliptical Orbital Network Paths */}
            <motion.g
              initial={{ scale: 1.8, opacity: 0.25 }}
              animate={
                phase === "collapsing"
                  ? { scale: 0.85, opacity: 0.8 }
                  : phase === "nucleus"
                    ? { scale: 1.0, opacity: 1, rotate: 28 }
                    : { scale: 4.2, opacity: 0.12, rotate: 64 }
              }
              transition={{ duration: 0.85, ease: [0.22, 1, 0.36, 1] }}
            >
              <ellipse
                cx={0}
                cy={0}
                rx={110}
                ry={44}
                fill="none"
                stroke="#284A63"
                strokeWidth={1.4}
                transform="rotate(-24)"
              />
              <ellipse
                cx={0}
                cy={0}
                rx={110}
                ry={44}
                fill="none"
                stroke="#8BA994"
                strokeWidth={1.4}
                transform="rotate(36)"
              />
              <ellipse
                cx={0}
                cy={0}
                rx={110}
                ry={44}
                fill="none"
                stroke="#7899B5"
                strokeWidth={1.1}
                transform="rotate(92)"
              />

              {/* Orbiting Grid Nodes */}
              <circle cx={98} cy={-44} r={4.5} fill="#284A63" />
              <circle cx={-88} cy={52} r={4.5} fill="#8BA994" />
              <circle cx={12} cy={-108} r={4} fill="#7899B5" />
              <circle cx={-48} cy={-74} r={3.5} fill="#26323A" />
              <circle cx={68} cy={72} r={3.5} fill="#284A63" />
            </motion.g>

            {/* Central Energy Nucleus Core */}
            <motion.circle
              cx={0}
              cy={0}
              fill="#284A63"
              initial={{ r: 8, opacity: 0.5 }}
              animate={
                phase === "collapsing"
                  ? { r: 12, opacity: 0.9 }
                  : phase === "nucleus"
                    ? { r: [14, 18, 15], opacity: 1 }
                    : { r: 4, opacity: 0 }
              }
              transition={{ duration: 0.65, ease: [0.22, 1, 0.36, 1] }}
            />
          </svg>

          {/* Subtle Scientific Phase Label */}
          <motion.div
            initial={{ opacity: 0, y: 6 }}
            animate={{
              opacity: phase === "nucleus" ? 1 : 0,
              y: phase === "nucleus" ? 0 : 6,
            }}
            transition={{ duration: 0.3 }}
            className="absolute bottom-14 text-center font-mono text-[11px] uppercase tracking-[0.8px] text-primary-30"
          >
            INITIALIZING ADAPTIVE URBAN ENERGY CORE
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
