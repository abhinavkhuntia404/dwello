"use client";

import React, { useEffect } from "react";
import { usePathname } from "next/navigation";
import { AppShell } from "@/components/layout/AppShell";
import { NucleusTransitionOverlay } from "@/components/transition/NucleusTransitionOverlay";
import { useTransitionStore } from "@/stores/transitionStore";

export function RootShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const isLanding = pathname === "/";

  // Notify transition store when the target route actually mounts
  useEffect(() => {
    useTransitionStore.getState().markRouteArrived(pathname);
    return () => {
      document.body.style.overflow = "";
    };
  }, [pathname]);

  useEffect(() => {
    const onPopState = () => {
      useTransitionStore.getState().resetTransition();
    };
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  return (
    <>
      <NucleusTransitionOverlay />
      {isLanding ? children : <AppShell>{children}</AppShell>}
    </>
  );
}
