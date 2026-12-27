import {useState} from "react";
import type {BrickPart,EngineChoice,EngineReceipt,PlanningMode,PlanningPreferences} from "../../types/planning";
import {DistributionCalendar} from "./DistributionCalendar";
import {dateLabel} from "./competitionLabels";
import {sessionLabel} from "./planningFormat";

export const modeLabels:Record<PlanningMode,string>={
  classic:"Convencional",v5:"Individualizada V5",optimized:"V5 con optimización experimental"
};
const days=["lunes","martes","miércoles","jueves","viernes","sábado","domingo"];

export function EngineSelection({modes,value,prefs,onChange,disabled}:{
  modes:PlanningMode[];value?:EngineChoice;prefs:PlanningPreferences;
  onChange:(value?:EngineChoice)=>void;disabled:boolean
}){
  if(!modes.length)return null;
  return <fieldset className="planning-preferences" disabled={disabled}>
    <legend>Planificación de esta vista previa</legend>
    <label>Motor de planificación
      <select value={value?.mode??""} onChange={event=>{
        const mode=event.target.value as PlanningMode;
        onChange(mode?{mode,fixed_run:value?.fixed_run??false,fixed_bike:value?.fixed_bike??false}:undefined);
      }}>
        <option value="">Configuración habitual del servidor</option>
        {modes.map(m=><option key={m} value={m}>{modeLabels[m]}</option>)}
      </select>
    </label>
    {value?.mode==="optimized"&&<p>Se comprobará el calendario completo. Si no supera la validación se mantiene V5. Puede tardar varios minutos.</p>}
    {value&&<>
      <p>Un día fijo es obligatorio. Un día preferido puede cambiar. Estas reglas solo se aplican a esta generación.</p>
      {(["run","bike"] as const).map(sport=>{
        const day=prefs[`preferred_long_${sport}_day`];
        const field=sport==="run"?"fixed_run":"fixed_bike";
        return <label key={sport}>{sport==="run"?"Tirada larga":"Bici larga"} · {day==null?"sin día elegido":days[day]}
          <select value={value[field]?"fixed":"preferred"} onChange={event=>onChange({...value,[field]:event.target.value==="fixed"})}>
            <option value="preferred">Preferido y flexible</option>
            <option value="fixed" disabled={day==null}>Fijo</option>
          </select>
        </label>
      })}
    </>}
  </fieldset>;
}

export function BrickLabel({part}:{part:BrickPart}){
  return <p><strong>Brick · {part.order} de {part.total}</strong> · {part.objective}</p>;
}

export function effectivePart(engine:EngineReceipt|undefined,date:string,role:string){
  const brick=engine?.bricks.find(b=>b.day===date);
  const component=brick?.components.find(c=>c.role===role);
  return brick&&component?{identity:brick.identity,order:component.order,total:brick.sessions,objective:brick.objective}:undefined;
}

export function EngineSummary({engine}:{engine:EngineReceipt}){
  const starts=Object.keys(engine.comparison).sort();
  const [selected,setSelected]=useState(starts.find(k=>engine.comparison[k].brick)??starts[0]);
  const report=engine.comparison[selected];
  const applied=engine.effective==="optimized";
  return <section className="planning-summary planning-evaluation" aria-label="Motor efectivo">
    <h2>{modeLabels[engine.effective]}</h2>
    <p>{engine.version} · {engine.volume} · La estimación de carga conserva su incertidumbre.</p>
    {engine.reasons.length>0&&<p role="status">Se mantiene V5. La propuesta experimental no se puede aceptar.
      {engine.reasons.includes("SEARCH_LIMIT_FALLBACK_RETAINED")&&" Se agotó el límite de búsqueda."}
      {engine.reasons.includes("RELEVANT_BOUNDARY_COVERAGE_INSUFFICIENT")&&" Faltan datos de semanas vecinas."}
      {engine.reasons.includes("REST_DAY")&&" Hay sesiones en días de descanso preferidos."}
      {engine.reasons.includes("CONCENTRATION")&&" Aumenta la concentración de entrenamientos."}
      {engine.reasons.includes("WORSE_SCORE_NOT_READY")&&" Alguna semana empeora según los criterios de V5."}
      {engine.reasons.includes("VALIDATION_INCOMPLETE")&&" No se completó la validación."}
      {engine.reasons.includes("NO_SPECIFIC_BENEFIT")&&" No se acreditó un beneficio específico."}
      </p>}
    {(["run","bike"] as const).map(s=>{
      const day=engine.preferences[`preferred_long_${s}_day`];
      const fixed=s==="run"?engine.choice.fixed_run:engine.choice.fixed_bike;
      return <p key={s}>{sessionLabel(s==="run"?"RUN_LONG":"BIKE_LONG")} · {day==null?"Sin preferencia":days[day]+(fixed?" · Fijo":" · Preferido y flexible")}</p>;
    })}
    {report&&<>
      <label>Semana para comparar
        <select value={selected} onChange={e=>setSelected(e.target.value)}>
          {starts.map(k=><option value={k} key={k}>{dateLabel(k)}{engine.comparison[k].brick?" · Brick":""}</option>)}
        </select>
      </label>
      <DistributionCalendar report={report} applied={applied}/>
    </>}
  </section>;
}
