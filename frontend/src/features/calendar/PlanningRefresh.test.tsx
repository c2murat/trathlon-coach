import {act,render,screen,waitFor} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {describe,it,expect,vi} from "vitest";
import {CalendarPage} from "./CalendarPage";
import {TrainingPlanPage} from "./TrainingPlanPage";
import {notifyPlanningChanged} from "./planningEvents";
import type {ApiClient} from "../../services/apiClient";
import type {TrainingPlan} from "../../types/planning";
describe("planning refresh and reversal",()=>{
 it.each(["Mes","Año","Lista"])("refreshes %s from persisted sessions and ignores another athlete",async view=>{
  const c={competitionGoals:vi.fn().mockResolvedValue([]),plannedTrainingSessions:vi.fn().mockResolvedValue([])} as unknown as ApiClient;
  render(<CalendarPage client={c} athleteId="athlete-a" canManage={false}/>);
  await waitFor(()=>expect(c.plannedTrainingSessions).toHaveBeenCalled());
  await userEvent.click(screen.getByRole("button",{name:view}));
  await waitFor(()=>expect(screen.getByRole("button",{name:view})).toHaveAttribute("aria-pressed","true"));
  const before=vi.mocked(c.plannedTrainingSessions!).mock.calls.length;
  act(()=>notifyPlanningChanged("athlete-b","foreign-plan"));expect(c.plannedTrainingSessions).toHaveBeenCalledTimes(before);
  act(()=>notifyPlanningChanged("athlete-a","accepted-plan"));
  await waitFor(()=>expect(c.plannedTrainingSessions).toHaveBeenCalledTimes(before+1));
 });
 it("restores archived plan explicitly as draft without activating it",async()=>{
  window.history.replaceState({},"","/calendar/training-plans/old");
  const original:TrainingPlan={id:"old",athlete_profile_id:"athlete-a",title:"Plan archivado de prueba",status:"archived",start_date:"2026-01-01",end_date:"2026-12-31",origin:"ai",algorithm_version:"fixture",goals:[],sessions:[]};
  const c={trainingPlan:vi.fn().mockResolvedValue(original),restoreTrainingPlan:vi.fn().mockResolvedValue({...original,status:"draft"}),activateTrainingPlan:vi.fn()} as unknown as ApiClient;
  const confirm=vi.spyOn(window,"confirm").mockReturnValue(true);
  try{
   render(<TrainingPlanPage client={c} athleteId="athlete-a" canManage/>);
   await userEvent.click(await screen.findByRole("button",{name:"Restaurar como borrador"}));
   expect(c.restoreTrainingPlan).toHaveBeenCalledWith("old");expect(c.activateTrainingPlan).not.toHaveBeenCalled();
   expect(await screen.findByText(/Estado: Borrador/)).toBeVisible();
  }finally{confirm.mockRestore()}
 });
});
