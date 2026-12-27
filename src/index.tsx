import {scan} from "./runes/scan";
import {addEventListener, removeEventListener, callable, definePlugin, useQuickAccessVisible} from "@decky/api";
import {
  PanelSection,
  PanelSectionRow as Row,
  ButtonItem,
  DropdownItem,
  ToggleField,
  TextField,
  Focusable,
  DialogButton,
  DialogButtonPrimary,
  ModalRoot,
  showModal,
  staticClasses,
} from "@decky/ui";
import {useEffect, useState} from "react";
import {FaCoins} from "react-icons/fa";

type Mod={id:string,label:string,roll:number|null,min:number|null,kind?:string,tier?:number,affix?:string};
type Gear={name:string,base:string,rarity:string,category?:string,category_label?:string,ilvl?:number,corrupted?:boolean,mods:Mod[],unmatched?:string[]};
type Coin={code:string,name:string,icon?:string,icon_path?:string};
type Quote=Coin & {amount:string,low?:string,high?:string,count?:number};
type Listing=Coin & {
  amount:string,
  age:string,
  item_name?:string,
  base?:string,
  ilvl?:number,
  corrupted?:boolean,
  props?:string[],
  implicits?:string[],
  runes?:string[],
  fractured?:string[],
  explicits?:string[],
};
type SearchFilters={match_base:boolean,use_ilvl:boolean,corrupted:"any"|"true"|"false",status:"available"|"any",percent:number};
type SearchPayload=SearchFilters & {mods:string[]|Record<string,number|null>};
type Reply={checkedAt?:string,quotes?:Quote[],listings?:Listing[],total?:string|null,sample?:number,details?:string[],gems?:string[],match?:string,scope?:string,filters?:SearchFilters,bounds?:Record<string,number|null>,attempts?:number,automatic?:boolean,warning?:string,error?:string,leagues?:string[],item?:Gear,raw?:string,source?:string,rows?:string[]};

const query=callable<[string,string,string,string[]|SearchPayload],Reply>("query");
const setHotkeyBackend=callable<[string],string>("set_hotkey");
const setRuneHotkeyBackend=callable<[string],string>("set_rune_hotkey");
const setSsHotkeyBackend=callable<[string],string>("set_ss_hotkey");
const setGhTokenBackend=callable<[string],boolean>("set_gh_token");
const takeScreenshot=callable<[],{ok:boolean,path?:string,name?:string,error?:string,github?:{ok:boolean,url?:string,error?:string}}>("take_screenshot");
const key="ExileDeck.league";
const modeKey="ExileDeck.runeshape";
const interactiveKey="ExileDeck.interactive";
const hotkeyKey="ExileDeck.hotkey";
const runeHotkeyKey="ExileDeck.runeHotkey";
const ssHotkeyKey="ExileDeck.ssHotkey";
type History={enabled:boolean,last:string,history:{name:string,stack:number,price:string,coin?:Coin,best:boolean}[]};
const showQuote=callable<[Gear,Reply,string],void>("show_quote");
const hideOverlay=callable<[],void>("hide_overlay");
const show=callable<[string,string],void>("show");
const settings=callable<[boolean|null],History>("settings");
const chunk=callable<[number,number],string>("chunk");
const assetChunk=callable<[string,number],string>("asset_chunk");
const rewards=callable<[number,Awaited<ReturnType<typeof scan>>,string],void>("rewards");

const HOTKEY_OPTIONS=[
  {label:"F9 (Recommended)",data:"F9"},
  {label:"F10",data:"F10"},
  {label:"F11",data:"F11"},
  {label:"F7",data:"F7"},
  {label:"F6",data:"F6"},
  {label:"F8 (Legacy)",data:"F8"},
];

const RUNE_HOTKEY_OPTIONS=[
  {label:"F10 (Recommended)",data:"F10"},
  {label:"F11",data:"F11"},
  {label:"F7",data:"F7"},
  {label:"F6",data:"F6"},
  {label:"F8",data:"F8"},
  {label:"Off",data:"Off"},
];

const SS_HOTKEY_OPTIONS=[
  {label:"F11 (Default)",data:"F11"},
  {label:"F7",data:"F7"},
  {label:"F6",data:"F6"},
  {label:"F8",data:"F8"},
  {label:"F10",data:"F10"},
  {label:"Off",data:"Off"},
];

let activeFrame=0;
let activeModal:{Close:()=>void}|null=null;

function getStored(newKey:string,oldKey:string){
  return localStorage.getItem(newKey) ?? localStorage.getItem(oldKey) ?? "";
}

function getHotkey(){
  const saved=localStorage.getItem(hotkeyKey)||"F9";
  return HOTKEY_OPTIONS.some(o=>o.data===saved)?saved:"F9";
}

function getRuneHotkey(){
  const saved=localStorage.getItem(runeHotkeyKey)||"F10";
  return RUNE_HOTKEY_OPTIONS.some(o=>o.data===saved)?saved:"F10";
}

function getSsHotkey(){
  const saved=localStorage.getItem(ssHotkeyKey)||"F11";
  return SS_HOTKEY_OPTIONS.some(o=>o.data===saved)?saved:"F11";
}

function isInteractiveEnabled(){
  const v=localStorage.getItem(interactiveKey) ?? localStorage.getItem("DeckQuote.interactive");
  return v!=="false";
}

function calcMin(roll:number|null,percent:number){
  if(roll===null||percent<=0)return null;
  if(roll<1)return Math.round(roll*percent)/100;
  return Math.max(1,Math.floor(roll*percent/100));
}

function stepSize(roll:number){
  if(roll<1)return 0.1;
  if(roll<=15)return 1;
  if(roll<=60)return 5;
  return Math.max(5,Math.round(roll*0.1));
}

function modPrefix(m:Mod){
  if(m.kind && m.kind!=="explicit")return "["+m.kind.slice(0,3).toUpperCase()+"] ";
  if(m.tier)return "[T"+m.tier+"] ";
  return "";
}

