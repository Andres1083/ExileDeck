// "Top mods" preset: pick the filters that usually drive the price, by item category.
export const TOP_PCT=90;

type TMod={id:string,label:string,roll:number|null,kind?:string};
type TExtra={id:string,label:string,kind:string,default?:boolean,group?:string,sources?:string[]};

export function topPicks(category:string|undefined,mods:TMod[],extras:TExtra[],pseudo:boolean){
  const cat=category||"";
  const weapon=cat.startsWith("weapon.");
  const caster=/\.(wand|staff|sceptre|focus)$/.test(cat);
  const jewellery=cat.startsWith("accessory.");
  const defensive=jewellery||cat.startsWith("armour.");

  const picked=extras.filter(e=>e.kind==="property" && e.default);
  if(pseudo && defensive){
    const res=extras.filter(e=>e.kind==="pseudo" && e.group==="res");
    const best=res.find(e=>/total Resistance/i.test(e.label))||res.find(e=>e.default)||res[res.length-1];
    if(best)picked.push(best);
    if(jewellery)picked.push(...extras.filter(e=>e.kind==="pseudo" && e.group==="attr" && e.default));
  }
  const covered=new Set<string>();
  for(const e of picked)for(const s of e.sources||[])covered.add(s);

  const wanted:RegExp[]=[/Level of .*Skills/i,/to Spirit$/i];
  if(defensive)wanted.push(/to maximum Life$/i,/Resistances?$/i,/Cannot be /i);
  if(cat==="armour.boots")wanted.push(/Movement Speed/i);
  if(jewellery||cat==="armour.helmet")wanted.push(/Rarity of Items/i,/Critical/i);
  if(["armour.gloves","armour.quiver","accessory.ring","accessory.amulet"].includes(cat))
    wanted.push(/Attack Speed/i,/Critical/i,/^Adds .* to Attacks$/i);
  if(caster)wanted.push(/Spell.*Damage|increased .* Damage$|Cast Speed|Critical|as Extra/i);
  else if(weapon)wanted.push(/Critical|as Extra/i);
  if(jewellery)wanted.push(/increased .* Damage$|Cast Speed/i);

  const chosen=mods.filter(m=>(!m.kind||["explicit","implicit","fractured","desecrated"].includes(m.kind))
    && !covered.has(m.id) && wanted.some(r=>r.test(m.label.trim())));
  return {mods:chosen,extras:picked};
}

/** Movement speed tiers are far apart, so it keeps the item's own value. */
export function topPercent(label:string){return /Movement Speed/i.test(label)?100:TOP_PCT}
