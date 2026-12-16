export const planningChangedEvent="tricoach:planning-changed";
export function notifyPlanningChanged(athleteId:string,planId:string){
 window.dispatchEvent(new CustomEvent(planningChangedEvent,{detail:{athleteId,planId}}));
}
