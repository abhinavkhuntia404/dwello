import { create } from "zustand";

export type TransitionPhase =
  | "idle"
  | "collapsing"
  | "nucleus"
  | "expanding"
  | "revealing";

interface TransitionState {
  phase: TransitionPhase;
  targetRoute: string;
  routeArrived: boolean;
  reducedMotion: boolean;
  startEnterTransition: (
    navigate: (route: string) => void,
    targetRoute?: string
  ) => void;
  markRouteArrived: (pathname: string) => void;
  resetTransition: () => void;
}

let activeTimers: ReturnType<typeof setTimeout>[] = [];

function clearTimers() {
  for (const t of activeTimers) clearTimeout(t);
  activeTimers = [];
}

export const useTransitionStore = create<TransitionState>((set, get) => ({
  phase: "idle",
  targetRoute: "/overview",
  routeArrived: false,
  reducedMotion: false,

  startEnterTransition: (navigate, targetRoute = "/overview") => {
    if (get().phase !== "idle") return;
    clearTimers();

    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

    if (typeof document !== "undefined") {
      document.body.style.overflow = "hidden";
    }

    if (prefersReduced) {
      set({
        phase: "nucleus",
        targetRoute,
        routeArrived: false,
        reducedMotion: true,
      });
      activeTimers.push(
        setTimeout(() => {
          navigate(targetRoute);
          set({ phase: "revealing" });
        }, 220),
        setTimeout(() => {
          get().resetTransition();
        }, 480)
      );
      return;
    }

    // 5-Phase Choreography (~3.1s total)
    // 0.00s - 0.55s: Landing page collapses into center
    set({
      phase: "collapsing",
      targetRoute,
      routeArrived: false,
      reducedMotion: false,
    });

    // 0.55s - 1.35s: Energy Nucleus forms & navigates behind opaque overlay
    activeTimers.push(
      setTimeout(() => {
        set({ phase: "nucleus" });
        navigate(targetRoute);
      }, 550)
    );

    // 1.35s - 2.25s: Orbital network expands outward
    activeTimers.push(
      setTimeout(() => {
        set({ phase: "expanding" });
      }, 1350)
    );

    // 2.25s - 3.10s: Reveal dashboard ONLY if route has arrived (else wait in markRouteArrived)
    activeTimers.push(
      setTimeout(() => {
        if (get().routeArrived) {
          set({ phase: "revealing" });
          activeTimers.push(
            setTimeout(() => {
              get().resetTransition();
            }, 850)
          );
        }
      }, 2250)
    );

    // Safety fallback unlock if navigation takes unusually long
    activeTimers.push(
      setTimeout(() => {
        if (get().phase !== "idle") {
          get().resetTransition();
        }
      }, 6500)
    );
  },

  markRouteArrived: (pathname) => {
    const { phase, targetRoute } = get();
    if (phase === "idle" || pathname !== targetRoute) return;
    set({ routeArrived: true });
    if (phase === "expanding") {
      // Wait for expansion wave to finish, or reveal immediately if past 2.25s
      setTimeout(() => {
        if (get().phase === "expanding") {
          set({ phase: "revealing" });
          setTimeout(() => {
            get().resetTransition();
          }, 750);
        }
      }, 450);
    }
  },

  resetTransition: () => {
    clearTimers();
    if (typeof document !== "undefined") {
      document.body.style.overflow = "";
    }
    set({ phase: "idle", routeArrived: false });
  },
}));