async function loadBackendAsset(name:"core.js"|"eng.bin"){
  const pieces:Uint8Array[]=[];
  let total=0;
  for(let offset=0;;){
    const encoded=await assetChunk(name,offset);
    if(!encoded)break;
    const part=Uint8Array.from(atob(encoded),ch=>ch.charCodeAt(0));
    pieces.push(part);
    total+=part.length;
    offset+=part.length;
    if(part.length<262144)break;
  }
  const out=new Uint8Array(total);
  let pos=0;
  for(const p of pieces){out.set(p,pos);pos+=p.length;}
  return out;
}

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
    const rows=await scan(new Blob(pieces as BlobPart[]),loadBackendAsset);
    if(serial===activeFrame)await rewards(serial,rows,getStored(key,"DeckQuote.league"));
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

function CoinIcon({coin,size=24}:{coin:Coin,size?:number}){
  const [failed,setFailed]=useState(false);
  const color=({ex:"#ffce6b",div:"#d4c4ff",c:"#9cdbff"} as Record<string,string>)[coin.code]||"#78decc";
  if(coin.icon && !failed){
    return <img
      src={coin.icon}
      alt={coin.name}
      onError={()=>setFailed(true)}
      style={{width:size,height:size,objectFit:"contain",verticalAlign:"middle",flexShrink:0}}
    />;
  }
  return <span style={{
    display:"inline-flex",alignItems:"center",justifyContent:"center",
    width:size,height:size,borderRadius:"50%",border:"1px solid "+color,
    color,fontSize:Math.max(9,Math.round(size*(coin.code.length>3?0.36:0.46))),fontWeight:700,flexShrink:0
  }}>{coin.code}</span>;
}

function Amount({coin,amount,size=26,showName=true}:{coin:Coin,amount:string,size?:number,showName?:boolean}){
  return <span style={{display:"inline-flex",alignItems:"center",gap:6,fontWeight:600}}>
    <span>{amount}</span>
    <CoinIcon coin={coin} size={size}/>
    {showName && <span style={{fontSize:13,color:"#c7d9e3",fontWeight:400}}>{coin.name}</span>}
  </span>;
}

const PERCENT_STEPS=[100,90,80,70,60,0];
const CORRUPTED_STEPS:("any"|"false"|"true")[]=["any","false","true"];

