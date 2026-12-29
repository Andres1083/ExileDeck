// Helpers for two-value "X to Y" modifiers (e.g. "Adds 6 to 222 Lightning Damage to Attacks").
// The trade API stores such a stat as a single value, the average (X + Y) / 2, and filters it by min/max.
// The UI shows and edits the minimum as "X to Y"; the average is only used when building the query.

export type RangeMod={roll:number|null,lo?:number,hi?:number};

export const RANGE_STEP=5; // percentage points per −/+ press
const PERCENT_STEPS_DESC=[100,95,90,85,80,75,70,65,60,55,50,45,40,35,30,25,20,15,10,5];

export function isRangeMod(m:RangeMod):boolean{
  return typeof m.lo==="number" && typeof m.hi==="number" && m.hi>=m.lo && m.roll!==null;
}

export function roundHalfUp(x:number){return Math.floor(x+0.5)}

export function scaledRange(lo:number,hi:number,scalePct:number):[number,number]{
  let a=Math.max(0,roundHalfUp(lo*scalePct/100));
  let b=Math.max(0,roundHalfUp(hi*scalePct/100));
  if(a>b){const t=a;a=b;b=t}
  return [a,b];
}

/** Trade minimum (an average) for the shown "X to Y"; floored so an item meeting the shown range is never excluded. */
export function rangeQueryMin(lo:number,hi:number,scalePct:number|null):number|null{
  if(scalePct===null||scalePct<=0)return null;
  const [a,b]=scaledRange(lo,hi,scalePct);
  if(a<=0&&b<=0)return null;
  return Math.floor((a+b)/2+1e-9);
}

/** Recover the scale behind a searched average minimum (prefers the current Roll % and 5% steps). */
export function rangeScaleForMin(lo:number,hi:number,minimum:number|null|undefined,percent:number):number|null{
  if(minimum===null||minimum===undefined)return null;
  const candidates:number[]=[];
  if(percent>0)candidates.push(percent);
  candidates.push(...PERCENT_STEPS_DESC);
  for(const s of candidates){
    if(rangeQueryMin(lo,hi,s)===minimum)return s;
  }
  const avg=(lo+hi)/2;
  return avg?minimum/avg*100:0;
}

export function nudgeScale(scale:number|null,dir:-1|1):number|null{
  const base=scale===null?80:scale;
  const next=Math.max(0,Math.min(100,base+dir*RANGE_STEP));
  return next<=0?null:next;
}

export function rangeText(lo:number,hi:number,scalePct:number|null){
  if(scalePct===null)return "Any";
  const [a,b]=scaledRange(lo,hi,scalePct);
  return `≥ ${a} to ${b}`;
}
