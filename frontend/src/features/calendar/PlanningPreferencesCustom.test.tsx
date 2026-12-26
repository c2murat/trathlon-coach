import {useState} from "react";
import {render,screen} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {describe,it,expect} from "vitest";
import {PlanningPreferencesForm,emptyPreferences} from "./PlanningPreferencesForm";
import type {PlanningDiscipline} from "../../types/planning";

function Editor({disciplines}:{disciplines?:PlanningDiscipline[]}){
 const [value,setValue]=useState({...emptyPreferences(),max_sessions_per_week:10,max_sessions_per_day:2,strength_sessions_per_week:2});
 return <><PlanningPreferencesForm value={value} onChange={setValue} disabled={false} disciplines={disciplines}/><output aria-label="Payload">{JSON.stringify(value)}</output></>;
}
describe("habitual discipline frequencies",()=>{
 it("keeps automatic mode and null total unless the user opts in",()=>{render(<Editor/>);expect(screen.getByLabelText("Modo de planificación")).toHaveValue("automatic");expect(screen.queryByLabelText("Natación habitual")).not.toBeInTheDocument();expect(screen.getByLabelText("Sesiones por semana")).toHaveValue(null)});
 it("supports 2 swim, 2 bike, 3 run and 2 strength with nine total",async()=>{render(<Editor/>);const user=userEvent.setup();await user.selectOptions(screen.getByLabelText("Modo de planificación"),"custom");for(const [sport,n] of [["Natación",2],["Ciclismo",2],["Carrera",3]] as const){const input=screen.getByLabelText(`${sport} habitual`);await user.clear(input);await user.type(input,String(n))}expect(screen.getByLabelText("Sesiones por semana")).toHaveValue(9);expect(screen.getByLabelText("Fuerza habitual")).toHaveValue(2);expect(screen.getByLabelText("Payload")).toHaveTextContent('"running":3');expect(screen.getByLabelText("Sesiones por semana")).toHaveAttribute("readonly")});
 it("adapts fields to duathlon without inserting a swimming request",async()=>{render(<Editor disciplines={["cycling","running","strength"]}/>);await userEvent.selectOptions(screen.getByLabelText("Modo de planificación"),"custom");expect(screen.queryByLabelText("Natación habitual")).not.toBeInTheDocument();expect(screen.getByLabelText("Carrera habitual")).toBeVisible();expect(screen.getByLabelText("Payload")).not.toHaveTextContent('"swimming"')});
 it("can return to automatic without discarding the chosen global frequency",async()=>{render(<Editor/>);await userEvent.selectOptions(screen.getByLabelText("Modo de planificación"),"custom");await userEvent.selectOptions(screen.getByLabelText("Modo de planificación"),"automatic");expect(screen.queryByLabelText("Fuerza habitual")).not.toBeInTheDocument();expect(screen.getByText(/sesiones en total · reparto automático/)).toBeVisible();expect(screen.getByLabelText("Payload")).toHaveTextContent('"discipline_sessions_per_week":null')});
});