function PriceOverlayModal({
  item,
  raw,
  league,
  initialResult,
  closeModal,
}:{
  item:Gear,
  raw:string,
  league:string,
  initialResult:Reply,
  closeModal?:()=>void,
}){
  const [result,setResult]=useState<Reply>(initialResult);
  const [busy,setBusy]=useState(false);
  const [percent,setPercent]=useState<number>(initialResult.filters?.percent && initialResult.filters.percent>0 ? initialResult.filters.percent : 80);
  const [matchBase,setMatchBase]=useState<boolean>(initialResult.filters ? initialResult.filters.match_base : !item.category);
  const [useIlvl,setUseIlvl]=useState<boolean>(Boolean(initialResult.filters?.use_ilvl));
  const [corrupted,setCorrupted]=useState<"any"|"true"|"false">(initialResult.filters?.corrupted || "any");
  const [includeOffline,setIncludeOffline]=useState<boolean>(initialResult.filters?.status==="any");
  const [selectedMods,setSelectedMods]=useState<Record<string,number|null>>(()=>{
    const init:Record<string,number|null>={};
    const b=initialResult.bounds||{};
    for(const m of item.mods){
      if(Object.prototype.hasOwnProperty.call(b,m.id)){
        init[m.id]=b[m.id];
      }
    }
    return init;
  });
  const [dirty,setDirty]=useState(false);
  const [ssNote,setSsNote]=useState("");
  const [inspectIdx,setInspectIdx]=useState<number|null>(null);

  async function snapScreen(){
    setSsNote("Saving…");
    try{
      const r=await takeScreenshot();
      setSsNote(r.ok ? (r.github?.ok ? "GitHub ✓" : "Saved ✓") : "SS failed");
    }catch{
      setSsNote("SS failed");
    }
    setTimeout(()=>setSsNote(""),2500);
  }

  const activeIds=Object.keys(selectedMods);
  const isGear=item.rarity!=="Currency" && item.rarity!=="Gem";

  function applyPercent(nextPct:number){
    setPercent(nextPct);
    setSelectedMods(prev=>{
      const updated:Record<string,number|null>={};
      for(const m of item.mods){
        if(Object.prototype.hasOwnProperty.call(prev,m.id)){
          updated[m.id]=calcMin(m.roll,nextPct);
        }
      }
      return updated;
    });
    setDirty(true);
  }

  function toggleMod(m:Mod){
    setSelectedMods(prev=>{
      const next={...prev};
      if(Object.prototype.hasOwnProperty.call(next,m.id)){
        delete next[m.id];
      }else{
        next[m.id]=calcMin(m.roll,percent);
      }
      return next;
    });
    setDirty(true);
  }

  function nudgeMod(m:Mod,dir:-1|1){
    const roll=m.roll;
    if(roll===null)return;
    const step=stepSize(roll);
    setSelectedMods(prev=>{
      const cur=prev[m.id];
      const base=cur===null||cur===undefined ? (calcMin(roll,80) ?? roll) : cur;
      let nextVal=dir>0 ? base+step : base-step;
      if(roll<1){
        nextVal=Math.max(0,Math.min(roll,Math.round(nextVal*100)/100));
      }else{
        nextVal=Math.max(0,Math.min(roll,Math.round(nextVal)));
      }
      return {...prev,[m.id]:nextVal<=0?null:nextVal};
    });
    setDirty(true);
  }

  function selectAll(on:boolean){
    if(!on){
      setSelectedMods({});
    }else{
      const next:Record<string,number|null>={};
      for(const m of item.mods){
        next[m.id]=calcMin(m.roll,percent);
      }
      setSelectedMods(next);
    }
    setDirty(true);
  }

  async function runManualSearch(){
    if(busy)return;
    setBusy(true);
    try{
      const payload:SearchPayload={
        mods:selectedMods,
        percent,
        match_base:matchBase,
        use_ilvl:useIlvl,
        corrupted,
        status:includeOffline?"any":"available",
      };
      const quote=await query("price",raw,league,payload);
      quote.checkedAt=new Date().toLocaleTimeString("en-GB",{hour:"2-digit",minute:"2-digit"});
      if(raw===latest && (quote.quotes?.length || quote.sample!==undefined)){
        lastQuote={raw,league,result:quote};
      }
      setResult(quote);
      setInspectIdx(null);
      setDirty(false);
    }catch{
      setResult({error:"Trade search failed."});
    }finally{
      setBusy(false);
    }
  }

  async function runAutoSearch(){
    if(busy)return;
    setBusy(true);
    try{
      const quote=await autoPrice(raw,league);
      if(raw===latest && (quote.quotes?.length || quote.sample!==undefined)){
        lastQuote={raw,league,result:quote};
      }
      setResult(quote);
      setInspectIdx(null);
      const b=quote.bounds||{};
      const next:Record<string,number|null>={};
      for(const m of item.mods){
        if(Object.prototype.hasOwnProperty.call(b,m.id))next[m.id]=b[m.id];
      }
      setSelectedMods(next);
      const f=quote.filters;
      setPercent(f?.percent && f.percent>0 ? f.percent : 80);
      setMatchBase(f ? f.match_base : !item.category);
      setUseIlvl(Boolean(f?.use_ilvl));
      setCorrupted(f?.corrupted || "any");
      setIncludeOffline(f?.status==="any");
      setDirty(false);
    }catch{
      setResult({error:"Auto search failed."});
    }finally{
      setBusy(false);
    }
  }

  const chipStyle=(active:boolean)=>({
    padding:"5px 10px",
    minWidth:0,
    fontSize:12,
    lineHeight:"18px",
    borderRadius:4,
    background:active?"#1f4b57":"#162530",
    color:active?"#8ef0da":"#c4d6e0",
    border:active?"1px solid #64d5bd":"1px solid #2b4250",
  });

  const corruptLabel=corrupted==="any"?"Corrupt: Any":corrupted==="false"?"Uncorrupted":"Corrupted";
  const scopePreview=matchBase||!item.category ? item.base : "Any "+(item.category_label||item.base);

  return <ModalRoot closeModal={closeModal} onCancel={closeModal} bAllowFullSize>
    <style>{`
      .exiledeck-btn {
        transition: box-shadow 0.08s ease, border-color 0.08s ease, background 0.08s ease !important;
      }
      .exiledeck-btn.gpfocus,
      .exiledeck-btn:focus,
      .exiledeck-btn.gpfocuswithin {
        outline: 2px solid #ffce6b !important;
        outline-offset: 1px !important;
        box-shadow: 0 0 0 3px rgba(255, 206, 107, 0.35) !important;
        background: #275866 !important;
        color: #ffffff !important;
        border-color: #ffce6b !important;
        position: relative !important;
        z-index: 2 !important;
      }
    `}</style>
    <Focusable flow-children="column" style={{
      background:"#0c1720",
      color:"#edf5fa",
      padding:"14px 16px",
      borderRadius:8,
      borderLeft:"4px solid #64d5bd",
      minWidth:680,
      maxWidth:880,
      boxSizing:"border-box",
    }}>
      {/* Header */}
      <div style={{display:"flex",justifyContent:"space-between",alignItems:"baseline",gap:12,marginBottom:8}}>
        <div>
          <div style={{fontSize:11,letterSpacing:1,color:"#78decc",fontWeight:600}}>
            POE 2 · {item.rarity.toUpperCase()}
            {item.name!==item.base ? ` · ${item.base}` : ""}
            {item.ilvl ? ` · ILVL ${item.ilvl}` : ""}
            {item.corrupted ? " · CORRUPTED" : ""}
          </div>
          <div style={{fontSize:20,fontWeight:700,marginTop:2}}>{item.name}</div>
        </div>
        <div style={{textAlign:"right",fontSize:12,color:"#9bb4c4"}}>
          <div>{league}</div>
          <div style={{fontSize:11,color:"#64d5bd"}}>D-Pad + A to toggle · B to return to game</div>
        </div>
      </div>

      {/* Primary Action Bar */}
      <Focusable flow-children="row" style={{display:"flex",gap:8,marginBottom:8,flexWrap:"wrap",padding:"2px 0"}}>
        {isGear && <DialogButtonPrimary
          className="exiledeck-btn"
          disabled={busy}
          onClick={runManualSearch}
          style={{
            padding:"6px 14px",fontSize:13,fontWeight:700,minWidth:180,
            background:dirty?"#2a7a69":undefined,
          }}
        >
          {busy ? "Searching…" : `Search (${activeIds.length} mod${activeIds.length===1?"":"s"} · ${scopePreview})`}
        </DialogButtonPrimary>}
        <DialogButton className="exiledeck-btn" disabled={busy} onClick={runAutoSearch} style={chipStyle(false)}>Auto</DialogButton>
        {!!item.mods.length && <DialogButton
          className="exiledeck-btn"
          disabled={busy}
          onClick={()=>selectAll(activeIds.length!==item.mods.length)}
          style={chipStyle(false)}
        >
          {activeIds.length===item.mods.length?"Clear mods":"All mods"}
        </DialogButton>}
        <DialogButton className="exiledeck-btn" onClick={snapScreen} style={chipStyle(Boolean(ssNote))}>{ssNote || "📷 SS"}</DialogButton>
        <DialogButton className="exiledeck-btn" onClick={closeModal} style={chipStyle(false)}>Close (B)</DialogButton>
      </Focusable>

      {/* Quick Filter Chips */}
      {isGear && <Focusable flow-children="row" style={{display:"flex",gap:6,marginBottom:10,flexWrap:"wrap",padding:"2px 0"}}>
        {!!item.mods.length && <DialogButton
          className="exiledeck-btn"
          disabled={busy}
          onClick={()=>{
            const idx=PERCENT_STEPS.indexOf(percent);
            applyPercent(PERCENT_STEPS[(idx+1)%PERCENT_STEPS.length]);
          }}
          style={chipStyle(percent>0)}
        >
          Min Roll: {percent>0?percent+"%":"Any"}
        </DialogButton>}
        {item.category && item.rarity!=="Unique" && <DialogButton
          className="exiledeck-btn"
          disabled={busy}
          onClick={()=>{setMatchBase(!matchBase);setDirty(true)}}
          style={chipStyle(matchBase)}
        >
          {matchBase?`Base: ${item.base}`:`Class: Any ${item.category_label||"Item"}`}
        </DialogButton>}
        {item.ilvl && <DialogButton
          className="exiledeck-btn"
          disabled={busy}
          onClick={()=>{setUseIlvl(!useIlvl);setDirty(true)}}
          style={chipStyle(useIlvl)}
        >
          {useIlvl?`iLvl ≥ ${item.ilvl}`:`iLvl: Any (${item.ilvl})`}
        </DialogButton>}
        <DialogButton
          className="exiledeck-btn"
          disabled={busy}
          onClick={()=>{
            const idx=CORRUPTED_STEPS.indexOf(corrupted);
            setCorrupted(CORRUPTED_STEPS[(idx+1)%CORRUPTED_STEPS.length]);
            setDirty(true);
          }}
          style={chipStyle(corrupted!=="any")}
        >
          {corruptLabel}
        </DialogButton>
        <DialogButton
          className="exiledeck-btn"
          disabled={busy}
          onClick={()=>{setIncludeOffline(!includeOffline);setDirty(true)}}
          style={chipStyle(includeOffline)}
        >
          {includeOffline?"Sellers: All":"Sellers: Online"}
        </DialogButton>
      </Focusable>}

      {/* Two-Column Content */}
      <Focusable flow-children="row" style={{display:"flex",gap:14,alignItems:"flex-start"}}>
        {/* Left: Prices, Selectable Listings & Item Inspector */}
        <Focusable flow-children="column" style={{
          flex:"0 0 41%",
          background:"#122431",
          borderRadius:6,
          padding:"10px 12px",
          border:"1px solid #243b49",
          boxSizing:"border-box",
          maxHeight:375,
          overflowY:"auto",
        }}>
          {dirty && <div style={{background:"#3b2f12",color:"#ffd487",padding:"4px 8px",borderRadius:4,fontSize:11,fontWeight:600,marginBottom:8}}>
            Filters changed — press Search
          </div>}
          {result.sample!==undefined && <div style={{background:"#1b3342",padding:"6px 8px",borderRadius:4,marginBottom:8,fontSize:12}}>
            <b>{result.total==null?"Matches unknown":result.total+(result.total==="1"?" match":" matches")}</b>
            {result.scope && <span style={{color:"#b0c7d5"}}> · {result.scope}</span>}
            <div style={{color:result.sample<3?"#ffd487":"#78decc",fontSize:11}}>
              {result.sample} {result.sample===1?"price":"prices"} used
              {result.checkedAt ? " · "+result.checkedAt : ""}
            </div>
          </div>}
          {result.error && <div style={{color:"#ffd487",fontSize:13,marginBottom:6}}>{result.error}</div>}
          {result.quotes?.map(q=><div key={q.name} style={{padding:"6px 0",borderBottom:"1px solid #294150",fontSize:18}}>
            <Amount coin={q} amount={q.amount} size={26}/>
            {q.count!==undefined && <div style={{fontSize:12,color:"#a8c0cf",marginTop:2}}>
              {q.low===q.high?"Ask "+q.low:"Range "+q.low+"–"+q.high} · {q.count} {q.count===1?"listing":"listings"}
            </div>}
          </div>)}
          {!!result.listings?.length && <div style={{marginTop:8}}>
            <div style={{fontSize:10,letterSpacing:.8,color:"#8fa9ba",marginBottom:5}}>
              LOWEST LISTINGS <span style={{color:"#64d5bd"}}>(press A to inspect item)</span>
            </div>
            <Focusable flow-children="row" style={{display:"flex",flexWrap:"wrap",gap:"5px 6px",padding:"2px 0"}}>
              {result.listings.slice(0,10).map((l,i)=>{
                const selected=inspectIdx===i;
                return <DialogButton
                  key={i}
                  className="exiledeck-btn"
                  onClick={()=>setInspectIdx(selected?null:i)}
                  style={{
                    display:"inline-flex",alignItems:"center",gap:4,
                    padding:"3px 7px",minWidth:0,borderRadius:4,fontSize:12,lineHeight:"16px",
                    background:selected?"#234d5b":"#1a303e",
                    color:"#edf5fa",
                    border:selected?"1px solid #ffce6b":"1px solid #2b4554",
                  }}
                >
                  <span>{l.amount}</span>
                  <CoinIcon coin={l} size={15}/>
                  {l.age && <span style={{color:"#9ab4c4",fontSize:11}}>{l.age}</span>}
                </DialogButton>;
              })}
            </Focusable>
          </div>}
          {inspectIdx!==null && result.listings?.[inspectIdx] && (()=>{
            const l=result.listings[inspectIdx];
            const hasDetails=Boolean(l.item_name || l.base || l.props?.length || l.implicits?.length || l.runes?.length || l.fractured?.length || l.explicits?.length);
            return <div style={{
              marginTop:9,
              background:"#0a141c",
              border:"1px solid #ffce6b",
              borderRadius:5,
              padding:"8px 10px",
              fontSize:12,
              lineHeight:1.4,
            }}>
              <div style={{display:"flex",justifyContent:"space-between",alignItems:"center",gap:6,marginBottom:4}}>
                <span style={{color:"#ffce6b",fontWeight:700,fontSize:13}}>{l.item_name || l.base || "Listed Item"}</span>
                <Amount coin={l} amount={l.amount} size={16} showName={false}/>
              </div>
              <div style={{fontSize:11,color:"#9bb4c4",marginBottom:4}}>
                {l.base && l.base!==l.item_name ? l.base : ""}
                {l.ilvl ? `${l.base && l.base!==l.item_name ? " · " : ""}iLvl ${l.ilvl}` : ""}
                {l.corrupted ? " · CORRUPTED" : ""}
                {l.age ? ` · ${l.age} ago` : ""}
              </div>
              {!!l.props?.length && <div style={{fontSize:11,color:"#cbdbe6",marginBottom:4,paddingBottom:4,borderBottom:"1px solid #1f3340"}}>
                {l.props.join(" · ")}
              </div>}
              {!hasDetails && <div style={{color:"#8fa9ba",fontSize:11}}>No item modifiers returned for this listing.</div>}
              {l.implicits?.map((m,idx)=><div key={"imp"+idx} style={{color:"#78decc"}}>[IMP] {m}</div>)}
              {l.runes?.map((m,idx)=><div key={"run"+idx} style={{color:"#ffd487"}}>[RUNE] {m}</div>)}
              {l.fractured?.map((m,idx)=><div key={"fra"+idx} style={{color:"#e8c57b"}}>[FRAC] {m}</div>)}
              {l.explicits?.map((m,idx)=><div key={"exp"+idx} style={{color:"#a8ccf0"}}>{m}</div>)}
            </div>;
          })()}
          {result.match && <div style={{marginTop:8,fontSize:12,fontWeight:600,color:/Base only|Offline/.test(result.match)?"#ffd487":"#78decc"}}>
            {result.automatic?"Auto":"Manual"} · {result.match}{(result.attempts||0)>1?" · Step "+result.attempts:""}
          </div>}
        </Focusable>

        {/* Right: Full Interactive Mod Checklist */}
        <Focusable flow-children="column" style={{flex:1,minWidth:0,maxHeight:360,overflowY:"auto",padding:"4px 6px"}}>
          <div style={{display:"flex",justifyContent:"space-between",fontSize:12,color:"#78decc",fontWeight:600,marginBottom:6}}>
            <span>MODIFIERS ({activeIds.length} / {item.mods.length} ON)</span>
            <span style={{color:"#8fa9ba",fontWeight:400}}>Tick + adjust min roll</span>
          </div>
          {!item.mods.length && <div style={{fontSize:13,color:"#9bb4c4",padding:"8px 0"}}>
            {item.rarity==="Gem" ? (result.details?.join(" · ") || "Exact gem search") : "No filterable modifiers parsed on this item."}
          </div>}
          {item.mods.map((m,i)=>{
            const isOn=Object.prototype.hasOwnProperty.call(selectedMods,m.id);
            const curMin=selectedMods[m.id];
            return <Focusable key={m.id || i} flow-children="row" style={{display:"flex",alignItems:"center",gap:5,marginBottom:5}}>
              <DialogButton
                className="exiledeck-btn"
                disabled={busy}
                onClick={()=>toggleMod(m)}
                style={{
                  flex:1,
                  minWidth:0,
                  textAlign:"left",
                  padding:"6px 10px",
                  fontSize:12,
                  lineHeight:"16px",
                  borderRadius:4,
                  background:isOn?"#173945":"#111e27",
                  color:isOn?"#eef8fc":"#7d95a6",
                  border:isOn?"1px solid #59ccb4":"1px solid #223542",
                }}
              >
                <span style={{color:isOn?"#64d5bd":"#5a7282",fontWeight:700,marginRight:6}}>{isOn?"☑":"☐"}</span>
                {modPrefix(m) && <span style={{color:isOn?"#ffd487":"#6d8291",marginRight:4}}>{modPrefix(m)}</span>}
                <span>{m.label}</span>
              </DialogButton>
              {isOn && m.roll!==null && <>
                <DialogButton
                  className="exiledeck-btn"
                  disabled={busy}
                  onClick={()=>nudgeMod(m,-1)}
                  style={{width:30,minWidth:30,padding:"6px 0",fontSize:13,fontWeight:700,background:"#162a36",color:"#c7d9e3",border:"1px solid #2b4554"}}
                >−</DialogButton>
                <div style={{minWidth:46,textAlign:"center",fontSize:12,fontWeight:700,color:"#78decc"}}>
                  {curMin!==null && curMin!==undefined ? `≥${curMin}` : "Any"}
                </div>
                <DialogButton
                  className="exiledeck-btn"
                  disabled={busy}
                  onClick={()=>nudgeMod(m,1)}
                  style={{width:30,minWidth:30,padding:"6px 0",fontSize:13,fontWeight:700,background:"#162a36",color:"#c7d9e3",border:"1px solid #2b4554"}}
                >+</DialogButton>
              </>}
            </Focusable>;
          })}
          {!!item.unmatched?.length && <div style={{marginTop:8,fontSize:11,color:"#8aa3b4",lineHeight:1.4}}>
            <div style={{color:"#ffd487"}}>Unmatched lines:</div>
            {item.unmatched.map((u,i)=><div key={i}>· {u}</div>)}
          </div>}
        </Focusable>
      </Focusable>
    </Focusable>
  </ModalRoot>;
}

