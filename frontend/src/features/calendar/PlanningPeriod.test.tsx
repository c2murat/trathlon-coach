import {fireEvent,render,screen} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {it,expect,vi} from "vitest";
import {PlanGeneratorPage} from "./PlanningFlowPages";
import {emptyPreferences} from "./PlanningPreferencesForm";
import type {ApiClient} from "../../services/apiClient";
const client=()=>({competitionGoals:vi.fn().mockResolvedValue([{id:"goal",athlete_profile_id:"athlete",name:"Objetivo sintetico",event_date:"2099-06-05",priority:"A",status:"active",event_category:"running",segments:[],event_format:"custom"}]),planningPreferences:vi.fn().mockResolvedValue({preferences:{...emptyPreferences(),max_sessions_per_week:10,max_sessions_per_day:2,availability_slots:[{weekday:1,available_minutes:120,max_sessions:2}]}}),createPlanningPreview:vi.fn().mockResolvedValue({id:"new-preview"})}) as unknown as ApiClient;
it("creates an explicit new period without changing saved preferences or existing plans",async()=>{
 const c=client();render(<PlanGeneratorPage client={c} athleteId="athlete" canGenerate/>);
 fireEvent.change(await screen.findByLabelText("Fecha de inicio del preview"),{target:{value:"2099-01-15"}});
 fireEvent.change(screen.getByLabelText("Fecha final del preview"),{target:{value:"2099-04-15"}});
 await userEvent.click(screen.getByRole("checkbox",{name:/He revisado estas preferencias/}));
 await userEvent.click(screen.getByRole("button",{name:"Generar vista previa"}));
 expect(c.createPlanningPreview).toHaveBeenCalledWith(expect.objectContaining({start_date:"2099-01-15",horizon_end_date:"2099-04-15",goal_ids:["goal"]}));
});
it("rejects an inverted period before requesting another preview",async()=>{
 const c=client();render(<PlanGeneratorPage client={c} athleteId="athlete" canGenerate/>);
 fireEvent.change(await screen.findByLabelText("Fecha de inicio del preview"),{target:{value:"2099-04-15"}});
 fireEvent.change(screen.getByLabelText("Fecha final del preview"),{target:{value:"2099-01-15"}});
 await userEvent.click(screen.getByRole("checkbox",{name:/He revisado estas preferencias/}));
 fireEvent.submit(screen.getByRole("button",{name:"Generar vista previa"}).closest("form")!);
 expect(await screen.findByRole("alert")).toHaveTextContent("Revisa el periodo");expect(c.createPlanningPreview).not.toHaveBeenCalled();
});
