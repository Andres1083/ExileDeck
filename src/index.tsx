import {scan} from "./runes/scan";
import {addEventListener, removeEventListener, callable, definePlugin, useQuickAccessVisible} from "@decky/api";
import {PanelSection, PanelSectionRow as Row, ButtonItem, DropdownItem, ToggleField, TextField, staticClasses} from "@decky/ui";
import {useEffect,useState} from "react";
import {FaCoins} from "react-icons/fa";

type Gear={name:string,base:string,rarity:string,mods:{id:string,label:string,min:number}[]};
type Coin={code:string,name:string};
type Quote=Coin & {amount:string,low?:string,high?:string,count?:number};
type Reply={checkedAt?:string,quotes?:Quote[],total?:string|null,sample?:number,details?:string[],gems?:string[],match?:string,bounds?:Record<string,number>,attempts?:number,automatic?:boolean,warning?:string,error?:string,leagues?:string[],item?:Gear,raw?:string,source?:string,rows?:string[]};
const query=callable<[string,string,string,string[]],Reply>("query");
const key="DeckQuote.league";
type History={enabled:boolean,last:string,history:{name:string,stack:number,price:string,coin?:Coin,best:boolean}[]};
const showQuote=callable<[Gear,Reply,string],void>("show_quote");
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
async function autoPrice(raw:string,league:string){
  const result=await query("auto",raw,league,[]);
  result.checkedAt=new Date().toLocaleTimeString("en-GB",{hour:"2-digit",minute:"2-digit"});
  return result;
}
let latest="";
let lastQuote:{raw:string,league:string,result:Reply}|undefined;
let running=false;
async function triggered(raw:string,message:string){
  if(running)return;
  if(raw){latest=raw;lastQuote=undefined}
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
    const res=await autoPrice(raw,league);
    if(res.quotes?.length || res.sample!==undefined){
      lastQuote={raw,league,result:res};
      await showQuote(data.item,res,league);
    }else await show(data.item.name,res.error||"No price available.");
  }catch(e){
    await show("DeckQuote",e instanceof Error?e.message:"Check Decky connection.");
  }finally{running=false}
}
function Amount({coin,amount}:{coin:Coin,amount:string}){
  const color=({ex:"#ffce6b",div:"#d4c4ff",c:"#9cdbff"} as Record<string,string>)[coin.code]||"#78decc";
  return <span style={{display:"inline-flex",alignItems:"center",gap:6,fontWeight:600}}>
    {amount}
    <span style={{display:"inline-block",textAlign:"center",width:26,lineHeight:"26px",borderRadius:"50%",border:"1px solid "+color,color,fontSize:coin.code.length>3?9:12}}>{coin.code}</span>
    <span style={{fontSize:13}}>({coin.name})</span>
  </span>
}

function QuoteView({result}:{result:Reply}){
  const {quotes,total,sample,match}=result;
  return <>
    {sample!==undefined && <div style={{background:"#1e3847",margin:"8px -12px",padding:"7px 12px",fontSize:13}}>
      <b>{total==null?"Matches unknown":total+(total==="1"?" match":" matches")}</b>
      <span style={{color:sample<3?"#ffd487":"#78decc"}}> · {sample} {sample===1?"price":"prices"} used</span>
    </div>}
    {result.checkedAt && <div style={{fontSize:12,color:"#b0c7d5"}}>Checked at {result.checkedAt}</div>}
    {result.error && <div style={{color:"#ffd487"}}>{result.error}</div>}
    {!!quotes?.length && <div style={{fontSize:12,color:"#b0c7d5"}}>{result.source}</div>}
    {quotes?.map(q=><div key={q.name} style={{padding:"7px 0",borderBottom:"1px solid #34505f",fontSize:19}}>
      <Amount coin={q} amount={q.amount}/>
      {q.count!==undefined && <div style={{fontSize:13,color:"#b0c7d5"}}>
        {q.low===q.high?"Ask "+q.low:"Range "+q.low+"–"+q.high} · {q.count} {q.count===1?"listing":"listings"}
      </div>}
    </div>)}
    {match && <div style={{marginTop:6,color:/Base only|Offline/.test(match)?"#ffd487":"#78decc"}}>
      {result.automatic?"Auto":"Manual"} · {match}{(result.attempts||0)>1?" · Step "+result.attempts:""}
    </div>}
    {result.details?.map((line,i)=><div key={i} style={{fontSize:13,color:"#c7d9e3"}}>{line}</div>)}
  </>
}