function openPriceOverlay(item:Gear,raw:string,league:string,res:Reply){
  void hideOverlay();
  if(activeModal){
    try{activeModal.Close()}catch{}
    activeModal=null;
  }
  activeModal=showModal(
    <PriceOverlayModal item={item} raw={raw} league={league} initialResult={res}/>,
    window,
    {fnOnClose:()=>{activeModal=null}}
  );
}

async function triggered(raw:string,message:string){
  if(running)return;
  if(raw){latest=raw;lastQuote=undefined}
  running=true;
  try{
    if(!raw)throw Error(message || "No new item detected.");
    const info=await query("leagues","","",[]);
    const list=info.leagues||[];
    const saved=getStored(key,"DeckQuote.league");
    const league=list.includes(saved)?saved:list[0];
    if(!league)throw Error(info.error||"League lookup failed. Run Test connection.");
    const data=await query("read",raw,league,[]);
    if(!data.item)throw Error(data.error||"Unsupported item.");
    const res=await autoPrice(raw,league);
    if(res.quotes?.length || res.sample!==undefined){
      lastQuote={raw,league,result:res};
      if(isInteractiveEnabled() && data.item.rarity!=="Currency"){
        openPriceOverlay(data.item,raw,league,res);
      }else{
        await showQuote(data.item,res,league);
      }
    }else await show(data.item.name,res.error||"No price available.");
  }catch(e){
    await show("ExileDeck",e instanceof Error?e.message:"Check Decky connection.");
  }finally{running=false}
}

