import {render,screen,waitFor,within} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {describe,it,expect,vi} from "vitest";
import type {ApiClient} from "../../services/apiClient";
import type {PreviewEvaluation} from "../../types/previewEvaluation";
import {PlanningEvaluationPanel} from "./PlanningEvaluationPanel";
import {PlanningPreviewPage} from "./PlanningFlowPages";

const available:PreviewEvaluation={status:"AVAILABLE",summary:null,week:null,message:"Disponible"};
const summary:PreviewEvaluation={...available,status:"PARTIAL",fingerprint:"fp",summary:{weeks:2,phases:["BASE"],planned:12,constructed:12,assigned:11,unassigned:1,week_starts:["2099-01-05","2099-01-12"]}};
const weekly:PreviewEvaluation={...summary,week:{start:"2099-01-05",end:"2099-01-11",planned:6,constructed:null,assigned:5,unassigned:1,duration_minutes:240,disciplines:[{sport:"swimming",expected:1,assigned:0,constructed:null,comparable_volume_minutes:null}],load:{budget:200,assigned:170,estimated:null,quality:"LOW"},differences:[{name:"budget_vs_assigned",value:-30,coverage:"COMPLETE"},{name:"assigned_vs_estimated",value:null,coverage:"UNAVAILABLE"}],notices:[{code:"SESSION_UNASSIGNED",text:"Hay una sesión prevista sin asignar.",category:"planning_difference",severity:null}],limitations:["Faltan datos de correspondencia."],load_note:"Estimación prescrita, no actividad realizada."}};
const clientWith=(...values:PreviewEvaluation[])=>({planningPreviewEvaluation:vi.fn().mockImplementation(()=>Promise.resolve(values.shift()??available))}) as unknown as ApiClient;
function show(client:ApiClient){return render(<PlanningEvaluationPanel client={client} previewId="p" fingerprint="fp" athleteId="a"/>)}

