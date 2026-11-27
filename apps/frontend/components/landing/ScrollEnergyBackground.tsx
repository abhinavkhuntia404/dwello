"use client";

import React, { useState } from "react";
import { motion, useMotionValueEvent, useScroll, useTransform } from "framer-motion";

const SCROLL_STAGES = [
  { label: "NUCLEUS", at: 0.0 },
  { label: "LIVING CITY", at: 0.14 },
  { label: "SIGNALS", at: 0.28 },
  { label: "DIGITAL TWIN", at: 0.44 },
  { label: "PREDICTIVE", at: 0.58 },
  { label: "COORDINATION", at: 0.72 },
  { label: "AUTONOMOUS", at: 0.86 },
  { label: "FOUNDER", at: 0.96 },
];

export function ScrollEnergyBackground() {
  const { scrollYProgress } = useScroll();
  const [stageIdx, setStageIdx] = useState(0);

  useMotionValueEvent(scrollYProgress, "change", (latest) => {
    let idx = 0;
    for (let i = 0; i < SCROLL_STAGES.length; i++) {
      if (latest >= SCROLL_STAGES[i].at) idx = i;
    }
    setStageIdx(idx);
  });

  const outerScale = useTransform(
    scrollYProgress,
    [0, 0.22, 0.5, 0.78, 1],
    [0.85, 1.25, 1.65, 1.35, 0.95]
  );
  const outerRotate = useTransform(scrollYProgress, [0, 1], [0, 180]);
  const innerRotate = useTransform(scrollYProgress, [0, 1], [0, -120]);
  const gridOpacity = useTransform(
    scrollYProgress,
    [0, 0.15, 0.5, 0.85, 1],
    [0.42, 0.65, 0.72, 0.65, 0.38]
  );
  const waveOffset = useTransform(scrollYProgress, [0, 1], [0, -320]);
  const wave2Offset = useTransform(scrollYProgress, [0, 1], [-180, 140]);
  const radialReach = useTransform(scrollYProgress, [0, 0.5, 1], [120, 480, 220]);
  const radialScale = useTransform(radialReach, [120, 480], [0.28, 1]);

  return (
    <>
      <div
        className="fixed inset-0 pointer-events-none z-0 overflow-hidden"
        aria-hidden="true"
      >
        <motion.svg
          viewBox="-600 -450 1200 900"
          className="w-full h-full"
          style={{ opacity: gridOpacity }}
        >
          {/* Expanding / Contracting Radial Feeder Lines */}
          {[0, 45, 90, 135, 180, 225, 270, 315].map((deg) => {
            const rad = (deg * Math.PI) / 180;
            const cos = Math.cos(rad);
            const sin = Math.sin(rad);
            return (
              <motion.line
                key={deg}
                x1={0}
                y1={0}
                x2={cos * 460}
                y2={sin * 460}
                stroke="#7899B5"
                strokeWidth={1.1}
                strokeDasharray="5 5"
                style={{
                  scaleX: radialScale,
                  scaleY: radialScale,
                }}
              />
            );
          })}

          {/* Outer Orbital & Grid Structure */}
          <motion.g style={{ scale: outerScale, rotate: outerRotate }}>
            <circle
              cx={0}
              cy={0}
              r={180}
              fill="none"
              stroke="#284A63"
              strokeWidth={1.5}
              strokeDasharray="6 6"
            />
            <circle
              cx={0}
              cy={0}
              r={310}
              fill="none"
              stroke="#6D9D80"
              strokeWidth={1.3}
            />
            <ellipse
              cx={0}
              cy={0}
              rx={410}
              ry={160}
              fill="none"
              stroke="#284A63"
              strokeWidth={1.3}
              transform="rotate(-18)"
            />
            <ellipse
              cx={0}
              cy={0}
              rx={410}
              ry={160}
              fill="none"
              stroke="#8BA994"
              strokeWidth={1.2}
              transform="rotate(24)"
            />
            {/* Highlighted Orbiting Energy Nodes */}
            <circle cx={180} cy={0} r={5.5} fill="#284A63" />
            <circle cx={-155} cy={268} r={5.5} fill="#6D9D80" />
            <circle cx={290} cy={-110} r={5} fill="#7899B5" />
            <circle cx={-290} cy={110} r={4.5} fill="#D6A45B" />
          </motion.g>

          {/* Counter-Rotating Inner Nucleus Ring */}
          <motion.g style={{ rotate: innerRotate }}>
            <circle
              cx={0}
              cy={0}
              r={88}
              fill="none"
              stroke="#7899B5"
              strokeWidth={1.6}
            />
            <circle cx={88} cy={0} r={4} fill="#284A63" />
            <circle cx={-88} cy={0} r={4} fill="#6D9D80" />
            <circle cx={0} cy={0} r={7} fill="#284A63" opacity={0.85} />
          </motion.g>

          {/* Dual Forecasting & Load Waves */}
          <motion.path
            d="M -600 180 Q -420 70, -240 180 T 120 180 T 480 180 T 840 180"
            fill="none"
            stroke="#284A63"
            strokeWidth={1.6}
            style={{ x: waveOffset }}
          />
          <motion.path
            d="M -600 -160 Q -420 -70, -240 -160 T 120 -160 T 480 -160 T 840 -160"
            fill="none"
            stroke="#6D9D80"
            strokeWidth={1.3}
            strokeDasharray="4 4"
            style={{ x: wave2Offset }}
          />
        </motion.svg>
      </div>

      {/* Subtle Scroll Stage Indicator Rail (Desktop) */}
      <aside
        aria-label="Scroll progression"
        className="hidden xl:flex fixed right-5 top-1/2 -translate-y-1/2 z-30 flex-col items-end gap-2 pointer-events-none"
      >
        {SCROLL_STAGES.map((st, idx) => {
          const active = idx === stageIdx;
          return (
            <div key={st.label} className="flex items-center gap-2">
              <span
                className={`font-mono text-[10px] tracking-[0.6px] transition-colors duration-200 ${
                  active ? "text-primary-30 font-medium" : "text-muted-grey/60"
                }`}
              >
                {st.label}
              </span>
              <span
                className={`rounded-full transition-all duration-200 ${
                  active
                    ? "w-2.5 h-2.5 bg-primary-30"
                    : "w-1.5 h-1.5 bg-neutral-border"
                }`}
              />
            </div>
          );
        })}
      </aside>
    </>
  );
}
