import type {DistributionReview} from "../../types/previewEvaluation";
import {dateLabel} from "./competitionLabels";
import {sessionLabel, sportLabel} from "./planningFormat";

const labels = {
  competition:"Competición", single:"Individual", complementary:"Doble complementaria",
  independent:"Doble independiente", brick:"Brick propuesto"
};
const reasons:Record<string,string> = {
  SEARCH_LIMIT_FALLBACK_RETAINED:"Se alcanzó el límite de búsqueda.",
  WORSE_SCORE_NOT_READY:"El calendario se ajusta peor a los criterios originales.",
  ADJACENT_COVERAGE_INCOMPLETE:"Faltan datos de semanas vecinas.",
  RELEVANT_BOUNDARY_COVERAGE_INSUFFICIENT:"No se puede comprobar toda la separación exterior.",
  REPAIR_NOT_RETAINED:"Se conserva la semana original por falta de una reparación validada.",
  NO_UNIFIED_EVALUATION:"Falta la evaluación conjunta.",
  RECOVERY:"Conflicto con la recuperación protegida.",
  INTENSITY_INCREASE:"Aumenta la concentración de intensidad."
};

export function DistributionCalendar({report,renderWorkout,applied=false}:{report:DistributionReview;applied?:boolean;
  renderWorkout?:(day:string,role:string)=>React.ReactNode}) {
  const {brick,items} = report;
  const order=(ref:string)=>brick?.components.find(c=>c.reference===ref)?.order??0;
  const ordered=[...items].sort((a,b)=>a.day.localeCompare(b.day)||order(a.reference)-order(b.reference));
  return <section aria-label="Calendario experimental">
    <h3>Distribución experimental · V1</h3>
    <p>{applied?"Calendario optimizado seleccionado.":"Se mantiene el calendario V5."} La propuesta prioriza el descanso y la separación de sesiones exigentes sobre el día preferido del largo.</p>
    <p>Pares exigentes demasiado próximos dentro de la semana · {report.before} en V5 y {report.after} en la propuesta.</p>
    {report.reasons.map(code=><p key={code}>{reasons[code]??`Restricción pendiente · ${code}`}</p>)}
    {brick&&<aside><h4>{applied?"Brick prescrito":"Brick propuesto"} · {dateLabel(brick.day)}</h4>
      <p>{brick.objective}. {brick.sessions} sesiones · {brick.minutes} min · Carga asignada {brick.allocated??"sin datos"}</p>
      <ol>{[...brick.components].sort((a,b)=>a.order-b.order).map(c=><li key={c.reference} value={c.order}>{sportLabel(c.sport)} · {sessionLabel(c.role)} · {c.minutes} min</li>)}</ol>
    </aside>}
    <div className="evaluation-table"><table><caption>Calendario y detalle de entrenamientos</caption>
      <thead><tr><th>Fecha V5</th><th>Propuesta</th><th>Entrenamiento</th></tr></thead>
      <tbody>{ordered.map(i=><tr key={i.reference}><td>{dateLabel(i.original)}</td><td>{dateLabel(i.day)}<br/><strong>{i.kind==="brick"&&brick?`Brick · ${order(i.reference)} de ${brick.sessions}`:labels[i.kind]}</strong>
        {i.day!==i.original&&!i.missed_long&&<p>{i.kind==="brick"?"Se agrupa con el otro componente del brick.":report.after<report.before?"Redistribución para separar sesiones exigentes.":"Ajuste conjunto de la semana según disponibilidad y descanso."}</p>}
        {i.missed_long&&<p>Fuera del día preferido del largo. {i.day===i.original?"Ya estaba desplazado en V5.":report.after<report.before?"El cambio de calendario reduce los pares exigentes próximos.":"Se redistribuyen las sesiones sin reducir los pares próximos."}</p>}{i.missed_rest&&<p>Ocupa un descanso preferido</p>}</td>
        <td>{sessionLabel(i.role)}{i.key&&" · Clave"}{i.kind!=="competition"&&renderWorkout?.(i.original,i.role)}</td></tr>)}</tbody>
    </table></div>
    <small>Solo el brick tiene orden prescrito. Sin horarios ni tiempos de transición estimados. {applied?"La aceptación conservará este calendario.":"La propuesta no se aplica al aceptar."}</small>
  </section>;
}
