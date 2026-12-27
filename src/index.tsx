import {scan} from "./runes/scan";
import {addEventListener, removeEventListener, callable, definePlugin, useQuickAccessVisible} from "@decky/api";
import {PanelSection, PanelSectionRow as Row, ButtonItem, DropdownItem, ToggleField, staticClasses} from "@decky/ui";
import {useEffect,useState} from "react";
import {FaCoins} from "react-icons/fa";

type Gear={name:string,base:string,rarity:string,mods:{id:string,label:string,min:number}[]};
type Reply={match?:string,bounds?:Record<string,number>,attempts?:number,automatic?:boolean,warning?:string,error?:string,leagues?:string[],item?:Gear,raw?:string,source?:string,rows?:string[]};
const query=callable<[string,string,string,string[]],Reply>("query");
const key="DeckQuote.league";
type History={enabled:boolean,last:string,history:{name:string,stack:number,price:string,best:boolean}[]};
const show=callable<[string,string],void>("show");
const settings=callable<[boolean|null],History>("settings");
const chunk=callable<[number,number],string>("chunk");
const rewards=callable<[number,Awaited<ReturnType<typeof scan>>,string],void>("rewards");
const modeKey="DeckQuote.runeshape";
let activeFrame=0;
async function screenshot(serial:number,size:number){
  activeFrame=serial;
  try{
    const pieces:Uint8Array[]=[];
    for(let offset=0;offset<size;){
      const encoded=await chunk(serial,offset);
      if(!encoded||serial!==activeFrame)return;
      const part=Uint8Array.from(atob(encoded),ch=>ch.charCodeAt(0));
      pieces.push(part);
      offset+=part.length;
    }
    const rows=await scan(new Blob(pieces as BlobPart[]));
    if(serial===activeFrame)await rewards(serial,rows,localStorage.getItem(key)||"");
  }catch(e){
    if(serial===activeFrame)await show("Runeshape",e instanceof Error?e.message:"Scan failed.");
  }
}
let latest="";
let running=false;
async function triggered(raw:string,message:string){
  if(running)return;
  if(raw)latest=raw;
  running=true;
  try{
    if(!raw)throw Error(message || "No new item detected.");
    const info=await query("leagues","","",[]);
    const list=info.leagues||[];
    const saved=localStorage.getItem(key)||"";
    const league=list.includes(saved)?saved:list[0];
    if(!league)throw Error(info.error||"League lookup failed. Run Test connection.");
    const data=await query("read",raw,league,[]);
    if(!data.item)throw Error(data.error||"Unsupported item.");
    const res=await query("auto",raw,league,[]);
    const note=res.match ? res.match+" · " : "";
    await show(data.item.name,note+(res.rows?.[0]||res.error||"No price")+" · "+league);
  }catch(e){
    await show("DeckQuote",e instanceof Error?e.message:"Check Decky connection.");
  }finally{running=false}
}
function Panel(){
  const visible=useQuickAccessVisible();
  const [status,setStatus]=useState<History>();
  async function refresh(enabled:boolean|null){
    const r=await settings(enabled);
    if(enabled!==null)localStorage.setItem(modeKey,String(enabled));
    setStatus(r);
  }
  const [leagues,setLeagues]=useState<string[]>([]);
  const [league,setLeague]=useState("");
  const [data,setData]=useState<Reply>({});
  const [result,setResult]=useState<Reply>({});
  const [filters,setFilters]=useState<string[]>([]);
  const [busy,setBusy]=useState("");
  const [warning,setWarning]=useState("");
  const [report,setReport]=useState<Reply>();
  const item=data.item;
  async function diagnose(){
    if(busy)return;
    setBusy("Testing market services…");setReport(undefined);
    try{
      const r=await query("diagnostics","",league,[]);
      setReport(r);
      if(r.leagues?.length){
        setLeagues(r.leagues);
        setWarning(r.warning||"");
        if(!r.leagues.includes(league)){setLeague(r.leagues[0]);setResult({})}
      }
    }catch{setReport({error:"Decky backend unreachable."})}
    finally{setBusy("")}
  }
  async function check(raw:string,l:string,ids:string[]){
    setBusy("Checking market…");
    setResult(await query("price",raw,l,ids));
  }
  async function run(read:boolean){
    if(busy)return;
    setBusy("Loading…"); setResult({});setReport(undefined);
    try{
      let l=league;
      if(!l||read){
        const res=await query("leagues","","",[]);
        const list=res.leagues || [];
        if(!list.length){setResult({error:res.error||"No leagues found."});return}
        const saved=localStorage.getItem(key)||"";
        l=list.includes(saved)?saved:list[0];
        setLeague(l);setLeagues(list);setWarning(res.warning||"");
      }
      if(!read){await check(data.raw!,l,filters);return}
      setData({});setFilters([]);
      const raw=latest;
      if(!raw)return;
      const res=await query("read",raw,l,[]);
      if(!res.item){setResult(res);return}
      setData(res);
      setBusy("Finding comparable listings…");
      const quote=await query("auto",raw,l,[]);
      setFilters(Object.keys(quote.bounds||{}));
      setResult(quote);
    }catch{setResult({error:"Decky connection failed. Reopen the panel."})}
    finally{setBusy("")}
  }
  useEffect(()=>{
    if(!visible)return;
    void refresh(null);void run(true);
    const tick=setInterval(()=>void refresh(null),2000);
    return ()=>clearInterval(tick);
  },[visible]);
  return <PanelSection>
    <Row><ToggleField label="Runeshape scan" description="Steam + R1 · Reads new PoE 2 screenshots locally. Prices stay on screen for 15 seconds." checked={!!status?.enabled} onChange={v=>void refresh(v)}/></Row>
    {status?.last && <Row><div style={{fontSize:13,lineHeight:1.6}}>
      <div>{status.last}</div>
      {status.history.map((r,i)=><div key={i} style={{color:r.best?"#ffd487":"#78decc"}}>{r.stack}× {r.name} · {r.price}</div>)}
    </div></Row>}
    {!!leagues.length && <Row><DropdownItem label="League" layout="below" disabled={!!busy}
      selectedOption={league} rgOptions={leagues.map(label=>({label,data:label}))}
      onChange={({data:l})=>{localStorage.setItem(key,l);setLeague(l);setResult({})}}/></Row>}
    <Row><div style={{background:"#122431",borderLeft:"3px solid #64d5bd",padding:"12px",borderRadius:5,fontSize:14,lineHeight:1.5,overflowWrap:"anywhere"}}>
      {warning && <div style={{color:"#ffd487",fontSize:12}}>{warning}</div>}
      <div style={{color:"#78decc",letterSpacing:1,fontSize:11}}>POE 2 · {item?.rarity.toUpperCase()||"PRICE CHECK"}</div>
      {item && <div style={{fontSize:18,fontWeight:600}}>{item.name}</div>}
      {item && item.name!==item.base && <div>{item.base}</div>}
      <div style={{color:"#ffd487"}}>{busy||result.error}</div>
      {result.match && <div style={{color:"#ffd487"}}>{result.automatic?"Auto":"Manual"} · {result.match}</div>}
      {result.match?.includes("Base only") && <div style={{fontSize:13}}>Reference only. Ignores your modifiers.</div>}
      {result.rows?.map(row=><div key={row} style={{marginTop:6,fontWeight:600}}>{row}</div>)}
      <div style={{fontSize:12,color:"#b0c7d5"}}>{result.source}</div>
      {!!result.attempts && result.attempts>1 && result.rows && <div style={{fontSize:12}}>Expanded search · step {result.attempts}</div>}
      {item?.rarity==="Unique" && <div>All rolls and variants</div>}
      {!item && !busy && <div>Gear only · select an item and press F8. For Runeshape use Steam + R1.</div>}
    </div></Row>
    <Row><ButtonItem layout="below" disabled={!!busy} onClick={()=>run(true)}>Auto price last scan</ButtonItem></Row>
    {item && <Row><ButtonItem layout="below" disabled={!!busy} onClick={()=>run(false)}>Manual search · 80%</ButtonItem></Row>}
    {!!item?.mods.length && <Row><div>Optional filters</div></Row>}
    {item?.mods.map((m,i)=><Row key={i}><ToggleField label={m.label} description={result.bounds?.[m.id]!==undefined?"Matched minimum "+result.bounds[m.id]:"Manual minimum "+m.min}
      checked={filters.includes(m.id)} disabled={!!busy} onChange={v=>{
        setFilters(v?[...filters,m.id]:filters.filter(id=>id!==m.id));setResult({})
      }}/></Row>)}
    <Row><ButtonItem layout="below" disabled={!!busy} onClick={diagnose}>Test connection</ButtonItem></Row>
    {report && <Row><div style={{fontSize:14,lineHeight:1.6,overflowWrap:"anywhere"}}>
      {report.error||report.source}
      {report.rows?.map((line,i)=><div key={i} style={{color:line.endsWith("· OK")?"#78decc":"#ffd487"}}>{line}</div>)}
    </div></Row>}
    <Row><div style={{fontSize:12,opacity:.8}}>v0.3.0 · Asking prices only. Gear uses up to 10 low listings. Check the league and filters before selling.</div></Row>
  </PanelSection>
}
export default definePlugin(()=>{
  const handler=addEventListener("scan",triggered);
  const frame=addEventListener("screenshot",screenshot);
  void settings(localStorage.getItem(modeKey)==="true");
  return {
    onDismount:()=>{
      removeEventListener("scan",handler);removeEventListener("screenshot",frame);
      activeFrame=-1;
    },
    name:"DeckQuote",titleView:<div className={staticClasses.Title}>DeckQuote</div>,
    content:<Panel/>,icon:<FaCoins/>
  }
});
