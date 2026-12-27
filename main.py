import socket
import ssl
import subprocess
from functools import lru_cache
from http.client import HTTPException
from urllib.error import URLError

import asyncio
import json
import os
import re
import time
from collections import defaultdict
from statistics import median
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

TRADE = "https://www.pathofexile.com/api/trade2/"
NINJA = "https://poe.ninja/poe2/api/economy/exchange/current/overview?"
cache = {}
wait_until = {}
lock = asyncio.Lock()
AGENT = "DeckQuote/0.4.0 (Steam Deck; personal use)"
INDEX = 'https://poe.ninja/poe2/api/data/index-state'


@lru_cache(maxsize=1)
def tls_context():
    # Frozen Python builds may not locate the system trust store automatically.
    ctx = ssl.create_default_context()
    paths = ['/etc/ssl/certs/ca-certificates.crt', '/etc/ca-certificates/extracted/tls-ca-bundle.pem',
             '/etc/ssl/cert.pem', '/etc/ssl/certs/ca-bundle.crt']
    try:
        import certifi
        paths.insert(0, certifi.where())
    except (ImportError, OSError):
        pass
    seen = set()
    for path in paths:
        resolved = os.path.realpath(path)
        if resolved in seen or not os.path.isfile(resolved):
            continue
        try:
            ctx.load_verify_locations(cafile=resolved)
            seen.add(resolved)
        except OSError:
            continue
    return ctx


def stage_for(url):
    if url == INDEX:
        return 'League backup'
    if url.startswith(NINJA):
        return 'Currency'
    for prefix, label in [('data/leagues','Leagues'),('data/stats','Modifiers'),
                          ('data/items','Gem catalogue'),('search/','Search'),('fetch/','Listings')]:
        if url.startswith(TRADE+prefix):
            return label
    raise ValueError('Unsupported market address.')


def network_error(exc):
    reason = getattr(exc, 'reason', exc)
    if isinstance(reason, ssl.SSLCertVerificationError):
        return "TLS certificate rejected. Check system date and time."
    if isinstance(reason, ssl.SSLError):
        return "TLS handshake failed."
    if isinstance(reason, socket.gaierror):
        return "DNS lookup failed."
    if isinstance(reason, TimeoutError):
        return "Request timed out."
    return f"Connection failed ({type(reason).__name__}, errno {getattr(reason, 'errno', '-')})."


def curl_fallback(req, label, issue):
    # Use SteamOS's own libraries if Decky's embedded network stack fails.
    env = os.environ.copy()
    for key in ('LD_LIBRARY_PATH','LD_PRELOAD','SSL_CERT_FILE','SSL_CERT_DIR','CURL_CA_BUNDLE'):
        env.pop(key, None)
    args = ['/usr/bin/curl', '-q', '--proto', '=https', '--silent', '--max-time', '12',
            '--connect-timeout', '5','--user-agent',AGENT, '-H','Accept: application/json',
            '-H','Content-Type: application/json','--write-out','\n%{http_code}']
    if req.data is not None:
        args.extend(['--data-binary','@-'])
    try:
        proc = subprocess.run(args+[req.full_url], input=req.data, capture_output=True,
                              timeout=14, env=env)
    except (OSError, subprocess.TimeoutExpired):
        raise ValueError(f"{label} · {issue} System fallback unavailable.")
    if proc.returncode:
        raise ValueError(f"{label} · {issue} curl {proc.returncode}.")
    payload, _, code = proc.stdout.rpartition(b'\n')
    if not code.isdigit():
        raise ValueError(f"{label} · No HTTP status.")
    return int(code), payload, '60'


# Anonymous Trade search limits. Cached hits do not consume a request.
search_times = []


def pace_search():
    now = time.monotonic()
    search_times[:] = [t for t in search_times if now-t < 21601]
    delay = max([0] + [search_times[-n]+window+.15-now for n,window in
                       ((5,10),(15,60),(30,300),(600,21600)) if len(search_times)>=n])
    if delay>2:
        raise ValueError(f"Trade · Search cooldown. Retry in {int(delay)+1}s.")
    if delay>0:
        time.sleep(delay)
    search_times.append(time.monotonic())


