import {useEffect,useRef,useState} from "react";
import type {ApiClient} from "../../services/apiClient";
import type {PlanningPreview,PlanConflictReview,PlanArchiveConfirmation} from "../../types/planning";
import {AppLink,navigate} from "../../app/usePathname";
import {dateLabel} from "./competitionLabels";
import {errorMessage} from "./planningFormat";
import {notifyPlanningChanged} from "./planningEvents";
import "./previewAcceptance.css";

export function PreviewAcceptance({client,preview,athleteId,disabled=false}:{client:ApiClient;preview:PlanningPreview;athleteId:string;disabled?:boolean}){
 const [review,setReview]=useState<PlanConflictReview|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState("");
 const [acks,setAcks]=useState<Record<string,{full:boolean;outside:boolean}>>({});
 const lock=useRef(false),generation=useRef(0),dialog=useRef<HTMLDivElement>(null),trigger=useRef<HTMLButtonElement>(null);
 useEffect(()=>{generation.current++;lock.current=false;setBusy(false);setReview(null);setError("");setAcks({});return()=>{generation.current++}},[client,preview.id,preview.artifact.fingerprint,athleteId]);
 useEffect(()=>{if(review)dialog.current?.querySelector<HTMLButtonElement>("button")?.focus()},[review]);
 const close=()=>{setReview(null);setAcks({});trigger.current?.focus()};
 const read=async()=>{
  if(!client.planningPreviewConflicts)return null;
  const value=await client.planningPreviewConflicts(preview.id);
  if(value.preview_id!==preview.id||value.fingerprint!==preview.artifact.fingerprint)throw new Error("fingerprint");
  return value;
 };
 const accept=async(confirmations?:PlanArchiveConfirmation[])=>{
  if(lock.current||disabled||!client.acceptPlanningPreview)return;
  lock.current=true;setBusy(true);setError("");const run=generation.current;
  try{
   if(!confirmations){
    const value=await read();if(run!==generation.current)return;
    if(value?.conflicts.length){setAcks({});setReview(value);return}
   }
   const result=confirmations?await client.acceptPlanningPreview(preview.id,preview.artifact.fingerprint,confirmations):await client.acceptPlanningPreview(preview.id,preview.artifact.fingerprint);
   if(run!==generation.current)return;
   notifyPlanningChanged(athleteId,result.training_plan_id);
   navigate(`/calendar/training-plans/${result.training_plan_id}`);
  }catch(cause){
   if(run!==generation.current)return;
   setError(errorMessage(cause));
   // A concurrent plan/state change requires a NEW review, never an auto-retry.
   try{const value=await read();if(run===generation.current){setAcks({});setReview(value?.conflicts.length?value:null)}}catch{/* keep original error */}
  }finally{if(run===generation.current){lock.current=false;setBusy(false)}}
 };
 const ready=review?.conflicts.every(p=>acks[p.plan_id]?.full&&(!(p.sessions_before||p.sessions_after)||acks[p.plan_id]?.outside))??false;
 return <>
 {error&&!review&&<p role="alert" className="error-banner">{error}</p>}
 <button ref={trigger} className="button button--primary" disabled={busy||disabled} onClick={()=>void accept()}>{busy?"Aceptando…":"Aceptar plan"}</button>
 {review&&<div className="plan-conflict-overlay"><div ref={dialog} role="dialog" aria-modal="true" aria-labelledby="plan-conflict-title" className="plan-conflict-dialog" onKeyDown={event=>{
  if(event.key==="Escape"&&!busy){event.preventDefault();close()}
  if(event.key==="Tab"){
   const nodes=dialog.current?.querySelectorAll<HTMLElement>('button:not([disabled]),a[href],input:not([disabled])');
   if(nodes?.length){const first=nodes[0],last=nodes[nodes.length-1];if(event.shiftKey&&document.activeElement===first){event.preventDefault();last.focus()}else if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first.focus()}}
  }
 }}>
 <h2 id="plan-conflict-title">Resolver conflicto de planificación</h2>
 {error&&<p role="alert" className="error-banner">{error}</p>}
 <p>El preview sigue pendiente. No se ha archivado ni aceptado ningún plan.</p>
 <button type="button" className="button" disabled={busy} onClick={close}>Mantener el plan anterior y cancelar</button>
 {review.conflicts.map(p=><article key={p.plan_id}>
  <h3>{p.title||"Plan anterior"}</h3><p>Estado: {p.status==="draft"?"Borrador":"Activo"}. {dateLabel(p.start_date)} — {dateLabel(p.end_date)}</p>
  <p>Coincidencia: {dateLabel(p.overlap_start)} — {dateLabel(p.overlap_end)}. {p.affected_sessions} sesiones afectadas de {p.total_sessions}. {p.linked_sessions} sesiones con actividades vinculadas ({p.affected_linked_sessions} en el periodo).</p>
  <AppLink to={`/calendar/training-plans/${p.plan_id}`}>Revisar plan anterior e historial</AppLink>
  <p>Archivar el plan completo lo retira del calendario mensual, anual y lista. Sus sesiones, workouts, actividades, vínculos e historial se conservan y pueden consultarse en el plan archivado. El nuevo plan se aceptará como borrador; no se activará automáticamente.</p>
  <label><input type="checkbox" disabled={busy} checked={acks[p.plan_id]?.full??false} onChange={event=>setAcks(a=>({...a,[p.plan_id]:{outside:a[p.plan_id]?.outside??false,full:event.target.checked}}))}/>Autorizo archivar este plan completo y aceptar el nuevo</label>
  {(p.sessions_before>0||p.sessions_after>0)&&<><p className="info-banner">También dejarán de mostrarse {p.sessions_before} sesiones anteriores y {p.sessions_after} posteriores al nuevo horizonte. No se borrarán ni se transferirán al nuevo plan.</p><label><input type="checkbox" disabled={busy} checked={acks[p.plan_id]?.outside??false} onChange={event=>setAcks(a=>({...a,[p.plan_id]:{full:a[p.plan_id]?.full??false,outside:event.target.checked}}))}/>Confirmo expresamente el efecto sobre las sesiones fuera del horizonte</label></>}
 </article>)}
 <p>Sustituir solo un tramo no está disponible: requeriría separar la vigencia del plan de la de sus sesiones. No se modificarán entrenamientos realizados.</p>
 <p>Para ajustar fechas, cancela esta aceptación y genera otro preview con el periodo elegido.</p><AppLink to="/calendar/planning/new">Generar otro preview</AppLink>
 <p>Para revertir posteriormente: archiva explícitamente el nuevo plan y restaura el anterior como borrador cuando no haya solapamientos.</p>
 <button type="button" className="button button--primary" disabled={busy||!ready} onClick={()=>void accept(review.conflicts.map(p=>({plan_id:p.plan_id,review_token:p.review_token,acknowledge_full_archive:acks[p.plan_id].full,acknowledge_outside_horizon:acks[p.plan_id].outside})))}>{busy?"Confirmando…":"Archivar y aceptar como borrador"}</button>
 </div></div>}
 </>;
}
