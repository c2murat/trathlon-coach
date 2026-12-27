import {DistributionCalendar} from "./DistributionCalendar";
import {weeklyPhase} from "./WeeklyPhase";
import type {PlanningPreviewArtifact} from "../../types/planning";
import {useEffect,useRef,useState} from "react";
import type {ApiClient} from "../../services/apiClient";
import {dateLabel} from "./competitionLabels";
import {sessionLabel,sportLabel} from "./planningFormat";
import "./planningEvaluation.css";

import type {CalibrationReview,PreviewEvaluation,Value} from "../../types/previewEvaluation";

const number=(value:Value)=>value===null?"—":new Intl.NumberFormat("es-ES",{maximumFractionDigits:2}).format(Number(value));
const phases:Record<string,string>={BASE:"Base",BUILD:"Desarrollo",SPECIFIC:"Específica",TAPER:"Taper",COMPETITION:"Competición",RECOVERY:"Recuperación",MAINTENANCE:"Mantenimiento",PREPARATION:"Preparación"};
const differences:Record<string,string>={budget_vs_assigned:"Asignación menos presupuesto",assigned_vs_estimated:"Estimación menos asignación",budget_vs_estimated:"Estimación menos presupuesto"};
const methodLabels:Record<string,string>={heart_rate:"Frecuencia cardíaca",cycling_power:"Ciclismo: potencia",running_pace:"Carrera: ritmo",swimming_css:"Natación: CSS",strength_rpe:"Fuerza: esfuerzo percibido",duration_only:"Solo duración, sin intensidad completa",strength_duration:"Fuerza: duración",duration_fallback:"Duración sin referencia completa"};

function Calibration({report}:{report:CalibrationReview}){
 const labels:Record<string,string>={COMPLETE:"Completa",PARTIAL:"Parcial",UNAVAILABLE:"No disponible",MEDIUM:"Media",LOW:"Baja"};
 const methods=(values:string[])=>values.map(m=>methodLabels[m]??m).join(", ")||"Sin datos";
 return <section aria-label="Calibración experimental">
  <h3>Calibración experimental</h3>
  <p>Estimaciones en puntos de carga con datos anteriores al {dateLabel(report.cutoff)}. No miden con exactitud el esfuerzo fisiológico ni cambian el plan. El guion indica que falta evidencia.</p>
  <dl className="evaluation-grid">
   <div><dt>Workouts construidos</dt><dd>{number(report.constructed)}</dd></div>
   <div><dt>De ellos, sin asignar</dt><dd>{number(report.built_unassigned)}</dd></div>
   <div><dt>Prescrita original asignada</dt><dd>{number(report.original)}</dd></div>
   <div><dt>Entrenamiento calibrado</dt><dd>{number(report.calibrated)}</dd></div>
  </dl>
  {report.constructed_partial!==null&&<p>Subtotal parcial construido · {number(report.constructed_partial)}. El total no está disponible.</p>}
  {report.unassigned_partial!==null&&<p>Subtotal parcial sin asignar · {number(report.unassigned_partial)}.</p>}
  {report.competitions>0&&<p>Competiciones excluidas del total · {report.competitions}. Carga competitiva desconocida.</p>}
  <div className="evaluation-table"><table><caption>Carga por disciplina</caption>
   <thead><tr>{["Disciplina","Presupuesto","Asignada","Original","Calibrada","Cambio","Cobertura","Confianza original"].map(h=><th key={h} scope="col">{h}</th>)}</tr></thead>
   <tbody>{report.sports.map(s=><tr key={s.sport}><th scope="row">{sportLabel(s.sport)}</th>
    <td>{number(s.budget)}</td><td>{number(s.assigned)}</td><td>{number(s.original)}</td><td>{number(s.calibrated)}</td>
    <td>{number(s.difference)}</td><td>{labels[s.coverage]}</td><td>{labels[s.quality]}</td></tr>)}</tbody>
  </table></div>
  {report.sports.map(s=><details key={s.sport}>
   <summary>{sportLabel(s.sport)} · {s.fit.reason}</summary>
   <p>Método prescrito · {methods(s.methods)}. Método observado · {methods(s.historical_methods)}.</p>
   <p>Asignación menos presupuesto · {number(s.allocation_gap)}. Original menos asignación · {number(s.prescription_gap)}.</p>
   <p>Vínculos verificados · {s.verified} de {s.planned}. Comparaciones de trabajo principal · {s.matched_work}. Semanas de ajuste y validación · {s.fit.training} / {s.fit.validation}.</p>
   {s.duration_effect!==null&&<p>Medianas históricas por sesión · duración {number(s.duration_effect)}, diferencia restante de carga por tiempo {number(s.rate_effect)}.</p>}
   {s.fit.original_error!==null&&<p>Error absoluto mediano de validación · {number(s.fit.original_error)} antes y {number(s.fit.adjusted_error)} después. Factor individual · {number(s.fit.factor)}.</p>}
   {s.limitations.map(item=><p key={item}>{item}</p>)}
  </details>)}
  <details><summary>Fuentes y exclusiones</summary><p>{report.version} · {report.estimator}</p>
   {Object.entries(report.exclusions).map(([name,n])=><p key={name}>{name} · {n}</p>)}
  </details>
 </section>;
}

