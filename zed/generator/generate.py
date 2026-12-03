import json, re
from collections import defaultdict, OrderedDict
from parse import load
mac=load('default-macos.json'); lin=load('default-linux.json')

ORDER=['ctrl','alt','shift']
def split(stroke):
    if stroke.endswith('--'): return set(stroke[:-2].split('-'))-{''}, '-'
    p=stroke.split('-'); return set(p[:-1])-{''}, p[-1]
def fmt(mods,key): return '-'.join([m for m in ORDER if m in mods]+[key])

# GNOME grabs these before Zed sees them (from gsettings on this machine).
GNOME = {'ctrl-alt-up','ctrl-alt-down','ctrl-alt-left','ctrl-alt-right','ctrl-alt-shift-up',
 'ctrl-alt-shift-down','ctrl-alt-shift-left','ctrl-alt-shift-right','ctrl-alt-t','ctrl-alt-d',
 'ctrl-alt-delete','ctrl-alt-tab','ctrl-alt-escape','ctrl-alt-shift-r','alt-tab','alt-shift-tab',
 'alt-escape','alt-shift-escape','alt-space','alt-f1','alt-f2','alt-f4','alt-f6','alt-f7','alt-f8','alt-f10'}
GNOME |= {f'ctrl-alt-f{i}' for i in range(1,13)}

# keyd names for keys we route in the Zed rule
KEYD = {"'":'apostrophe',',':'comma','.':'dot','/':'slash',';':'semicolon','[':'leftbrace',']':'rightbrace'}
def kd(k): return KEYD.get(k,k)

keyd_rules = OrderedDict()   # "layer.key" -> output, added to [dev-zed-zed*]
SKIP='SKIP'

def translate(stroke):
    """Linux keystroke Zed receives for a Mac combo, given keyd + the Zed rule."""
    mods,key=split(stroke)
    cmd,opt,ctrl,sh='cmd' in mods,'alt' in mods,'ctrl' in mods,'shift' in mods
    if 'fn' in mods: return SKIP
    S={'shift'} if sh else set()
    if ctrl and not cmd: return SKIP            # real-Ctrl Mac bindings: Ctrl is ⌘'s on Linux
    if cmd and ctrl:                            # ⌘+Ctrl: only syntax-node selection
        if opt or sh: return SKIP
        m={'left':'alt-shift-left','right':'alt-shift-right','up':'alt-shift-pageup','down':'alt-shift-pagedown'}
        if key in m:
            keyd_rules[f'cmd+control.{key}']={'left':'A-S-left','right':'A-S-right','up':'A-S-pageup','down':'A-S-pagedown'}[key]
            return m[key]
        return SKIP
    if cmd and opt:
        if key=='left': return SKIP if sh else 'ctrl-pageup'
        if key=='right': return SKIP if sh else 'ctrl-pagedown'
        if key in ('up','down'):
            if sh: return SKIP
            keyd_rules[f'cmd+opt.{key}']=f'C-S-{key}'; return f'ctrl-shift-{key}'
        out=fmt({'ctrl','alt'}|S,key)
        if out in GNOME:
            alt=fmt({'ctrl','alt','shift'},key)
            if sh or alt in GNOME: return SKIP
            keyd_rules[f'cmd+opt.{kd(key)}']=f'C-A-S-{kd(key)}'; return alt
        keyd_rules[f'cmd+opt.{kd(key)}']=f'C-A-{kd(key)}'
        return out
    if cmd:
        if sh:
            if key in ('tab','3','4','5','r'): return SKIP
            if key in ('[','{'): return 'ctrl-pageup'
            if key in (']','}'): return 'ctrl-pagedown'
            if key=='g': return 'shift-f3'
        if key=='{': return 'ctrl-pageup'
        if key=='}': return 'ctrl-pagedown'
        if not sh:
            if key=='g': return 'f3'
            if key=='c': return 'ctrl-insert'
            if key=='v': return 'shift-insert'
            if key=='q': return 'ctrl-q'
        if key in ('space','tab','`','h','m'): return SKIP
        if key=='left': return fmt(S,'home')
        if key=='right': return fmt(S,'end')
        if key=='up': return fmt({'ctrl'}|S,'home')
        if key=='down': return fmt({'ctrl'}|S,'end')
        if key=='delete' and not sh:
            keyd_rules['cmd.delete']='C-A-S-delete'; return 'ctrl-alt-shift-delete'
        if key=='backspace':
            if sh: return fmt({'ctrl','shift'},'backspace')
            keyd_rules['cmd.backspace']='C-A-S-backspace'; return 'ctrl-alt-shift-backspace'
        return fmt({'ctrl'}|S,key)
    if opt:
        m={'left':('ctrl','left'),'right':('ctrl','right'),'backspace':('ctrl','backspace'),'delete':('ctrl','delete'),'up':('alt','up'),'down':('alt','down')}
        if key in m: return fmt(S|{m[key][0]},m[key][1])
        if key in ('a','l','s'): return SKIP      # opt layer keeps GNOME Super shortcuts
        out=fmt({'alt'}|S,key)
        if out in GNOME: return SKIP
        keyd_rules[f'opt.{kd(key)}']=f'A-{kd(key)}'
        return out
    return fmt(S,key)

def norm(k):
    return ' '.join(fmt(*split(s)) for s in k.split(' '))
L={}
for b in lin:
    for k,a in b.get('bindings',{}).items(): L[(b.get('context',''),norm(k))]=a

over=defaultdict(OrderedDict); src={}; clashes=[]; skipped=0
for b in mac:
    ctx=b.get('context','')
    for k,a in b.get('bindings',{}).items():
        tr=[translate(s) for s in k.split(' ')]
        if SKIP in tr: skipped+=1; continue
        lk=' '.join(tr)
        if any(t in GNOME for t in tr): skipped+=1; continue
        if L.get((ctx,lk),'<none>')==a and (ctx,lk) not in src: continue
        if (ctx,lk) in src and over[ctx].get(lk)!=a:
            prev=src[(ctx,lk)]
            # prefer a plain ⌘ binding over a composite one
            if 'alt' in prev or 'ctrl' in prev: pass
            else: clashes.append((ctx,lk,prev,k)); continue
        over[ctx][lk]=a; src[(ctx,lk)]=k

# Terminal: ⌘+C/V arrive as Ctrl+Insert / Shift+Insert (keyd), make them copy/paste
over['Terminal'].setdefault('ctrl-insert','terminal::Copy')
over['Terminal'].setdefault('shift-insert','terminal::Paste')

blocks=[{'context':c,'bindings':dict(v)} for c,v in over.items() if v]
json.dump(blocks,open('keymap.generated.json','w'),indent=2,ensure_ascii=False)
json.dump(keyd_rules,open('keyd_rules.json','w'),indent=1)
print('overrides:',sum(len(b['bindings']) for b in blocks),'in',len(blocks),'contexts; skipped',skipped)
print('keyd rules:',len(keyd_rules)); print('clashes:',len(clashes))
for c in clashes: print('  ',c)
