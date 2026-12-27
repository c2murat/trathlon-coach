import {fireEvent,render,screen} from "@testing-library/react";
import {expect,it,vi} from "vitest";
import {EngineSelection,EngineSummary,effectivePart} from "./EngineSelection";
import type {PlanningPreferences,EngineReceipt} from "../../types/planning";

const prefs={preferred_long_run_day:5,preferred_long_bike_day:null} as PlanningPreferences;
const choice={mode:"v5" as const,fixed_run:false,fixed_bike:false};

it("uses server options and sends a lock separately from the preferred day",()=>{
  const onChange=vi.fn();
  const props={value:choice,prefs,disabled:false,onChange};
  const page=render(<EngineSelection {...props} modes={[]}/>);
  expect(screen.queryByRole("combobox")).toBeNull();
  page.rerender(<EngineSelection {...props} modes={["classic","v5"]}/>);
  expect(screen.queryByText(/experimental/)).toBeNull();
  fireEvent.change(screen.getByLabelText(/Tirada larga/),{target:{value:"fixed"}});
  expect(onChange).toHaveBeenCalledWith({...choice,fixed_run:true});
  expect((screen.getAllByText("Fijo")[1] as HTMLOptionElement).disabled).toBe(true);
});

it("shows fallback without treating a proposed brick as prescribed",()=>{
  const engine:EngineReceipt={choice:{...choice,mode:"optimized"},effective:"v5",preferences:prefs,
    version:"CONTROLLED_V1",volume:"HYBRID_VOLUME_V5",baseline:"v5",comparison:{},
    reasons:["RELEVANT_BOUNDARY_COVERAGE_INSUFFICIENT"],bricks:[]};
  render(<EngineSummary engine={engine}/>);
  expect(screen.getByRole("status").textContent).toContain("Faltan datos");
  expect(effectivePart(engine,"2027-01-07","RUN_EASY")).toBeUndefined();
  engine.effective="optimized";
  engine.bricks=[{day:"2027-01-07",identity:"b",sessions:2,minutes:60,allocated:"20",objective:"Ensayar",
    components:[{reference:"1",order:1,sport:"running",role:"RUN_EASY",minutes:30},
      {reference:"0",order:2,sport:"cycling",role:"BIKE_EASY",minutes:30}]}];
  expect(effectivePart(engine,"2027-01-07","BIKE_EASY")?.order).toBe(2);
});
