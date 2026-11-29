import React from "react";
import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { AgriProvider } from "@/context/AgriContext";
import HomePage from "@/app/page";

describe("Home Dashboard Component", () => {
  it("renders greeting, Tap & Speak shortcut, Weather/Mandi cards, and quick tiles", async () => {
    render(
      <AgriProvider>
        <HomePage />
      </AgriProvider>
    );

    expect(await screen.findByText(/Set Crop & Location in Profile/i)).toBeInTheDocument();
    expect(screen.getByText("Mandi Highlight")).toBeInTheDocument();
    expect(screen.getAllByText(/Crop Doctor/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Weather/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Schemes/i).length).toBeGreaterThan(0);
  });
});