def request(url, body=None, ttl=300):
    label = stage_for(url)
    host = 'poe.ninja' if url.startswith('https://poe.ninja/') else 'Trade'
    key = (url, json.dumps(body))
    now = time.monotonic()
    if key in cache and cache[key][0] > now:
        return cache[key][1]
    remaining = wait_until.get(host, 0) - now
    if remaining > 0:
        raise ValueError(f"{host} · Rate limit. Retry in {int(remaining)+1}s.")
    if label=="Search":
        pace_search()
    req = Request(url, data=json.dumps(body).encode() if body else None,
                  headers={"User-Agent": AGENT, "Content-Type": "application/json",
                           "Accept": "application/json"})
    try:
        with urlopen(req, timeout=10, context=tls_context()) as response:
            code, payload, retry = response.status, response.read(), '60'
    except HTTPError as e:
        code, payload, retry = e.code, b'', e.headers.get('Retry-After','60')
        e.close()
    except (URLError, OSError, HTTPException) as e:
        code, payload, retry = curl_fallback(req, label, network_error(e))
    if code == 429:
        delay = max(1,int(retry)) if retry.isdigit() else 60
        wait_until[host] = time.monotonic() + delay
        raise ValueError(f"{label} · HTTP 429. Retry in {delay}s.")
    if code != 200:
        hint = {403:'Access denied by service.',401:'Authentication required.',
                400:'Check league and item filters.',404:'Endpoint or league not found.'}
        raise ValueError(f"{label} · HTTP {code}. {hint.get(code,'Service unavailable.')}")
    try:
        data = json.loads(payload)
    except (ValueError,UnicodeError):
        raise ValueError(f"{label} · Expected JSON. Check Wi-Fi sign-in or service status.")
    field, expected = ('core',dict) if label=='Currency' else (
        'economyLeagues' if label=='League backup' else 'result',list)
    if not isinstance(data,dict) or not isinstance(data.get(field),expected):
        raise ValueError(f"{label} · Unexpected response ({field}).")
    if label=='Search' and data['result'] and not isinstance(data.get('id'),str):
        raise ValueError("Search · Missing query ID.")
    if len(cache) >= 80:
        cache.pop(next(iter(cache)))
    cache[key] = (time.monotonic() + ttl, data)
    return data


# Last-resort names from Trade at packaging time. No prices are bundled.
BUNDLED = ['Conquerors of Wraeclast', 'HC Conquerors of Wraeclast', 'Standard', 'Hardcore']
league_state = {}


def league_info():
    if time.monotonic() < league_state.get('expires',0):
        return league_state['value']
    try:
        rows=request(TRADE+'data/leagues', ttl=3600)['result']
        names=[x['id'] for x in rows if isinstance(x,dict) and x.get('realm')=='poe2' and x.get('id')]
        if not names:
            raise ValueError('Leagues · Empty Trade list.')
        result=dict(leagues=names)
    except ValueError as original:
        try:
            rows=request(INDEX,ttl=600)['economyLeagues']
            names=[x['name'] for x in rows if isinstance(x,dict) and not x.get('isPrivate')
                   and x.get('name') and (x.get('indexed') or x.get('name') in BUNDLED)]
            if not names:
                raise ValueError("Empty backup list.")
            result=dict(leagues=names,warning=f"Using poe.ninja leagues. {original}")
        except ValueError:
            result=dict(leagues=BUNDLED,warning=f"Bundled leagues. Verify selection. {original}")
    league_state.update(value=result,expires=time.monotonic()+(60 if 'warning' in result else 3600))
    return result


def leagues():
    return league_info()['leagues']


def diagnostics(league):
    league_state.clear()
    rows=[]
    for label, url in [('Leagues',TRADE+'data/leagues'),('Modifiers',TRADE+'data/stats'),('poe.ninja',INDEX)]:
        try:
            cache.pop((url,'null'),None)
            request(url,ttl=86400 if label=='Modifiers' else 3600)
            rows.append(label+' · OK')
        except ValueError as e:
            rows.append(str(e))
    info = league_info()
    choices = info['leagues']
    try:
        sample=dict(name='Gold Ring',base='Gold Ring',rarity='Rare',mods=[])
        price(sample,league if league in choices else choices[0],[])
        rows.append('Search + listings · OK')
    except ValueError as e:
        rows.append(str(e))
    return dict(rows=rows,source='Connection test · sample Gold Ring',**info)

