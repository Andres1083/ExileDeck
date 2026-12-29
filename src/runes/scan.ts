import {findList} from "./rows"
import {rowCrop} from "./analyze"
import {parseReward} from "./parse"

const workerCode = `
self.onmessage=async ({data:{crops,eng}})=>{
  try{
    const t=await TesseractCore();
    t.FS.writeFile('eng.traineddata',new Uint8Array(eng));
    const api=new t.TessBaseAPI();
    if(api.Init('.', 'eng',1)!==0)throw Error('English model failed');
    api.SetPageSegMode(7);
    api.SetVariable('user_defined_dpi','300');
    const lines=crops.map(({data,width,height})=>{
      const p=t._malloc(data.length);
      t.HEAPU8.set(data,p);
      api.SetImage(p,width,height,4,width*4);
      const text=api.GetUTF8Text();
      api.Clear();
      t._free(p);
      return text.trim();
    });
    self.postMessage({lines});
  }catch(e){self.postMessage({error:String(e)})}
}`
let cachedCore:string|null=null;
let cachedEng:Uint8Array|null=null;
// Keep the OCR engine (~4 MB of code + ~5 MB model) only briefly after a scan,
// so it does not stay in memory while Runeshape is not being used.
const OCR_CACHE_MS=60000;
let cacheTimer:ReturnType<typeof setTimeout>|undefined;
function keepCacheBriefly(){
  if(cacheTimer)clearTimeout(cacheTimer);
  cacheTimer=setTimeout(()=>{cachedCore=null;cachedEng=null;cacheTimer=undefined},OCR_CACHE_MS);
}

export type AssetLoader=(name:"core.js"|"eng.bin")=>Promise<Uint8Array>;

export async function scan(
  blob:Blob,
  loadAsset?:AssetLoader,
  base="http://127.0.0.1:1337/plugins/ExileDeck/dist/assets/"
){
  const image=await createImageBitmap(blob);
  const width=image.width,height=image.height;
  const canvas=document.createElement("canvas");
  canvas.width=width;canvas.height=height;
  const ctx=canvas.getContext("2d")!;
  ctx.drawImage(image,0,0);image.close();
  const pixels=ctx.getImageData(0,0,width,height);
  const rows=findList(pixels).rows.slice(0,20);
  if(!rows.length)return [];
  const crops=rows.map(r=>rowCrop(pixels,r));
  if(!cachedCore || !cachedEng){
    if(loadAsset){
      const [coreBytes,engBytes]=await Promise.all([loadAsset("core.js"),loadAsset("eng.bin")]);
      if(!coreBytes.length || !engBytes.length)throw Error("Local OCR assets missing.");
      cachedCore=new TextDecoder().decode(coreBytes);
      cachedEng=engBytes;
    }else{
      const [code,model]=await Promise.all([fetch(base+"core.js"),fetch(base+"eng.bin")]);
      if(!code.ok||!model.ok)throw Error("Local OCR assets missing.");
      cachedCore=await code.text();
      cachedEng=new Uint8Array(await model.arrayBuffer());
    }
  }
  const engCopy=cachedEng.slice();
  const url=URL.createObjectURL(new Blob([cachedCore,"\n",workerCode],{type:"text/javascript"}));
  const worker=new Worker(url);
  try {
    const lines=await new Promise<string[]>((resolve,reject)=>{
      const timeout=setTimeout(()=>reject(Error("OCR timed out")),20000);
      worker.onerror=()=>{clearTimeout(timeout);reject(Error("OCR worker failed"))};
      worker.onmessage=({data})=>{clearTimeout(timeout);data.error?reject(Error(data.error)):resolve(data.lines)};
      worker.postMessage({crops,eng:engCopy.buffer},[engCopy.buffer]);
    });
    return rows.map((r,i)=>({box:[r.x0/width,r.textY0/height,r.x1/width,r.textY1/height],...parseReward(lines[i])}));
  } finally {worker.terminate();URL.revokeObjectURL(url);keepCacheBriefly()}
}
