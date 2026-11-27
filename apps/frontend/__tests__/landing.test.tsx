import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { LandingPage } from "@/components/landing/LandingPage";
import { useTransitionStore } from "@/stores/transitionStore";

const pushMock = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: pushMock, prefetch: vi.fn() }),
}));

describe("LandingPage & Nucleus Transition", () => {
  beforeEach(() => {
    pushMock.mockReset();
    useTransitionStore.getState().resetTransition();
  });

  it("renders hero, twin toggle, scenarios, and founder section", () => {
    render(<LandingPage />);
    expect(screen.getByText(/Cities are alive\./i)).toBeInTheDocument();
    expect(screen.getByText("Abhinav Khuntia")).toBeInTheDocument();

    // Digital twin view toggle
    fireEvent.click(screen.getByRole("button", { name: "Engineering View" }));
    expect(screen.getByText(/IEEE 33-BUS RADIAL/i)).toBeInTheDocument();

    // Miniature scenario selector
    fireEvent.click(
      screen.getByRole("button", { name: /EV Charging Surge/i })
    );
    expect(screen.getByText(/5\.15 MW/i)).toBeInTheDocument();
  });

  it("triggers the energy nucleus collapse transition on Enter DWELLO", () => {
    vi.useFakeTimers();
    render(<LandingPage />);
    const enterButtons = screen.getAllByRole("button", {
      name: /Enter DWELLO/i,
    });
    fireEvent.click(enterButtons[0]);

    expect(useTransitionStore.getState().phase).toBe("collapsing");

    // Advance through collapse (0.65s) -> nucleus -> route arrival -> expansion (2.45s) -> reveal
    vi.advanceTimersByTime(700);
    expect(pushMock).toHaveBeenCalledWith("/overview");
    useTransitionStore.getState().markRouteArrived("/overview");
    expect(useTransitionStore.getState().phase).toBe("nucleus");

    vi.advanceTimersByTime(1760);
    expect(["expanding", "revealing"]).toContain(
      useTransitionStore.getState().phase
    );

    vi.advanceTimersByTime(2000);
    expect(useTransitionStore.getState().phase).toBe("idle");
    vi.useRealTimers();
  });
});