def xread(display):
    """Read a small UTF8_STRING selection from XWayland using SteamOS libX11."""
    import ctypes as c
    x = c.CDLL('libX11.so.6')
    P, U, I = c.c_void_p, c.c_ulong, c.c_int

    def bind(name, result, *args):
        f = getattr(x, name)
        f.restype, f.argtypes = result, args
        return f

    d = bind('XOpenDisplay', P, c.c_char_p)(display.encode())
    if not d:
        return ''
    try:
        root = bind('XDefaultRootWindow', U, P)(d)
        w = bind('XCreateSimpleWindow', U, P,U,I,I,I,I,I,U,U)(d,root,0,0,1,1,0,0,0)
        atom = bind('XInternAtom', U, P,c.c_char_p,I)
        clip, utf, prop = [atom(d,a,0) for a in (b'CLIPBOARD',b'UTF8_STRING',b'DECKQUOTE')]
        bind('XConvertSelection', I, P,U,U,U,U,U)(d,clip,utf,prop,w,0)
        event = (c.c_long*24)()
        check = bind('XCheckTypedEvent', I, P,I,P)
        for _ in range(40):
            if check(d,31,event):  # SelectionNotify
                kind,fmt,n,left,ptr = U(),I(),U(),U(),P()
                get = bind('XGetWindowProperty', I, P,U,U,c.c_long,c.c_long,I,U,P,P,P,P,P)
                status = get(d,w,prop,0,4000,1,utf,*map(c.byref,(kind,fmt,n,left,ptr)))
                if ptr.value:
                    try:
                        if not status and kind.value==utf and fmt.value==8 and not left.value:
                            return c.string_at(ptr,n.value).decode(errors='replace')
                    finally:
                        bind('XFree',I,P)(ptr)
                break
            time.sleep(.015)
    finally:
        bind('XCloseDisplay',I,P)(d)
    return ''


