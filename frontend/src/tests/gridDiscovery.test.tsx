import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ShowcaseGallery } from "@/components/explore/ShowcaseGallery";
import type { GridDiscoveryResponseDto } from "@/types/api";

const MOCK_GRID_DISCOVERY: GridDiscoveryResponseDto = {
  status: "verified",
  total_series_reported: 7187,
  cached: false,
  fetched_at: "2026-12-05T08:10:00Z",
  attribution: "Metadata retrieved via GRID Open Access Central Data GraphQL.",
  message: "Retrieved 2 series.",
  series: [
    {
      series_id: "3024689",
      tournament_name: "Korea Qualifier Playoffs",
      teams: [
        { team_id: "1", name: "Not Outdone Anywhere", short_name: "NOA" },
        { team_id: "2", name: "VARREL", short_name: "VL" },
      ],
      scheduled_start: "2026-12-05T08:00:00Z",
      match_status: "Scheduled start passed (metadata only)",
      series_format: "Bo5",
      review_available: false,
      review_match_id: null,
      review_map_id: null,
      review_status_label: "Round-level evidence unavailable",
    },
    {
      series_id: "754730",
      tournament_name: "Valorant Champions 2026",
      teams: [
        { team_id: "120", name: "100 Thieves", short_name: "100T" },
        { team_id: "11058", name: "G2 Esports", short_name: "G2" },
      ],
      scheduled_start: "2026-10-08T10:00:00Z",
      match_status: "Scheduled start passed (metadata only)",
      series_format: "Bo3",
      review_available: true,
      review_match_id: "match:vctref:754730",
      review_map_id: "map:vctref:283266",
      review_status_label: "Authorized completed-round review available",
    },
  ],
};

describe("GRID match discovery in Explore", () => {
  it("distinguishes matches with authorized review datasets from unavailable GRID schedules", () => {
    const onSelectPro = vi.fn();
    render(
      <ShowcaseGallery
        demoConfig={null}
        matches={[]}
        onSelectShowcase={vi.fn()}
        onSelectProfessionalRound={onSelectPro}
        gridDiscovery={MOCK_GRID_DISCOVERY}
      />
    );

    expect(screen.getByRole("heading", { name: "Discover professional matches" })).toBeInTheDocument();
    expect(screen.getByText(/7187 VALORANT series/)).toBeInTheDocument();
    expect(screen.getByText("Not Outdone Anywhere vs VARREL")).toBeInTheDocument();
    expect(screen.getByText("Round-level evidence unavailable")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Review round" }));
    expect(onSelectPro).toHaveBeenCalledWith("match:vctref:754730", "map:vctref:283266", 14);
  });
});