describe("optional preview observation",()=>{
 it("shows a supported shadow estimate separately from unavailable competition load",async()=>{
  show(clientWith({...weekly,week:{...weekly.week!,calibration:{
   version:"LOAD_CALIBRATION_SHADOW_V1",estimator:"test",cutoff:"2099-01-03",competitions:1,
   original:100,constructed_partial:null,unassigned_partial:null,constructed:120,built_unassigned:20,calibrated:105,exclusions:{},
   sports:[{sport:"cycling",budget:110,assigned:110,original:100,calibrated:105,difference:5,
    allocation_gap:0,prescription_gap:-10,methods:["cycling_power"],coverage:"COMPLETE",quality:"MEDIUM",
    planned:15,verified:15,matched_work:0,historical_methods:["cycling_power"],duration_effect:0,rate_effect:5,
    limitations:[],fit:{training:8,validation:7,reason:"Validación favorable",factor:1.05,original_error:5,adjusted_error:0}}]
  }}}));
  const review=within(await screen.findByRole("region",{name:"Calibración experimental"}));
  expect(review.getByText(/Carga competitiva desconocida/)).toBeVisible();
  expect(review.getByRole("table")).toHaveTextContent("105");
  expect(review.getByText(/Validación favorable/)).toBeVisible();
 });
 it("keeps historical evaluation without the experiment",async()=>{
  show(clientWith(weekly));
  await screen.findByText("Carga de la semana");
  expect(screen.queryByText("Calibración experimental")).toBeNull();
 });
 it("separates recorded and current volume even without evaluation",async()=>{
  show(clientWith({...available,status:"DISABLED",stored_policy:"HYBRID_VOLUME_V1",server_policy:"HYBRID_VOLUME_V3"}));
  expect(await screen.findByText("Híbrida V1")).toBeVisible();
  expect(screen.getByText(/Configuración actual del servidor/)).toHaveTextContent("Continuidad V3");
 });
 it("identifies progressive prescriptions and their uncertainty",async()=>{
  show(clientWith({...available,stored_policy:"HYBRID_VOLUME_V4",server_policy:"HYBRID_VOLUME_V3"}));
  expect(await screen.findByText("Progresión V4")).toBeVisible();
  expect(screen.getByText(/Configuración actual del servidor/)).toHaveTextContent("Continuidad V3");
 });
 it("shows recorded duration decisions for the selected week",async()=>{
  show(clientWith(available,summary,{...weekly,week:{...weekly.week!,duration_decisions:[
   {role:"RUN_EASY",explanation:"Referencia de esta semana 45 min → objetivo 52 min."}
  ]}}));
  await userEvent.click(await screen.findByRole("button",{name:"Ver evaluación del plan"}));
  await userEvent.click(await screen.findByRole("button",{name:"Consultar semana"}));
  await userEvent.click(await screen.findByText("Por qué se proponen estas duraciones"));
  expect(screen.getByText(/objetivo 52 min/)).toBeVisible();
 });
 it("explains the existing discipline methods without treating points as physiological equivalence",async()=>{const c=clientWith(available,summary,{...weekly,week:{...weekly.week!,load:{...weekly.week!.load,methods:["cycling_power","strength_rpe"]}}});show(c);await userEvent.click(await screen.findByRole("button",{name:"Ver evaluación del plan"}));await userEvent.click(await screen.findByRole("button",{name:"Consultar semana"}));await userEvent.click(await screen.findByText("Cómo se calcula esta estimación"));expect(screen.getByText("Ciclismo: potencia")).toBeVisible();expect(screen.getByText(/no garantizan equivalencia fisiológica/)).toBeVisible()});
 it("is absent when disabled and only asks for availability",async()=>{const c=clientWith({...available,status:"DISABLED"});show(c);await waitFor(()=>expect(c.planningPreviewEvaluation).toHaveBeenCalledWith("p",undefined,true));expect(screen.queryByRole("heading",{name:"Evaluación del plan"})).not.toBeInTheDocument()});
 it("loads plan summary only when requested",async()=>{const c=clientWith(available,summary);show(c);await userEvent.click(await screen.findByRole("button",{name:"Ver evaluación del plan"}));expect((await screen.findAllByText("12"))[0]).toBeVisible();expect(screen.getByText(/Evaluación parcial/)).toBeVisible();expect(c.planningPreviewEvaluation).toHaveBeenCalledTimes(2)});
 it("shows loading without a second evaluation request",async()=>{const c=clientWith(available);let done!:(v:PreviewEvaluation)=>void;vi.mocked(c.planningPreviewEvaluation!).mockResolvedValueOnce(available).mockImplementationOnce(()=>new Promise(r=>{done=r}));show(c);await userEvent.click(await screen.findByRole("button",{name:"Ver evaluación del plan"}));expect(screen.getByRole("status")).toHaveTextContent("Consultando");expect(screen.getByRole("button",{name:"Ver evaluación del plan"})).toBeDisabled();done(summary);await screen.findAllByText("12")});
 it("shows disciplines, valid differences, unknowns, load and unassigned notices",async()=>{const c=clientWith(available,summary,weekly);show(c);await userEvent.click(await screen.findByRole("button",{name:"Ver evaluación del plan"}));await userEvent.click(await screen.findByRole("button",{name:"Consultar semana"}));const table=await screen.findByRole("table");expect(within(table).getByText("Natación")).toBeVisible();expect(within(table).getByText("0")).toBeVisible();expect(within(table).getAllByText("—")[0]).toBeVisible();expect(screen.getByText(/no equivale a cero/)).toBeVisible();expect(screen.getByText("Baja")).toBeVisible();expect(screen.getByText("No evaluable",{exact:false})).toBeVisible();expect(screen.getByText("Hay una sesión prevista sin asignar.")).toBeVisible();expect(screen.getByText("200")).toBeVisible();expect(screen.getByText("170")).toBeVisible();expect(screen.getByText("240 min")).toBeVisible()});
 it("navigates between weeks without changing the preview",async()=>{const c=clientWith(available,summary,weekly);show(c);await userEvent.click(await screen.findByRole("button",{name:"Ver evaluación del plan"}));await userEvent.selectOptions(await screen.findByLabelText("Semana de evaluación"),"2099-01-12");await userEvent.click(screen.getByRole("button",{name:"Consultar semana"}));await waitFor(()=>expect(c.planningPreviewEvaluation).toHaveBeenLastCalledWith("p","2099-01-12"))});
 it("shows a controlled error and permits retry",async()=>{const c=clientWith(available);vi.mocked(c.planningPreviewEvaluation!).mockResolvedValueOnce(available).mockRejectedValueOnce(new Error("technical")).mockResolvedValueOnce(summary);show(c);await userEvent.click(await screen.findByRole("button",{name:"Ver evaluación del plan"}));expect(await screen.findByText(/Puedes seguir revisando/)).toBeVisible();await userEvent.click(screen.getByRole("button",{name:"Ver evaluación del plan"}));await screen.findAllByText("12")});
 it("ignores a response belonging to a previous athlete",async()=>{const c=clientWith(available);let done!:(v:PreviewEvaluation)=>void;vi.mocked(c.planningPreviewEvaluation!).mockImplementationOnce(()=>new Promise(r=>{done=r})).mockResolvedValueOnce({...available,status:"DISABLED"});const view=show(c);view.rerender(<PlanningEvaluationPanel client={c} previewId="p" fingerprint="fp" athleteId="b"/>);await waitFor(()=>expect(c.planningPreviewEvaluation).toHaveBeenCalledTimes(2));done(summary);await new Promise(r=>setTimeout(r,0));expect(screen.queryByText("12")).not.toBeInTheDocument()});
 it("does not display stale evaluation fingerprints",async()=>{const c=clientWith(available,{...summary,fingerprint:"other"});show(c);await userEvent.click(await screen.findByRole("button",{name:"Ver evaluación del plan"}));expect(await screen.findByText(/Puedes seguir revisando/)).toBeVisible();expect(screen.queryByText("12")).not.toBeInTheDocument()});
 it("shows unavailable separately from partial",async()=>{const c=clientWith(available,{...available,status:"UNAVAILABLE",message:"Esta semana no está disponible."});show(c);await userEvent.click(await screen.findByRole("button",{name:"Ver evaluación del plan"}));expect(await screen.findByText("Esta semana no está disponible.")).toBeVisible();expect(screen.queryByText(/Evaluación parcial/)).not.toBeInTheDocument()});
 it("does not block existing acceptance when the observation fails",async()=>{window.history.replaceState({},"","/calendar/planning/previews/p");const c={...clientWith({...available,status:"ERROR",message:"Evaluación no disponible."}),competitionGoals:vi.fn().mockResolvedValue([]),planningPreview:vi.fn().mockResolvedValue({id:"p",status:"pending",artifact:{fingerprint:"fp",plan_start:"2099-01-05",plan_end:"2099-01-11",sessions:[],goals:[],session_plan:{warnings:[],weeks:[]}}}),acceptPlanningPreview:vi.fn().mockResolvedValue({training_plan_id:"test-plan"})} as unknown as ApiClient;render(<PlanningPreviewPage client={c} canAccept athleteId="a"/>);expect(await screen.findByRole("heading",{name:"Revisa tu plan"})).toBeVisible();await screen.findByText("Evaluación no disponible.");const accept=screen.getByRole("button",{name:"Aceptar plan"});expect(accept).toBeEnabled();await userEvent.click(accept);await waitFor(()=>expect(c.acceptPlanningPreview).toHaveBeenCalledWith("p","fp"))});
});