function QuoteView({result,item,dirty}:{result:Reply,item?:Gear,dirty?:boolean}){
  const {quotes,listings,total,sample,match,scope,bounds}=result;
  const activeCount=item?.mods.length?item.mods.filter(m=>bounds && Object.prototype.hasOwnProperty.call(bounds,m.id)).length:0;
  return <>
    {dirty && <div style={{background:"#3b2f12",color:"#ffd487",margin:"8px -12px 0",padding:"6px 12px",fontSize:12,fontWeight:600}}>
      Filters changed — tap Search below to update
    </div>}
    {sample!==undefined && <div style={{background:"#1e3847",margin:"8px -12px",padding:"7px 12px",fontSize:13}}>
      <b>{total==null?"Matches unknown":total+(total==="1"?" match":" matches")}</b>
      {scope && <span style={{color:"#b0c7d5"}}> · {scope}</span>}
      <div style={{color:sample<3?"#ffd487":"#78decc",fontSize:12}}>
        {sample} {sample===1?"price":"prices"} used
        {result.checkedAt ? " · "+result.checkedAt : ""}
      </div>
    </div>}
    {sample===undefined && result.checkedAt && <div style={{fontSize:12,color:"#b0c7d5"}}>Checked at {result.checkedAt}</div>}
    {result.error && <div style={{color:"#ffd487",marginTop:4}}>{result.error}</div>}
    {!!quotes?.length && <div style={{fontSize:12,color:"#b0c7d5"}}>{result.source}</div>}
    {quotes?.map(q=><div key={q.name} style={{padding:"7px 0",borderBottom:"1px solid #34505f",fontSize:19}}>
      <Amount coin={q} amount={q.amount} size={26}/>
      {q.count!==undefined && <div style={{fontSize:13,color:"#b0c7d5"}}>
        {q.low===q.high?"Ask "+q.low:"Range "+q.low+"–"+q.high} · {q.count} {q.count===1?"listing":"listings"}
      </div>}
    </div>)}
    {!!listings?.length && <div style={{marginTop:7,fontSize:12,color:"#b0c7d5"}}>
      <div style={{fontSize:11,letterSpacing:.5,marginBottom:3,opacity:.85}}>LOWEST LISTINGS</div>
      <div style={{display:"flex",flexWrap:"wrap",gap:"4px 6px"}}>
        {listings.slice(0,6).map((l,i)=><span key={i} style={{
          display:"inline-flex",alignItems:"center",gap:4,
          background:"#1b3240",padding:"2px 6px",borderRadius:3,color:"#e5f1f7"
        }}>
          <span>{l.amount}</span>
          <CoinIcon coin={l} size={16}/>
          {l.age?<span style={{color:"#92aebf"}}>· {l.age}</span>:null}
        </span>)}
      </div>
    </div>}
    {match && <div style={{marginTop:8,fontSize:13,color:/Base only|Offline/.test(match)?"#ffd487":"#78decc",fontWeight:600}}>
      {result.automatic?"Auto":"Manual"} · {match}{(result.attempts||0)>1?" · Step "+result.attempts:""}
      {item?.mods.length?` · ${activeCount}/${item.mods.length} mods`:""}
    </div>}
    {result.details?.map((line,i)=><div key={i} style={{fontSize:12,color:"#c7d9e3"}}>✓ {line}</div>)}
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
    }).catch(()=>setResult({error:`Gem list unavailable. Try ${getHotkey()} on a gem.`})).finally(()=>setBusy(false));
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
    }catch{setResult({error:"Gem lookup failed. Reopen ExileDeck."})}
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