export function PlanningEvaluationPanel({client,previewId,fingerprint,athleteId,artifact,renderWorkout}:{renderWorkout?:(day:string,role:string)=>React.ReactNode;artifact?:PlanningPreviewArtifact;client:ApiClient;previewId:string;fingerprint:string;athleteId:string}){
 const [result,setResult]=useState<PreviewEvaluation|null>(null),[busy,setBusy]=useState(false),[selected,setSelected]=useState("");
 const generation=useRef(0),requestLock=useRef(false);
 const failed:PreviewEvaluation={status:"ERROR",summary:null,week:null,message:"No se ha podido obtener la evaluación. Puedes seguir revisando el calendario."};
 useEffect(()=>{const run=++generation.current;requestLock.current=false;setResult(null);setBusy(false);setSelected("");
  if(client.planningPreviewEvaluation)void client.planningPreviewEvaluation(previewId,undefined,true).then(value=>{if(run===generation.current)setResult(value)}).catch(()=>{if(run===generation.current)setResult(failed)});
  return()=>{generation.current++};
 },[client,previewId,fingerprint,athleteId]);
 const load=async(week?:string)=>{if(!client.planningPreviewEvaluation||requestLock.current)return;requestLock.current=true;const run=++generation.current;setBusy(true);
  try{const value=await client.planningPreviewEvaluation(previewId,week);if(run===generation.current){setResult(value.fingerprint&&value.fingerprint!==fingerprint?failed:value);if(!week&&value.summary)setSelected(value.summary.week_starts[0]??"")}}
  catch{if(run===generation.current)setResult(failed)}finally{if(run===generation.current){requestLock.current=false;setBusy(false)}}};
 if(!result)return null;
 const policies:Record<string,string>={LEGACY:"Clásica",HYBRID_VOLUME_V1:"Híbrida V1",HYBRID_VOLUME_V2:"Multiventana V2",HYBRID_VOLUME_V3:"Continuidad V3",HYBRID_VOLUME_V4:"Progresión V4",HYBRID_VOLUME_V5:"Recuperación V5"};
 const policy=result.server_policy?<p>Volumen de esta vista previa · <strong>{policies[result.stored_policy??""]??"Sin evidencia conservada"}</strong>. {result.automatic_frequency&&"La frecuencia automática utiliza la regla clásica. "}Configuración actual del servidor · {policies[result.server_policy]??"Desconocida"}.</p>:null;
 if(result.status==="DISABLED")return policy;
 const summary=result.summary,week=result.week;
 const phase=artifact && week ? weeklyPhase(artifact,week.start) : week?.phase;
 const quality:Record<string,string>={LOW:"Baja",MEDIUM:"Media",UNAVAILABLE:"No disponible"};
 return <section className="planning-summary planning-evaluation" aria-label="Evaluación del plan"><h2>Evaluación del plan</h2>{policy}<p>Resumen informativo de tu planificación. Los datos no disponibles no implican cumplimiento.</p>
 {busy&&<p role="status">Consultando evaluación…</p>}
 {(result.status==="ERROR"||result.status==="UNAVAILABLE")&&<p role="status">{result.message}</p>}
 {!summary?<button type="button" disabled={busy} onClick={()=>void load()}>Ver evaluación del plan</button>:<>
 <h3>Resumen del horizonte completo</h3><dl className="evaluation-grid"><div><dt>Semanas</dt><dd>{summary.weeks}</dd></div><div><dt>Sesiones previstas</dt><dd>{number(summary.planned)}</dd></div><div><dt>Construidas</dt><dd>{number(summary.constructed)}</dd></div><div><dt>Asignadas</dt><dd>{number(summary.assigned)}</dd></div><div><dt>No asignadas</dt><dd>{number(summary.unassigned)}</dd></div></dl>
 <p>Fases: {summary.phases.map(p=>phases[p]??p).join(", ")}</p>{[summary.planned,summary.constructed,summary.unassigned].some(v=>v===null)&&<p className="info-banner">Los campos con — no tienen evidencia conservada suficiente. Los previews anteriores mantienen sus limitaciones; no se reconstruye una intención a partir de las sesiones asignadas.</p>}
 <div className="evaluation-controls"><label>Semana de evaluación<select value={selected} onChange={event=>setSelected(event.target.value)}>{summary.week_starts.map(start=><option key={start} value={start}>{dateLabel(start)}</option>)}</select></label><button type="button" disabled={busy||!selected} onClick={()=>void load(selected)}>Consultar semana</button></div>
 {result.status==="PARTIAL"&&<p role="status">Evaluación parcial: algunas correspondencias u objetivos no están disponibles.</p>}
 </>}
 {week&&<article className="evaluation-week" aria-label="Evaluación semanal"><p className="eyebrow">SEMANA SELECCIONADA</p><h3>{dateLabel(week.start)} — {dateLabel(week.end)}</h3>{!phase&&<p>Fase semanal · No disponible</p>}{phase&&<p>Fase: {phases[phase]??phase} · {week.horizon_days===7?"Semana completa":`${week.horizon_days??"—"} días de horizonte`}{week.habitual_sessions!=null?` · Frecuencia habitual: ${week.habitual_sessions}`:""}. Las cantidades previstas reflejan las reglas de fase y horizonte existentes.</p>}<dl className="evaluation-grid"><div><dt>Previstas</dt><dd>{number(week.planned)}</dd></div><div><dt>Construidas esta semana</dt><dd>{number(week.constructed)}</dd></div><div><dt>Asignadas esta semana</dt><dd>{number(week.assigned)}</dd></div><div><dt>No asignadas esta semana</dt><dd>{number(week.unassigned)}</dd></div><div><dt>Duración prescrita</dt><dd>{week.duration_minutes===null?"—":`${number(week.duration_minutes)} min`}</dd></div></dl>
 <div className="evaluation-table"><table><caption>Frecuencia y volumen por disciplina</caption><thead><tr><th scope="col">Disciplina</th><th scope="col">Previstas</th><th scope="col">Asignadas</th><th scope="col">Construidas</th><th scope="col">Volumen comparable</th></tr></thead><tbody>{week.disciplines.map(d=><tr key={d.sport} className={`evaluation-sport evaluation-sport--${d.sport}`}><th scope="row">{sportLabel(d.sport)}</th><td>{number(d.expected)}</td><td>{number(d.assigned)}</td><td>{number(d.constructed)}</td><td>{d.comparable_volume_minutes===null?"—":`${number(d.comparable_volume_minutes)} min`}</td></tr>)}</tbody></table></div>
 {week.distribution&&<DistributionCalendar report={week.distribution} renderWorkout={renderWorkout}/>}
 <h3>Carga de la semana</h3><dl className="evaluation-grid"><div><dt>Presupuesto</dt><dd>{number(week.load.budget)}</dd></div><div><dt>Asignación</dt><dd>{number(week.load.assigned)}</dd></div><div><dt>Estimación</dt><dd>{number(week.load.estimated)}</dd></div></dl>{week.load.quality&&<p>Calidad de estimación: <strong>{quality[week.load.quality]??week.load.quality}</strong> · {week.load.unit??"puntos de carga"}</p>}<p>{week.load_note}</p>
 {week.calibration&&<Calibration report={week.calibration}/>}
 {Boolean(week.load.methods?.length)&&<details><summary>Cómo se calcula esta estimación</summary><ul>{week.load.methods?.map(method=><li key={method}>{methodLabels[method]??"Otro método existente"}</li>)}</ul><p>Se combinan métodos propios de cada disciplina. Sus puntos no garantizan equivalencia fisiológica entre deportes; la diferencia respecto al presupuesto es diagnóstica y no ajusta los entrenamientos.</p></details>}
 <ul>{week.differences.map(d=><li key={d.name}>{differences[d.name]??"Diferencia de planificación"}: {d.value===null?"No evaluable":number(d.value)}</li>)}</ul>
 {week.notices.length>0&&<div className="evaluation-observations" aria-label="Observaciones de planificación"><h3>Observaciones</h3>{week.notices.map(n=><p key={`${n.code}:${n.text}`}><strong>{n.category==="backed_constraint"?"Restricción respaldada":n.category==="planning_difference"?"Diferencia de planificación":"Información"}:</strong> {n.text}</p>)}</div>}
 <div className="evaluation-limitations"><h3>Limitaciones de información</h3>{week.limitations.map(text=><p key={text}>{text}</p>)}<p>— significa información no disponible o sin objetivo comparable; no equivale a cero. Las cantidades semanales se refieren solo a la semana seleccionada.</p></div>
 {Boolean(week.duration_decisions?.length)&&<details>
  <summary>Por qué se proponen estas duraciones</summary>
  <p>Objetivos antes de distribuir las sesiones. El historial describe tiempo observado y no garantiza capacidad ni intensidad.</p>
  {["HYBRID_VOLUME_V4","HYBRID_VOLUME_V5"].includes(result.stored_policy??"")&&<p>La progresión es condicional. Compara las series, el trabajo y las recuperaciones con la última sesión prevista del mismo tipo. La adaptación se confirma con los entrenamientos realizados.</p>}
  <ol>{week.duration_decisions?.map((decision,index)=><li key={index}>
   <strong>{sessionLabel(decision.role)}</strong> {decision.explanation}
  </li>)}</ol>
 </details>}
 </article>}
 </section>;
}