class Hotkey:
    """Observe F8 on one XWayland display. Only send the chord to focused PoE2."""
    def __init__(self, name):
        import ctypes as c
        self.name = name
        self.c = c
        self.x = x = c.CDLL("libX11.so.6")
        self.xt = xt = c.CDLL("libXtst.so.6")
        p,u,i = c.c_void_p,c.c_ulong,c.c_int
        for lib,fn,ret,args in [
            (x,'XOpenDisplay',p,[c.c_char_p]),(x,'XCloseDisplay',i,[p]),
            (x,'XKeysymToKeycode',c.c_ubyte,[p,u]),(x,'XQueryKeymap',i,[p,p]),
            (x,'XGetInputFocus',i,[p,p,p]),(x,'XFetchName',i,[p,u,p]),
            (x,'XFree',i,[p]),(x,'XFlush',i,[p]),
            (xt,'XTestFakeKeyEvent',i,[p,c.c_uint,i,u])]:
            f=getattr(lib,fn)
            f.restype, f.argtypes=ret,args
        self.d=x.XOpenDisplay(name.encode())
        if not self.d:
            raise OSError("No X display")
        self.keys=[x.XKeysymToKeycode(self.d,k) for k in (0xffc5,0xffe3,0xffe9,0x63)]
        self.down=False

    def focused(self):
        c=self.c
        w,mode,title=c.c_ulong(),c.c_int(),c.c_void_p()
        self.x.XGetInputFocus(self.d,c.byref(w),c.byref(mode))
        if w.value<=1 or not self.x.XFetchName(self.d,w,c.byref(title)) or not title.value:
            return False
        try:
            return c.string_at(title).strip().lower()==b'path of exile 2'
        finally:
            self.x.XFree(title)

    def pressed(self):
        buf=(self.c.c_ubyte*32)()
        self.x.XQueryKeymap(self.d,buf)
        def held(k):
            return bool(buf[k//8] & (1<<(k%8)))
        down=held(self.keys[0])
        edge=down and not self.down
        self.down=down
        return edge and all(self.keys) and not any(map(held,self.keys[1:])) and self.focused()

    def scan(self):
        # Wait for an ownership event, without sampling clipboard contents.
        c=self.c
        fixes=c.CDLL("libXfixes.so.3")
        base,err=c.c_int(),c.c_int()
        fixes.XFixesQueryExtension.argtypes=[c.c_void_p,c.c_void_p,c.c_void_p]
        if not fixes.XFixesQueryExtension(self.d,c.byref(base),c.byref(err)):
            return ''
        self.x.XDefaultRootWindow.argtypes=[c.c_void_p]
        self.x.XDefaultRootWindow.restype=c.c_ulong
        self.x.XInternAtom.argtypes=[c.c_void_p,c.c_char_p,c.c_int]
        self.x.XInternAtom.restype=c.c_ulong
        args=(self.d,self.x.XDefaultRootWindow(self.d),self.x.XInternAtom(self.d,b"CLIPBOARD",0))
        fixes.XFixesSelectSelectionInput.argtypes=[c.c_void_p,c.c_ulong,c.c_ulong,c.c_ulong]
        self.x.XCheckTypedEvent.argtypes=[c.c_void_p,c.c_int,c.c_void_p]
        event=(c.c_long*24)()
        while self.x.XCheckTypedEvent(self.d,base.value,event):
            pass
        if not self.focused():
            return ''
        fixes.XFixesSelectSelectionInput(*args,1)
        for state,keys in [(1,self.keys[1:]),(0,self.keys[:0:-1])]:
            for key in keys:
                self.xt.XTestFakeKeyEvent(self.d,key,state,0)
        self.x.XFlush(self.d)
        try:
            for _ in range(60):
                time.sleep(.015)
                if self.x.XCheckTypedEvent(self.d,base.value,event):
                    raw=xread(self.name)
                    return raw if valid(raw) else ''
            return ''
        finally:
            fixes.XFixesSelectSelectionInput(*args,0)
            self.x.XFlush(self.d)

    def close(self):
        self.x.XCloseDisplay(self.d)


async def watch():
    import decky
    displays={}
    retry=0
    try:
        while True:
            if time.monotonic()>=retry:
                retry=time.monotonic()+15
                for name in dict.fromkeys([os.getenv("DISPLAY",":0"),":0",":1"]):
                    if name not in displays:
                        try:
                            displays[name]=Hotkey(name)
                        except (OSError,AttributeError):
                            continue
            for screen in displays.values():
                if screen.pressed():
                    try:
                        raw=await asyncio.to_thread(screen.scan)
                    except (OSError,AttributeError):
                        raw=""
                    await decky.emit("scan",raw,"No item copied. Use Steam + R1 for Runeshape.")
                    break
            await asyncio.sleep(.035 if displays else 2)
    finally:
        for screen in displays.values():
            screen.close()


def valid(raw):
    return len(raw) < 16000 and bool(re.match(r'^(Item Class: [^\n]+\n)?Rarity: ',raw))


def gem_names():
    groups = request(TRADE+'data/items',ttl=86400)['result']
    names = {e['type'] for group in groups if group.get('id')=='gem'
             for e in group.get('entries',[]) if isinstance(e.get('type'),str)
             and e['type'] not in ('Uncut Skill Gem','Uncut Spirit Gem')}
    if not names:
        raise ValueError('No gem names returned. Try F8 on a gem.')
    return sorted(names,key=str.casefold)


def gem_info(raw, name):
    """Read gem-level properties before requirements. Never use required character level."""
    uncut = re.fullmatch(r'(Uncut (?:Spirit|Skill|Support) Gem)(?: \(Level (\d+)\))?',name)
    properties = re.split(r'(?m)^(?:Requirements:|Requires:|Requires Level )',raw,1)[0]

    def number(field):
        m = re.search(r'(?m)^'+field+r':\s*\+?(\d+)',properties)
        return int(m[1]) if m else None

    level = number(r'(?:Gem )?Level')
    if uncut:
        level = int(uncut[2]) if uncut[2] else level
        if not level and uncut[1]!='Uncut Support Gem':
            raise ValueError('Uncut gem level missing.')
        base = uncut[1]+(f' (Level {level})' if level else '')
        return dict(uncut=True,base=base,level=level,details=['Uncut'])
    quality = number('Quality')
    sockets = None
    m = re.search(r'(?m)^(?:Support )?Sockets:[ \t]*([^\r\n]+)',raw)
    if m:
        symbols = m[1].strip()
        if symbols.isdigit():
            sockets = int(symbols)
        elif re.fullmatch(r'[RGBWASD -]+',symbols):
            sockets = len(re.findall('[RGBWASD]',symbols))
    corrupted = 'Corrupted' in raw.splitlines()
    details = []
    if level is not None:
        details.append(f'Level {level}')
    if quality is not None:
        details.append(f'{quality}% quality')
    if sockets is not None:
        details.append(f'{sockets} sockets')
    details.append('Corrupted' if corrupted else 'Uncorrupted')
    return dict(uncut=False,level=level,quality=quality,sockets=sockets,corrupted=corrupted,details=details)


def gem_filters(item):
    if item['uncut']:
        return {}
    def exact(v):
        return {'min':v,'max':v}
    misc={'corrupted':{'option':str(item['corrupted']).lower()}}
    for prop,key in [('level','gem_level'),('sockets','gem_sockets')]:
        if item.get(prop) is not None:
            misc[key]=exact(item[prop])
    result={'misc_filters':{'filters':misc}}
    if item.get('quality') is not None:
        result['type_filters']={'filters':{'quality':exact(item['quality'])}}
    return result


COINS = {'exalted':'ex','divine':'div','chaos':'c','regal':'reg','alch':'alch',
         'chance':'ch','annul':'ann','mirror':'mir','vaal':'v','transmute':'tr',
         'augment':'aug','chaos-orb':'c','exalted-orb':'ex','divine-orb':'div'}


def coin(key):
    name = {'alch':'Alchemy','annul':'Annulment','augment':'Augmentation',
            'transmute':'Transmutation'}.get(key,key.replace('-',' ').title())
    return dict(code=COINS.get(key,key[:4]),name=name)


def quote_line(currency,amount,values=None):
    row = dict(**coin(currency),amount=f'{amount:,.5g}')
    if values:
        row.update(low=f'{min(values):g}',high=f'{max(values):g}',count=len(values))
    return row


def match_total(result):
    total = result.get('total')
    if not isinstance(total,int) or total<0:
        return None
    return f"{total:,}"+('+' if result.get('inexact') else '')


def parse(raw):
    if not valid(raw):
        raise ValueError("No item found. Select an English item and press F8.")
    parts = re.split(r'\n-{5,}\n',raw.replace('\r','').strip())
    header = parts[0].splitlines()
    rarity = next(line[8:] for line in header if line.startswith('Rarity: '))
    names = header[header.index('Rarity: '+rarity)+1:]
    if names and (re.fullmatch(r'Uncut (Skill|Support|Spirit) Gem(?: \(Level \d+\))?',names[-1]) or
                  re.match(r'Item Class: (?:Skill|Support|Spirit|Meta) Gems?$',header[0])):
        rarity='Gem'
    if rarity not in ['Rare','Unique','Normal','Currency','Gem'] or not names or len(names)>2:
        raise ValueError("Use gear, a gem or currency.")
    if 'Unidentified' in raw.splitlines() and rarity=='Unique':
        raise ValueError("Identify this unique before checking its price.")
    if any(len(n)>100 or not n.strip() for n in names):
        raise ValueError("Invalid item name.")
    if rarity=='Normal' and names[-1].startswith('Superior '):
        names[-1]=names[-1][9:]
    item = dict(name=names[0],base=names[-1],rarity=rarity,mods=[])
    if rarity=='Gem':
        item.update(gem_info(raw,names[-1]))
        item['name']=item['base']
    if rarity=='Rare':
        groups = request(TRADE+'data/stats',ttl=86400)['result']
        stats = {e['text'].replace('+#','#'):e['id'] for g in groups if isinstance(g,dict) and g.get('id')=='explicit'
                 for e in g.get('entries',[]) if isinstance(e,dict) and e.get('text') and e.get('id') and 'option' not in e}
        if not stats:
            raise ValueError('Modifiers · No explicit stats returned.')
        for line in '\n'.join(parts[1:]).splitlines():
            if line.startswith('{'):
                continue
            line = re.sub(r'\([-+]?\d+(?:\.\d+)?[-–][-+]?\d+(?:\.\d+)?\)', '', line)
            pattern = re.sub(r'\+?\d+(?:\.\d+)?','#',line)
            if pattern in stats and pattern.count('#')==1 and not re.search(r'-\d',line):
                value = float(re.search(r'\d+(?:\.\d+)?',line)[0])
                if value>0 and not any(m['id']==stats[pattern] for m in item['mods']):
                    item['mods'].append(dict(label=line,id=stats[pattern],roll=value,min=max(1,int(value*.8))))
    return item


def currency(name, league):
    data = request(NINJA+urlencode(dict(league=league,type='Currency'),quote_via=quote))
    core = data['core']
    if not isinstance(core.get('rates'),dict) or not core.get('primary'):
        raise ValueError("Currency · Missing exchange rates for this league.")
    ident = next((x.get('id') for x in (data.get('items') or [])+(core.get('items') or [])
                  if isinstance(x,dict) and x.get('name')==name),None)
    rates = {**core['rates'],core['primary']:1}
    rates = {k:v for k,v in rates.items() if isinstance(v,(int,float)) and v>0}
    value = 1/rates[ident] if ident in rates else next(
        (x.get('primaryValue') for x in data.get('lines') or [] if isinstance(x,dict) and ident and x.get('id')==ident),None)
    if not value:
        raise ValueError("No poe.ninja currency quote for this item and league.")
    return dict(source="poe.ninja · per unit",quotes=[quote_line(k,value*r) for k,r in rates.items() if k!=ident],rows=[f"{value*r:,.5g} {k}" for k,r in rates.items() if k!=ident])


def priority(mod):
    # Only breaks ties for which of the two original modifiers to retain.
    label = mod['label'].lower()
    for rank, phrase in enumerate(('level of all', 'movement speed', 'maximum life',
                                   'attack speed', 'cast speed', 'critical', 'resistance')):
        if phrase in label:
            return rank
    return 100


def plans(item, selected, auto):
    """Yield distinct queries in order of similarity, never changing league or rarity."""
    if auto:
        mods = item['mods'][:2]
    else:
        mods = [m for m in item['mods'] if m['id'] in selected]
    candidates = [(mods,80,'available')]
    if auto and item['rarity']=='Rare' and mods:
        candidates.append((mods,60,'available'))
        if len(mods)>1:
            candidates.append(([min(mods,key=priority)],60,'available'))
        candidates.append(([],0,'available'))
    elif auto:
        # Uniques retain their identity even if the only offers are offline.
        candidates.append((mods,80,'any'))
    seen=set()
    for chosen,percent,status in candidates:
        bounds={m['id']:m['min'] if percent==80 else max(1,int(m['roll']*.6))
                for m in chosen}
        key=(status,tuple(sorted(bounds.items())))
        if key in seen:
            continue
        seen.add(key)
        if item['rarity']=='Rare':
            match=f"{len(bounds)} mod{'s' if len(bounds)>1 else ''} · {percent}%" if bounds else "Base only"
        elif item['rarity']=='Gem':
            match='Same gem'
        else:
            match='Same unique' if item['rarity']=='Unique' else "Same base"
        if status=='any':
            match="Offline possible · "+match
        yield status,bounds,match


def trade_rows(item, league, status, bounds):
    filters = [dict(id=stat,value={'min':minimum}) for stat,minimum in bounds.items()]
    q = dict(status={'option':status},type=item['base'],stats=[dict(type='and',filters=filters)],
             filters={'type_filters':{'filters':{'rarity':{'option':item['rarity'].lower()}}}})
    if item['rarity']=='Gem':
        q['filters']=gem_filters(item)
    if item['rarity']=='Unique':
        q['name']=item['name']
    result = request(TRADE+'search/poe2/'+quote(league,safe=''),dict(query=q,sort={'price':'asc'}),60)
    ids = result['result'][:10]
    summary=dict(total=match_total(result),sample=0,quotes=[],rows=[])
    if not ids:
        return summary
    url = TRADE+'fetch/'+','.join(ids)+'?'+urlencode({'query':result['id'],'realm':'poe2'})
    groups = defaultdict(list)
    for entry in request(url,ttl=60)['result']:
        if not isinstance(entry,dict) or not isinstance(entry.get('listing'),dict):
            continue
        p = entry['listing'].get('price')
        if isinstance(p,dict) and p.get('currency') and isinstance(p.get('amount'),(int,float)) and p['amount']>0:
            groups[p['currency']].append(p['amount'])
    summary['sample']=sum(map(len,groups.values()))
    summary['quotes']=[quote_line(k,median(v),v) for k,v in sorted(groups.items(),key=lambda x:-len(x[1]))]
    summary['rows']=[f"{median(v):g} {k}  ·  {min(v):g}–{max(v):g}  (n={len(v)})"
            for k,v in sorted(groups.items(),key=lambda x:-len(x[1]))]
    return summary


def price(item,league,selected,auto=False):
    if league not in leagues():
        raise ValueError("Refresh the league list.")
    if item['rarity']=='Currency':
        return currency(item['name'],league)
    for attempt,(status,bounds,match) in enumerate(plans(item,selected,auto),1):
        summary=trade_rows(item,league,status,bounds)
        if summary['rows']:
            details=item.get('details',[])[:]
            for m in item['mods']:
                if m['id'] in bounds:
                    label=re.sub(r'\d+(?:\.\d+)?',str(bounds[m['id']]),m['label'],count=1)
                    details.append('Min '+label)
            if item['rarity']=='Unique':
                details.append('All rolls and variants')
            if item['rarity']=='Rare' and not bounds:
                details.append('Reference only · modifiers ignored')
            return dict(source="Trade · lowest listings · median",**summary,match=match,details=details,
                        bounds=bounds,attempts=attempt,automatic=auto)
    if auto:
        return dict(match=match, details=item.get('details',[]),error=f"No priced matches for {item['base']} in {league} after {attempt} searches.",
                    automatic=True,attempts=attempt,bounds={},total=summary["total"],sample=0)
    return dict(match=match,error="No priced matches for this selection.",automatic=False,total=summary["total"],sample=0)

def run(action,raw,league,selected):
    try:
        if action=='diagnostics':
            return diagnostics(league)
        if action=='leagues':
            return league_info()
        if action=='gems':
            return dict(gems=gem_names())
        if action=='read':
            return dict(item=parse(raw),raw=raw)
        if action in ('auto','price'):
            return price(parse(raw),league,selected,auto=action=='auto')
    except ValueError as e:
        return dict(error=str(e) if not isinstance(e,json.JSONDecodeError) else 'Invalid market response.')
    except (OSError,KeyError,TypeError,IndexError,AttributeError,ZeroDivisionError,StopIteration) as e:
        return dict(error=f"{action} · Unexpected data ({type(e).__name__}). Run Test connection.")
    return dict(error='Unknown action.')


def reward_prices(rows, league):
    """Per-stack prices, compared in divine equivalents. No screenshot goes online."""
    if league not in leagues():
        raise ValueError("Verify the selected league.")
    categories=['Currency']
    names=' '.join(r.get('name','').lower() for r in rows)
    if any(k in names for k in ('rune','aldur','legacy','saga','boon','tending','carnage','thrud','katla','kolr','astrid','serle','sidereus','cadigan')):
        categories.append('Runes')
    for hint,category in [('alloy','Verisium'),('flux','Expedition'),('uncut','UncutGems')]:
        if hint in names:
            categories.append(category)
    def norm(name):
        return re.sub('[^a-z0-9]','',name.lower())
    values={'divineorb':1.0}
    rate=None
    problems=[]
    for category in categories:
        try:
            d=request(NINJA+urlencode(dict(league=league,type=category),quote_via=quote),ttl=300)
            core=d['core']
            if core.get('primary')!='divine':
                problems.append(category)
                continue
            rate=core.get('rates',{}).get('exalted') or rate
            for key,amount in core.get('rates',{}).items():
                if isinstance(amount,(float,int)) and amount>0:
                    values[norm(key+' Orb')]=1/amount
            lookup={a['id']:a['name'] for a in d['items']}
            for entry in d['lines']:
                v=entry.get('primaryValue')
                if entry.get('id') in lookup and isinstance(v,(int,float)) and v>0:
                    values[norm(lookup[entry['id']])]=v
        except (ValueError,KeyError,TypeError,AttributeError):
            problems.append(category)
    out=[]
    for row in rows:
        name=row.get('name','Unread')[:90]
        count=row.get('stack',1)
        unit=values.get(norm(name))
        value=unit*count if unit and isinstance(count,int) and 1<=count<=999 else None
        price='N/A'
        if value:
            price=f"{value:.3g} div" if value>=1 or not rate else f"{value*rate:.3g} ex"
        currency='divine' if value and (value>=1 or not rate) else 'exalted'
        out.append(dict(box=row['box'],name=name,stack=count,price=price,value=value,
                        coin=coin(currency) if value else None))
    maximum=max((r['value'] or 0 for r in out),default=0)
    for row in out:
        row['best']=bool(maximum and row['value']==maximum)
    return dict(entries=out,warning="No feed: "+', '.join(problems) if problems else '')


def shot_dirs():
    from pathlib import Path
    home=Path(os.getenv('DECKY_USER_HOME') or Path.home())
    roots=[home/'.local/share/Steam/userdata',home/'.steam/steam/userdata']
    return {folder.resolve() for root in roots for folder in root.glob('*/760/remote/2694490/screenshots')
            if folder.is_dir()}


def newest_shot(since):
    latest=None
    for folder in shot_dirs():
        # The directory mtime changes when Steam adds a new screenshot.
        if folder.stat().st_mtime_ns < since:
            continue
        for file in folder.iterdir():
            if file.suffix.lower() not in ('.jpg','.jpeg','.png') or file.is_symlink():
                continue
            st=file.stat()
            if st.st_mtime_ns>since and (not latest or st.st_mtime_ns>latest[0]):
                latest=(st.st_mtime_ns,file)
    return latest


async def monitor(plugin):
    import decky
    while True:
        await asyncio.sleep(.45)
        if not plugin.enabled:
            continue
        try:
            shot=await asyncio.to_thread(newest_shot,plugin.since)
            if not shot or not plugin.enabled or shot[0]<=plugin.since:
                continue
            plugin.since=time.time_ns()
            await asyncio.sleep(.22)
            if not plugin.enabled or shot[1].is_symlink():
                continue
            if not 0<shot[1].stat().st_size<12*1024*1024:
                plugin.last='Screenshot size unsupported.'
                continue
            plugin.frame=await asyncio.to_thread(shot[1].read_bytes)
            plugin.serial+=1
            plugin.last='Reading Runeshape rewards…'
            await decky.emit('screenshot',plugin.serial,len(plugin.frame))
        except OSError:
            plugin.last='Cannot read Steam screenshot.'


class Plugin:
    enabled=False
    serial=0
    frame=b''
    panel=None
    timer=None
    last=''
    history=[]
    since=0

    def hide(self):
        if self.timer:
            self.timer.cancel()
            self.timer=None
        if self.panel:
            self.panel.close()
            self.panel=None

    def display(self,rows,title,subtitle,duration=10,card=None):
        self.hide()
        try:
            from dqpanel import Panel
            self.panel=Panel()
            self.panel.draw(rows,title,subtitle,card)
            self.timer=asyncio.get_running_loop().call_later(duration,self.hide)
        except (OSError,RuntimeError,ImportError,AttributeError,ValueError):
            self.hide()
            self.last='Overlay unavailable. See results below.'

    async def settings(self,enabled):
        if isinstance(enabled,bool) and self.enabled!=enabled:
            self.since=time.time_ns()
            self.enabled=enabled
            self.serial+=1
            self.frame=b''
            self.last=''
            self.history=[]
            self.hide()
        return dict(enabled=self.enabled,history=self.history,last=self.last)

    async def chunk(self,serial,offset):
        import base64
        if self.enabled and serial==self.serial and isinstance(offset,int) and offset>=0:
            part=self.frame[offset:offset+262144]
            if offset+len(part)>=len(self.frame):
                self.frame=b''
            return base64.b64encode(part).decode('ascii')
        return ''

    async def show_quote(self,item,result,league):
        if not self.history:
            self.last=''
        card=dict(item=item,result=result,league=league)
        self.display([],item['name'],'',duration=13,card=card)

    async def show(self,title,message):
        self.history=[]
        self.last=str(title)[:50]+' · '+str(message)[:150]
        self.display([],str(title)[:50],str(message)[:150])

    async def rewards(self,serial,rows,league):
        if serial!=self.serial or not self.enabled:
            return
        self.history=[]
        if not rows:
            self.last='No Runeshape rows detected.'
            self.hide()
            return
        async with lock:
            info=await asyncio.to_thread(league_info)
            if league not in info['leagues']:
                league=info['leagues'][0]
            result=await asyncio.to_thread(reward_prices,rows[:20],league)
        if serial!=self.serial or not self.enabled:
            return
        self.history=result['entries']
        self.last=league+' · '+(result['warning'] or 'Stack totals · gold = highest priced')
        self.display(self.history,'DeckQuote',self.last,15)

    async def query(self,action,raw,league,selected):
        async with lock:
            return await asyncio.to_thread(run,action,raw,league,selected)

    async def _main(self):
        self.watcher=asyncio.create_task(watch())
        self.monitor=asyncio.create_task(monitor(self))

    async def _unload(self):
        self.hide()
        self.enabled=False
        for name in ('watcher','monitor'):
            task=getattr(self,name,None)
            if task:
                task.cancel()