function GemLookup({league}:{league:string}){
  const [catalog,setCatalog]=useState<string[]>([]);
  const [search,setSearch]=useState("");
  const [name,setName]=useState("");
  const [level,setLevel]=useState("Any");
  const [quality,setQuality]=useState("Any");
  const [sockets,setSockets]=useState("Any");
  const [corrupted,setCorrupted]=useState(false);
  const [busy,setBusy]=useState(true);
  const [result,setResult]=useState<Reply>({});
  useEffect(()=>{
    query("gems","","",[]).then(r=>{
      setCatalog(r.gems||[]);
      if(r.error)setResult(r);
    }).catch(()=>setResult({error:"Gem list unavailable. Try F8 on a gem."})).finally(()=>setBusy(false));
  },[]);
  const canType=Boolean(TextField);
  const term=search.trim().toLowerCase();
  const matches=catalog.filter(n=>n.toLowerCase().includes(term))
    .sort((a,b)=>Number(b.toLowerCase().startsWith(term))-Number(a.toLowerCase().startsWith(term)));
  const selected=matches.includes(name)?name:matches[0];
  const uncut=selected?.startsWith("Uncut ");
  function field(label:string,values:string[],value:string,set:(s:string)=>void){
    return <Row><DropdownItem label={label} layout="below" disabled={busy}
      selectedOption={value} rgOptions={values.map(data=>({label:data,data}))}
      onChange={({data})=>{set(data);setResult({})}}/></Row>
  }
  async function lookup(){
    if(!selected||busy)return;
    setBusy(true);setResult({});
    try{
      const lines=["Rarity: Gem",selected,"--------"];
      if(!uncut){
        if(level!=="Any")lines.push("Level: "+level);
        if(quality!=="Any")lines.push("Quality: "+quality);
        if(sockets!=="Any")lines.push("Sockets: "+sockets);
        if(corrupted)lines.push("Corrupted");
      }
      setResult(await autoPrice(lines.join("\n"),league));
    }catch{setResult({error:"Gem lookup failed. Reopen DeckQuote."})}
    finally{setBusy(false)}
  }
  const options=(max:number,min=1)=>["Any",...Array.from({length:max-min+1},(_,i)=>String(max-i))];
  return <>
    {!!catalog.length && canType && <Row><TextField label="Gem name" placeholder="Type part of a name" value={search} disabled={busy}
      onChange={e=>{setSearch(e.target.value);setName("");setResult({})}}/></Row>}
    {selected && <>
      {canType && matches.length>40 && <Row><div style={{fontSize:12}}>Showing 40 of {matches.length} gems. Type to narrow the list.</div></Row>}
      {field("Gem",canType?matches.slice(0,40):matches,selected,setName)}
      {!uncut && <>
        {field("Level",options(21),level,setLevel)}
        {field("Quality (%)",options(23,0),quality,setQuality)}
        {field("Support sockets",options(5),sockets,setSockets)}
        <Row><ToggleField label="Corrupted" disabled={busy} checked={corrupted} onChange={v=>{setCorrupted(v);setResult({})}}/></Row>
      </>}
      <Row><ButtonItem layout="below" disabled={busy} onClick={lookup}>Find gem prices</ButtonItem></Row>
    </>}
    <Row><div style={cardStyle}>
      {busy?"Loading…":selected?<b>{selected}</b>:catalog.length?"No matching name.":null}
      <QuoteView result={result}/>
    </div></Row>
  </>
}
const cardStyle={background:"#122431",borderLeft:"3px solid #64d5bd",padding:"12px",borderRadius:5,fontSize:14,lineHeight:1.5,overflowWrap:"anywhere" as const};

