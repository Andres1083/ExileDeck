"""Temporary click-through Gamescope overlay. All drawing happens on the asyncio thread."""
import ctypes as C
import os
import textwrap
P,U,I,D,S=C.c_void_p,C.c_ulong,C.c_int,C.c_double,C.c_char_p

class Visual(C.Structure):
    _fields_=[('visual',P),('vid',U),('screen',I),('depth',I),('cls',I),('red',U),
              ('green',U),('blue',U),('map',I),('bits',I)]

class Attributes(C.Structure):
    _fields_=[('background_pixmap',U),('background_pixel',U),('border_pixmap',U),('border_pixel',U),
              ('bit_gravity',I),('win_gravity',I),('backing_store',I),('backing_planes',U),
              ('backing_pixel',U),('save_under',I),('event_mask',C.c_long),('skip',C.c_long),
              ('override_redirect',I),('colormap',U),('cursor',U)]

def bind(lib,name,res,*args):
    fn=getattr(lib,name)
    fn.restype,fn.argtypes=res,args
    return fn

class Panel:
    d=None
    ctx=None
    surface=None
    def __init__(self):
        self.x=C.CDLL("libX11.so.6")
        self.c=C.CDLL("libcairo.so.2")
        self.ext=C.CDLL('libXext.so.6')
        try:
            self.open()
        except Exception:
            self.close()
            raise

    def open(self):
        x=self.x
        for name in dict.fromkeys([os.environ.get('DISPLAY') or ':0',':0']):
            self.d=d=bind(x,'XOpenDisplay',P,S)(name.encode())
            if d: break
        if not d: raise RuntimeError("No display")
        root=bind(x,'XDefaultRootWindow',U,P)(d)
        screen=bind(x,'XDefaultScreen',I,P)(d)
        self.w=w=bind(x,'XDisplayWidth',I,P,I)(d,screen)
        self.h=h=bind(x,'XDisplayHeight',I,P,I)(d,screen)
        vi=Visual()
        if not bind(x,'XMatchVisualInfo',I,P,I,I,I,P)(d,screen,32,4,C.byref(vi)):
            raise RuntimeError("No 32-bit visual")
        attr=Attributes()
        attr.override_redirect=1
        attr.colormap=bind(x,'XCreateColormap',U,P,U,P,I)(d,root,vi.visual,0)
        self.win=win=bind(x,'XCreateWindow',U,P,U,I,I,I,I,I,I,I,P,U,P)(
            d,root,0,0,w,h,0,32,1,vi.visual,2|8|512|8192,C.byref(attr))
        bind(x,'XStoreName',I,P,U,S)(d,win,b'DeckQuote')
        bind(self.ext,'XShapeCombineRectangles',None,P,U,I,I,I,P,I,I,I)(d,win,2,0,0,None,0,0,0)
        atom=bind(x,'XInternAtom',U,P,S,I)(d,b'GAMESCOPE_EXTERNAL_OVERLAY',0)
        one=U(1)
        bind(x,'XChangeProperty',I,P,U,U,U,I,I,P,I)(d,win,atom,6,32,0,C.byref(one),1)
        buf=bind(x,'XCreatePixmap',U,P,U,I,I,I)(d,win,w,h,32)
        self.surface=bind(self.c,'cairo_xlib_surface_create',P,P,U,P,I,I)(d,buf,vi.visual,w,h)
        self.ctx=bind(self.c,'cairo_create',P,P)(self.surface)
        self.buf=buf

    def draw(self,rows,title,subtitle):
        c=self.c
        def op(name,*types):
            f=bind(c,'cairo_'+name,None,P,*types)
            return lambda *args:f(self.ctx,*args)
        color=op('set_source_rgba',D,D,D,D)
        rect=op('rectangle',D,D,D,D)
        fill=op('fill')
        move=op('move_to',D,D)
        text=op('show_text',S)
        font=op('set_font_size',D)
        cyan=(.43,.95,.81,1)
        gold=(1,.81,.42,1)
        white=(.94,.97,1,1)
        def box(x,y,w,h,accent):
            color(.02,.06,.1,.96);rect(x,y,w,h);fill()
            color(*accent);rect(x,y,3,h);fill()
        def label(x,y,txt,size,col):
            color(*col);font(size);move(x,y);text(txt.encode())
        op('set_operator',I)(1)
        color(0,0,0,0);op('paint')()
        op('set_operator',I)(2)
        scale=self.h/800
        op('scale',D,D)(scale,scale)
        op('select_font_face',S,I,I)(b'sans',0,1)
        width=self.w/scale
        if not rows:
            lines=textwrap.wrap(subtitle,36)[:4]
            x=(width-440)/2
            box(x,32,440,54+25*len(lines),cyan)
            label(x+14,61,title[:39],17,cyan)
            for n,line in enumerate(lines):
                label(x+14,89+25*n,line,18,white)
        else:
            used=[]
            for r in rows:
                left,top,right,bottom=[float(v) for v in r['box']]
                w=132
                x=right*width+8
                if x+w>width-5: x=max(4,left*width-w-8)
                y=max(3,min(761,(top+bottom)*400-17))
                while any(abs(x-a)<w and abs(y-b)<35 for a,b in used) and y<756:
                    y+=35
                y=min(y,762)
                used.append((x,y))
                accent=gold if r.get('best') else cyan
                box(x,y,w,34,accent)
                label(x+9,y+23,r['price'][:14],16,accent)
            box(14,752, min(width-28,465),34,cyan)
            label(25,775,subtitle[:45],15,white)
        bind(c,'cairo_surface_flush',None,P)(self.surface)
        bind(self.x,'XSetWindowBackgroundPixmap',I,P,U,U)(self.d,self.win,self.buf)
        bind(self.x,'XMapWindow',I,P,U)(self.d,self.win)
        bind(self.x,'XClearWindow',I,P,U)(self.d,self.win)
        bind(self.x,'XSync',I,P,I)(self.d,0)

    def close(self):
        if self.ctx:
            bind(self.c,'cairo_destroy',None,P)(self.ctx)
            self.ctx=None
        if self.surface:
            bind(self.c,'cairo_surface_destroy',None,P)(self.surface)
            self.surface=None
        if self.d:
            bind(self.x,'XCloseDisplay',I,P)(self.d)
            self.d=None
