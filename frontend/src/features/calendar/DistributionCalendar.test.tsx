import {render,screen,within} from "@testing-library/react";
import {expect,it} from "vitest";
import {DistributionCalendar} from "./DistributionCalendar";
import type {DistributionReview} from "../../types/previewEvaluation";

const day="2027-01-07";
const report:DistributionReview={
 version:"DISTRIBUTION_V1",activation_authorized:false,fallback:"V5",before:1,after:0,
 comparison:"WORSE",coverage:["UNKNOWN","KNOWN_EMPTY"],reasons:["ADJACENT_COVERAGE_INCOMPLETE"],
 items:["BIKE_EASY","RUN_EASY"].map((role,index)=>({
   role,original:day,day,reference:String(index),minutes:30,key:false,kind:"independent",missed_rest:false,missed_long:false
 })),brick:null
};

it("distinguishes a proposed transition from independent workouts and preserves the prescribed order",()=>{
 const view=render(<DistributionCalendar report={report}/>);
 expect(screen.getAllByText("Doble independiente")).toHaveLength(2);
 expect(screen.queryByRole("list")).toBeNull();
 expect(screen.getByText(/Faltan datos/)).toBeTruthy();
 view.rerender(<DistributionCalendar report={{...report,items:report.items.map(i=>({...i,kind:"brick"})),
   brick:{day,identity:"b",sessions:2,minutes:60,allocated:null,objective:"Ensayar la transición",
     components:[{reference:"1",order:1,sport:"running",role:"RUN_EASY",minutes:30},
       {reference:"0",order:2,sport:"cycling",role:"BIKE_EASY",minutes:30}]}}}
   renderWorkout={(_,role)=><span>Detalle {role}</span>}/>);
 const ordered=within(screen.getByRole("list")).getAllByRole("listitem");
 expect(ordered[0].textContent).toMatch(/Carrera/i);
 expect(ordered[1].textContent).toMatch(/Ciclismo/i);
 expect(screen.getByText(/Ensayar la transición/)).toBeTruthy();
 expect(screen.getByText("Detalle RUN_EASY")).toBeTruthy();
});