function Panel(){
  const [lookup,setLookup]=useState(false);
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
  async function run(read:boolean,reuse=false){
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
      const quote=reuse && lastQuote?.raw===raw && lastQuote.league===l
        ?lastQuote.result:await autoPrice(raw,l);
      if(raw===latest)lastQuote=quote.quotes?.length || quote.sample!==undefined?{raw,league:l,result:quote}:undefined;
      setFilters(Object.keys(quote.bounds||{}));
      setResult(quote);
    }catch{setResult({error:"Decky connection failed. Reopen the panel."})}
    finally{setBusy("")}
  }
  useEffect(()=>{
    if(!visible)return;
    void refresh(null);void run(true,true);
    const tick=setInterval(()=>void refresh(null),2000);
    return ()=>clearInterval(tick);
  },[visible]);
  return <PanelSection>
    <Row><ToggleField label="Runeshape scan" description="Steam + R1 · Reads new PoE 2 screenshots locally. Prices stay on screen for 15 seconds." checked={!!status?.enabled} onChange={v=>void refresh(v)}/></Row>
    {status?.last && <Row><div style={{fontSize:13,lineHeight:1.6}}>
      <div>{status.last}</div>
      {status.history.map((r,i)=><div key={i} style={{color:r.best?"#ffd487":"#78decc"}}>{r.stack}× {r.name} · {r.coin?<Amount coin={r.coin} amount={r.price.split(" ")[0]}/>:r.price}</div>)}
    </div></Row>}
    {!!leagues.length && <Row><DropdownItem label="League" layout="below" disabled={!!busy}
      selectedOption={league} rgOptions={leagues.map(label=>({label,data:label}))}
      onChange={({data:l})=>{localStorage.setItem(key,l);setLeague(l);setResult({})}}/></Row>}
    {!!league && <Row><ToggleField label="Gem lookup" description="Search by name without scanning an item." checked={lookup} onChange={setLookup}/></Row>}
    {lookup && league?<GemLookup key={league} league={league}/>:<>
    <Row><div style={cardStyle}>
      {warning && <div style={{color:"#ffd487",fontSize:12}}>{warning}</div>}
      <div style={{color:"#78decc",letterSpacing:1,fontSize:11}}>POE 2 · {item?.rarity.toUpperCase()||"PRICE CHECK"}</div>
      {item && <div style={{fontSize:18,fontWeight:600}}>{item.name}</div>}
      {item && item.name!==item.base && <div>{item.base}</div>}
      {busy?<div style={{color:"#ffd487"}}>{busy}</div>:<QuoteView result={result}/>}
      {!item && !busy && <div>Select gear, a gem or currency and press F8. For Runeshape use Steam + R1.</div>}
    </div></Row>
    <Row><ButtonItem layout="below" disabled={!!busy} onClick={()=>run(true)}>Auto price last scan</ButtonItem></Row>
    {!!item?.mods.length && <Row><ButtonItem layout="below" disabled={!!busy} onClick={()=>run(false)}>Manual search · 80%</ButtonItem></Row>}
    {!!item?.mods.length && <Row><div>Optional filters</div></Row>}
    {item?.mods.map((m,i)=><Row key={i}><ToggleField label={m.label} description={result.bounds?.[m.id]!==undefined?"Matched minimum "+result.bounds[m.id]:"Manual minimum "+m.min}
      checked={filters.includes(m.id)} disabled={!!busy} onChange={v=>{
        setFilters(v?[...filters,m.id]:filters.filter(id=>id!==m.id));setResult({})
      }}/></Row>)}
    </>}
    <Row><ButtonItem layout="below" disabled={!!busy} onClick={diagnose}>Test connection</ButtonItem></Row>
    {report && <Row><div style={{fontSize:14,lineHeight:1.6,overflowWrap:"anywhere"}}>
      {report.error||report.source}
      {report.rows?.map((line,i)=><div key={i} style={{color:line.endsWith("· OK")?"#78decc":"#ffd487"}}>{line}</div>)}
    </div></Row>}
    <Row><div style={{fontSize:12,opacity:.8}}>v0.4.0 · Asking prices only. Trade estimates use up to 10 low listings. Check the league and filters before selling.</div></Row>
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
