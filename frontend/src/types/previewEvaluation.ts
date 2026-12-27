export type Value=string|number|null;
export interface DistributionReview {
 version:"DISTRIBUTION_V1"; activation_authorized:false; fallback:"V5";
 before:number; after:number; reasons:string[]; coverage:string[]; comparison:string;
 items:Array<{reference:string;role:string;original:string;day:string;minutes:number|null;key:boolean;
   kind:"single"|"competition"|"complementary"|"independent"|"brick";missed_long:boolean;missed_rest:boolean}>;
 brick:null|{identity:string;objective:string;day:string;sessions:number;minutes:number;allocated:Value;
   components:Array<{reference:string;order:number;sport:string;role:string;minutes:number}>};
}
export interface CalibrationReview {
 version:string; estimator:string; cutoff:string; competitions:number;
 original:Value; constructed_partial:Value; unassigned_partial:Value; constructed:Value; built_unassigned:Value; calibrated:Value; exclusions:Record<string,number>;
 sports:Array<{
  sport:string; budget:Value; assigned:Value; original:Value; calibrated:Value; difference:Value;
  allocation_gap:Value; prescription_gap:Value; methods:string[]; quality:string; coverage:string;
  planned:number; verified:number; matched_work:number; historical_methods:string[];
  duration_effect:Value; rate_effect:Value; limitations:string[];
  fit:{training:number;validation:number;reason:string;factor:Value;original_error:Value;adjusted_error:Value};
 }>;
}
export interface PreviewEvaluation {
 automatic_frequency?:boolean|null;stored_policy?:string|null;server_policy?:string|null;
 status:"DISABLED"|"AVAILABLE"|"PARTIAL"|"UNAVAILABLE"|"ERROR";fingerprint?:string|null;message:string;
 summary:{weeks:number;phases:string[];planned:number|null;constructed:number|null;assigned:number;unassigned:number|null;week_starts:string[]}|null;
 week:{distribution?:DistributionReview;calibration?:CalibrationReview;start:string;end:string;phase?:string|null;habitual_sessions?:number|null;horizon_days?:number|null;planned:Value;constructed:Value;assigned:Value;unassigned:Value;duration_minutes:Value;
 duration_decisions?:Array<{role:string;explanation:string}>;
 disciplines:Array<{sport:string;expected:Value;assigned:Value;constructed:Value;comparable_volume_minutes:Value}>;
 load:{budget:Value;assigned:Value;estimated:Value;quality?:string|null;coverage?:string|null;methods?:string[];unit?:string};differences:Array<{name:string;value:Value;coverage:string}>;
 notices:Array<{code:string;text:string;category:string;severity:string|null}>;limitations:string[];load_note:string}|null;
}
