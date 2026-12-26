import {render, screen} from "@testing-library/react";
import {expect, it} from "vitest";
import type {PlanningPreviewArtifact} from "../../types/planning";
import {PlanningPreviewPage} from "./PlanningFlowPages";
import type {ApiClient} from "../../services/apiClient";
import {WeeklyPhase, weeklyPhase} from "./WeeklyPhase";

const start = "2027-05-24", end = "2027-05-30";

it.each(["LEGACY", "V1", "V2", "V3", "V4", "V5"])("uses weekly evidence for %s with recovery first", policy => {
  const artifact = {
    session_plan: {weeks: [{week_start:start, sessions:[{phase:"RECOVERY"}, {phase:"TAPER"}]}]},
    weekly_budget_plan: {budgets:[{week_start:"2027-05-17",dominant_phase:"MAINTENANCE"},
      {week_start:start,dominant_phase:"TAPER"}]},
    structural_planning: policy==="LEGACY" ? null : {weeks:[{intent:{week_start:start,phase:"TAPER"}}]},
    season_structure: {}
  } as unknown as PlanningPreviewArtifact;
  render(<WeeklyPhase artifact={artifact} start={start} end={end}/>);
  expect(screen.getByText(/Fase semanal · TAPER/)).toBeVisible();
  expect(weeklyPhase(artifact,start)).toBe("TAPER");
  expect(artifact.session_plan.weeks[0].sessions[0].phase).toBe("RECOVERY");
});

it("keeps the stored dominant phase through a partial race week and daily recovery", () => {
  const artifact = {
    weekly_budget_plan:{budgets:[{week_start:start,dominant_phase:"COMPETITION"}]},
    season_structure:{blocks:[
      {start_date:start,end_date:start,phase:"COMPETITION"},
      {start_date:"2027-05-25",end_date:"2027-05-27",phase:"RECOVERY"}
    ]}
  };
  render(<WeeklyPhase artifact={artifact} start={start} end="2027-05-25"/>);
  expect(screen.getByText(/Fase semanal · COMPETITION/)).toBeVisible();
  expect(screen.getByText(/Transición diaria/)).toHaveTextContent(/COMPETITION.*RECOVERY/);
  expect(screen.getByText(/Transición diaria/)).not.toHaveTextContent("27 de mayo");
});

it("can display an empty week from intent alone and explicitly degrades for older snapshots", () => {
  const artifact = {weekly_budget_plan:{},season_structure:{},structural_planning:{
    weeks:[{intent:{week_start:start,phase:"BASE"}}]
  }} as unknown as PlanningPreviewArtifact;
  expect(weeklyPhase(artifact,start)).toBe("BASE");
  render(<WeeklyPhase artifact={artifact} start="2027-06-07" end="2027-06-13"/>);
  expect(screen.getByText(/Fase semanal · No disponible/)).toBeVisible();
});

it("renders matching weekly headings in the preview and evaluation without changing individual phases", async () => {
  const bike = {date:"2027-05-25", discipline:"cycling", session_type:"BIKE_RECOVERY",
    phase:"RECOVERY", purpose:"RECOVERY", intensity:"EASY", target_duration_minutes:20};
  const sessions = [bike, {...bike,date:"2027-05-28",session_type:"BIKE_ENDURANCE",phase:"TAPER"}];
  const artifact = {
    plan_start:start, plan_end:end, fingerprint:"fp", goals:[], sessions:[],
    weekly_budget_plan:{budgets:[{week_start:start,dominant_phase:"TAPER"}]},
    session_plan:{weeks:[{week_start:start,week_end:end,sessions,rest_dates:[],unavailable_dates:[],
      budget_target_load:null,planned_load:null}]}
  };
  const client = {
    planningPreview:async () => ({status:"pending",artifact}),
    planningPreviewEvaluation:async () => ({
      status:"PARTIAL",fingerprint:"fp",summary:null,
      week:{start,end,phase:"TAPER",horizon_days:7,disciplines:[],load:{},differences:[],notices:[],limitations:[]}
    })
  } as unknown as ApiClient;
  render(<PlanningPreviewPage client={client} canAccept={false} athleteId="test"/>);
  expect(await screen.findByText(/Fase semanal · TAPER/)).toBeVisible();
  expect(await screen.findByText(/Fase: Taper/)).toBeVisible();
  expect(screen.getByText("Fase de sesión · RECOVERY")).toBeVisible();
  expect(screen.getByText("Fase de sesión · TAPER")).toBeVisible();
});