const PERCENT_OPTIONS=[
  {label:"100% (Exact roll)",data:100},
  {label:"90%",data:90},
  {label:"80% (Default)",data:80},
  {label:"70%",data:70},
  {label:"60%",data:60},
  {label:"Any roll (0%)",data:0},
];

const CORRUPTED_OPTIONS:[string,"any"|"true"|"false"][]=[
  ["Any","any"],
  ["Uncorrupted only","false"],
  ["Corrupted only","true"],
];

function Panel(){
  const [lookup,setLookup]=useState(false);
  const [interactive,setInteractive]=useState<boolean>(isInteractiveEnabled);
  const [hotkey,setHotkey]=useState<string>(getHotkey);
  const [runeHotkey,setRuneHotkey]=useState<string>(getRuneHotkey);
  const [ssHotkey,setSsHotkey]=useState<string>(getSsHotkey);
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
  const [percent,setPercent]=useState<number>(80);
  const [matchBase,setMatchBase]=useState<boolean>(false);
  const [useIlvl,setUseIlvl]=useState<boolean>(false);
  const [corrupted,setCorrupted]=useState<"any"|"true"|"false">("any");
  const [includeOffline,setIncludeOffline]=useState<boolean>(false);
  const [dirty,setDirty]=useState<boolean>(false);
  const [busy,setBusy]=useState("");
  const [warning,setWarning]=useState("");
  const [report,setReport]=useState<Reply>();
  const item=data.item;
  const isGear=!!item && item.rarity!=="Currency" && item.rarity!=="Gem";

  function syncFromQuote(quote:Reply,gear?:Gear){
    setFilters(Object.keys(quote.bounds||{}));
    const f=quote.filters;
    setPercent(f?.percent && f.percent>0 ? f.percent : 80);
    setMatchBase(f ? f.match_base : !gear?.category);
    setUseIlvl(Boolean(f?.use_ilvl));
    setCorrupted(f?.corrupted || "any");
    setIncludeOffline(f?.status==="any");
    setDirty(false);
  }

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
  async function check(raw:string,l:string){
    setBusy("Checking market…");
    const payload:SearchPayload={
      mods:filters,
      percent,
      match_base:matchBase,
      use_ilvl:useIlvl,
      corrupted,
      status:includeOffline?"any":"available",
    };
    const quote=await query("price",raw,l,payload);
    quote.checkedAt=new Date().toLocaleTimeString("en-GB",{hour:"2-digit",minute:"2-digit"});
    if(raw===latest && (quote.quotes?.length || quote.sample!==undefined)){
      lastQuote={raw,league:l,result:quote};
    }
    setResult(quote);
    setDirty(false);
  }
  async function run(read:boolean,reuse=false){
    if(busy)return;
    setBusy("Loading…"); setReport(undefined);
    if(read)setResult({});
    try{
      let l=league;
      if(!l||read){
        const res=await query("leagues","","",[]);
        const list=res.leagues || [];
        if(!list.length){setResult({error:res.error||"No leagues found."});return}
        const saved=getStored(key,"DeckQuote.league");
        l=list.includes(saved)?saved:list[0];
        setLeague(l);setLeagues(list);setWarning(res.warning||"");
      }
      if(!read){await check(data.raw!,l);return}
      setData({});setFilters([]);setDirty(false);
      const raw=latest;
      if(!raw)return;
      const res=await query("read",raw,l,[]);
      if(!res.item){setResult(res);return}
      setData(res);
      setBusy("Finding comparable listings…");
      const quote=reuse && lastQuote?.raw===raw && lastQuote.league===l
        ?lastQuote.result:await autoPrice(raw,l);
      if(raw===latest)lastQuote=quote.quotes?.length || quote.sample!==undefined?{raw,league:l,result:quote}:undefined;
      syncFromQuote(quote,res.item);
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

  const searchLabel=isGear
    ? (filters.length
        ? `Search · ${filters.length} mod${filters.length===1?"":"s"} (${percent>0?percent+"%":"any"})`
        : `Search · ${matchBase||!item?.category?item?.base:"Any "+item?.category_label}`)
    : "Search";

  return <PanelSection>
    <Row><ToggleField
      label={`Interactive overlay (${hotkey})`}
      description="Opens PoE Overlay popup with controller focus to tick mods & adjust rolls. B returns to game."
      checked={interactive}
      onChange={v=>{setInteractive(v);localStorage.setItem(interactiveKey,String(v))}}
    /></Row>
    <Row><DropdownItem
      label="Price-check hotkey"
      layout="below"
      disabled={!!busy}
      selectedOption={hotkey}
      rgOptions={HOTKEY_OPTIONS}
      onChange={({data:hk})=>{
        setHotkey(hk);
        localStorage.setItem(hotkeyKey,hk);
        void setHotkeyBackend(hk);
      }}
    /></Row>
    <Row><DropdownItem
      label="Runeshape scan hotkey (no SS)"
      layout="below"
      disabled={!!busy}
      selectedOption={runeHotkey}
      rgOptions={RUNE_HOTKEY_OPTIONS}
      onChange={({data:rk})=>{
        setRuneHotkey(rk);
        localStorage.setItem(runeHotkeyKey,rk);
        void setRuneHotkeyBackend(rk);
      }}
    /></Row>
    <Row><DropdownItem
      label="Screenshot hotkey (with overlay)"
      layout="below"
      disabled={!!busy}
      selectedOption={ssHotkey}
      rgOptions={SS_HOTKEY_OPTIONS}
      onChange={({data:sk})=>{
        setSsHotkey(sk);
        localStorage.setItem(ssHotkeyKey,sk);
        void setSsHotkeyBackend(sk);
      }}
    /></Row>
    <Row><ToggleField label="Runeshape Steam+R1 fallback" description="Optional fallback: watches new Steam screenshots if direct capture is unavailable." checked={!!status?.enabled} onChange={v=>void refresh(v)}/></Row>
    {status?.last && <Row><div style={{fontSize:13,lineHeight:1.6}}>
      <div>{status.last}</div>
      {status.history.map((r,i)=><div key={i} style={{color:r.best?"#ffd487":"#78decc"}}>{r.stack}× {r.name} · {r.coin?<Amount coin={r.coin} amount={r.price.split(" ")[0]} size={18}/>:r.price}</div>)}
    </div></Row>}
    {!!leagues.length && <Row><DropdownItem label="League" layout="below" disabled={!!busy}
      selectedOption={league} rgOptions={leagues.map(label=>({label,data:label}))}
      onChange={({data:l})=>{localStorage.setItem(key,l);setLeague(l);setResult({});setDirty(false)}}/></Row>}
    {!!league && <Row><ToggleField label="Gem lookup" description="Search by name without scanning an item." checked={lookup} onChange={setLookup}/></Row>}
    {lookup && league?<GemLookup key={league} league={league}/>:<>
    <Row><div style={cardStyle}>
      {warning && <div style={{color:"#ffd487",fontSize:12}}>{warning}</div>}
      <div style={{color:"#78decc",letterSpacing:1,fontSize:11}}>
        POE 2 · {item?.rarity.toUpperCase()||"PRICE CHECK"}
        {item?.ilvl?` · ILVL ${item.ilvl}`:""}
        {item?.corrupted?" · CORRUPTED":""}
      </div>
      {item && <div style={{fontSize:18,fontWeight:600}}>{item.name}</div>}
      {item && item.name!==item.base && <div style={{fontSize:13,color:"#b0c7d5"}}>{item.base}</div>}
      {busy?<div style={{color:"#ffd487",marginTop:6}}>{busy}</div>:<QuoteView result={result} item={item} dirty={dirty}/>}
      {!item && !busy && <div>Select gear, a gem or currency and press {hotkey}. For Runeshape press {runeHotkey==="Off"?"Steam + R1":runeHotkey}.</div>}
    </div></Row>
    {item && data.raw && league && item.rarity!=="Currency" && <Row><ButtonItem layout="below" disabled={!!busy} onClick={()=>openPriceOverlay(item,data.raw!,league,result)}>
      Open full PoE Overlay
    </ButtonItem></Row>}
    {isGear && <Row><ButtonItem layout="below" disabled={!!busy} onClick={()=>run(false)}>{searchLabel}</ButtonItem></Row>}
    <Row><ButtonItem layout="below" disabled={!!busy} onClick={()=>run(true)}>Auto price last scan</ButtonItem></Row>
    {!!item?.mods.length && <>
      <Row><div style={{display:"flex",justifyContent:"space-between",alignItems:"center",width:"100%",fontSize:13,color:"#78decc",fontWeight:600}}>
        <span>Modifiers ({filters.length} / {item.mods.length} ON)</span>
        <span style={{fontSize:11,color:"#b0c7d5",fontWeight:400}}>Toggle to filter</span>
      </div></Row>
      <Row><ButtonItem layout="below" disabled={!!busy} onClick={()=>{
        const allOn=filters.length===item.mods.length;
        setFilters(allOn?[]:item.mods.map(m=>m.id));
        setDirty(true);
      }}>{filters.length===item.mods.length?"Clear all mods":"Select all mods"}</ButtonItem></Row>
      {item.mods.map((m,i)=>{
        const checked=filters.includes(m.id);
        const searched=result.bounds && Object.prototype.hasOwnProperty.call(result.bounds,m.id);
        const searchedVal=searched ? result.bounds![m.id] : undefined;
        const previewMin=calcMin(m.roll,percent);
        const desc=checked
          ? (m.roll!==null
              ? `ON · Roll ${m.roll} → Search ≥ ${previewMin ?? "any"}` + (searched && !dirty ? ` (used ≥ ${searchedVal ?? "any"})` : "")
              : "ON · Mod present")
          : (m.roll!==null ? `OFF · Roll ${m.roll} (ignored)` : "OFF · Ignored");
        return <Row key={m.id || i}><ToggleField
          label={modPrefix(m)+m.label}
          description={desc}
          checked={checked}
          disabled={!!busy}
          onChange={v=>{
            setFilters(v?[...filters,m.id]:filters.filter(id=>id!==m.id));
            setDirty(true);
          }}/></Row>
      })}
    </>}
    {isGear && <>
      <Row><div style={{fontSize:13,color:"#78decc",fontWeight:600}}>Search options</div></Row>
      {!!item?.mods.length && <Row><DropdownItem label="Minimum roll %" layout="below" disabled={!!busy}
        selectedOption={percent} rgOptions={PERCENT_OPTIONS}
        onChange={({data:p})=>{setPercent(p);setDirty(true)}}/></Row>}
      {item?.category && item.rarity!=="Unique" && <Row><ToggleField
        label={`Exact base (${item.base})`}
        description={matchBase?`Searching ${item.base} only`:`Searching any ${item.category_label||"item in class"}`}
        checked={matchBase}
        disabled={!!busy}
        onChange={v=>{setMatchBase(v);setDirty(true)}}/></Row>}
      {item?.ilvl && <Row><ToggleField
        label={`Min Item Level (${item.ilvl}+)`}
        description={useIlvl?`Only items with iLvl ≥ ${item.ilvl}`:"Any item level"}
        checked={useIlvl}
        disabled={!!busy}
        onChange={v=>{setUseIlvl(v);setDirty(true)}}/></Row>}
      <Row><DropdownItem label="Corrupted" layout="below" disabled={!!busy}
        selectedOption={corrupted} rgOptions={CORRUPTED_OPTIONS.map(([label,data])=>({label,data}))}
        onChange={({data:c})=>{setCorrupted(c);setDirty(true)}}/></Row>
      <Row><ToggleField
        label="Include offline sellers"
        description={includeOffline?"Showing online & offline listings":"Online / instant buyout only"}
        checked={includeOffline}
        disabled={!!busy}
        onChange={v=>{setIncludeOffline(v);setDirty(true)}}/></Row>
    </>}
    {!!item?.unmatched?.length && <Row><div style={{fontSize:12,color:"#92aebf",lineHeight:1.4,overflowWrap:"anywhere"}}>
      <div style={{color:"#ffd487",marginBottom:2}}>Unmatched lines (not in Trade filter):</div>
      {item.unmatched.map((u,i)=><div key={i}>· {u}</div>)}
    </div></Row>}
    </>}
    <Row><ButtonItem layout="below" disabled={!!busy} onClick={diagnose}>Test connection</ButtonItem></Row>
    {Boolean(TextField) && <Row><TextField
      label="GitHub SS token (local only)"
      placeholder="ghp_... or github_pat_... (stored on Deck only)"
      bIsPassword
      onChange={e=>{void setGhTokenBackend(e.target.value)}}
    /></Row>}
    {report && <Row><div style={{fontSize:14,lineHeight:1.6,overflowWrap:"anywhere"}}>
      {report.error||report.source}
      {report.rows?.map((line,i)=><div key={i} style={{color:line.endsWith("· OK")?"#78decc":"#ffd487"}}>{line}</div>)}
    </div></Row>}
    <Row><div style={{fontSize:12,opacity:.8}}>v0.9.2 · Asking prices only. Trade estimates use up to 10 low listings. Check the league and filters before selling.</div></Row>
  </PanelSection>
}

export default definePlugin(()=>{
  const handler=addEventListener("scan",triggered);
  const frame=addEventListener("screenshot",screenshot);
  void settings(getStored(modeKey,"DeckQuote.runeshape")==="true");
  void setHotkeyBackend(getHotkey());
  void setRuneHotkeyBackend(getRuneHotkey());
  void setSsHotkeyBackend(getSsHotkey());
  return {
    onDismount:()=>{
      removeEventListener("scan",handler);removeEventListener("screenshot",frame);
      activeFrame=-1;
      if(activeModal){
        try{activeModal.Close()}catch{}
        activeModal=null;
      }
    },
    name:"ExileDeck",titleView:<div className={staticClasses.Title}>ExileDeck</div>,
    content:<Panel/>,icon:<FaCoins/>
  }
});
