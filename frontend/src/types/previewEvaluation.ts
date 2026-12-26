export type Value=string|number|null;
export interface PreviewEvaluation {
 automatic_frequency?:boolean|null;stored_policy?:string|null;server_policy?:string|null;
 status:"DISABLED"|"AVAILABLE"|"PARTIAL"|"UNAVAILABLE"|"ERROR";fingerprint?:string|null;message:string;
 summary:{weeks:number;phases:string[];planned:number|null;constructed:number|null;assigned:number;unassigned:number|null;week_starts:string[]}|null;
 week:{start:string;end:string;phase?:string|null;habitual_sessions?:number|null;horizon_days?:number|null;planned:Value;constructed:Value;assigned:Value;unassigned:Value;duration_minutes:Value;
 duration_decisions?:Array<{role:string;explanation:string}>;
 disciplines:Array<{sport:string;expected:Value;assigned:Value;constructed:Value;comparable_volume_minutes:Value}>;
 load:{budget:Value;assigned:Value;estimated:Value;quality?:string|null;coverage?:string|null;methods?:string[];unit?:string};differences:Array<{name:string;value:Value;coverage:string}>;
 notices:Array<{code:string;text:string;category:string;severity:string|null}>;limitations:string[];load_note:string}|null;
}
