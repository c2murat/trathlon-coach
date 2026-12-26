import type {PlanningPreviewArtifact} from "../../types/planning";
import {dateLabel} from "./competitionLabels";

type Source = Pick<PlanningPreviewArtifact, "structural_planning" | "weekly_budget_plan" | "season_structure">;

function budgetFor(artifact: Source, start: string) {
  const budgets = artifact.weekly_budget_plan?.budgets;
  return Array.isArray(budgets) ? budgets.find(b => b?.week_start === start) : undefined;
}

export function weeklyPhase(artifact: Source, start: string): string | undefined {
  const intent = artifact.structural_planning?.weeks?.find(w => w.intent.week_start === start)?.intent;
  const phase = intent?.phase || budgetFor(artifact, start)?.dominant_phase;
  return typeof phase === "string" && phase.trim() ? phase : undefined;
}

export function WeeklyPhase({artifact, start, end}: {artifact: Source; start: string; end: string}) {
  const phase = weeklyPhase(artifact, start);
  const blocks = artifact.season_structure?.blocks;
  const days = Array.isArray(blocks) ? blocks.filter(b =>
    typeof b?.phase === "string" && b.start_date <= end && b.end_date >= start
  ) : [];
  return <>
    Fase semanal · {phase ?? "No disponible"}
    {days.length > 1 && <small> · Transición diaria · {days.map(b =>
      `${b.phase} (${dateLabel(b.start_date < start ? start : b.start_date)} – ${dateLabel(b.end_date > end ? end : b.end_date)})`
    ).join(" → ")}</small>}
  </>;
}
