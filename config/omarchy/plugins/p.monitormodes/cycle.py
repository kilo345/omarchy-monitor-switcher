#!/usr/bin/env python3
"""User monitor modes; Hyprland Lua API, with live verification and rollback."""
import math, fcntl, json, os, pathlib, re, subprocess, sys, time
ROOT = pathlib.Path.home()/".config/hypr/monitor-modes"
LABELS = {'main':'Main screen only','extended':'Extended','second':'Second Only'}
def run(*args):
    p = subprocess.run(args, text=True, capture_output=True, timeout=8)
    if p.returncode: raise RuntimeError(p.stderr.strip() or p.stdout.strip())
    return p.stdout.strip()
def monitors():
    ms=[m for m in json.loads(run('hyprctl','-j','monitors','all')) if m['name']!='FALLBACK']
    names={str(m['id']):m['name'] for m in ms}
    for m in ms:
        m['mirrorOf']=names.get(str(m.get('mirrorOf')),m.get('mirrorOf','none'))
    return ms
def read(name, default):
    try: return json.loads((ROOT/name).read_text())
    except FileNotFoundError: return default

def save(name, value):
    p = ROOT/(name+'.tmp'); p.write_text(json.dumps(value, indent=2)+'\n'); p.replace(ROOT/name)
def lua(v):
    if isinstance(v,bool): return 'true' if v else 'false'
    return json.dumps(v)
def rule_code(rules):
    return '\n'.join('hl.monitor({'+', '.join(k+' = '+lua(v) for k,v in r.items())+'})' for r in rules)
def apply(rules):
    out = run('hyprctl','repl',rule_code(rules))
    if re.search(r'error|invalid|failed',out,re.I): raise RuntimeError(out)
def touch_code(cfg, enabled):
    name=cfg.get('touchscreen')
    if not name: return ''
    # Preserve the user's explicit Omarchy touchscreen toggle.
    flag=pathlib.Path.home()/'.local/state/omarchy/toggles/hypr/touchscreen-disabled-name'
    if flag.exists() and flag.read_text().strip()==name: enabled=False
    return 'hl.device({name = '+lua(name)+', enabled = '+lua(enabled)+', output = '+lua(cfg.get('main','eDP-1'))+'})'

def set_touch(cfg, enabled):
    code=touch_code(cfg,enabled)
    if code:
        out=run('hyprctl','repl',code)
        if re.search(r'error|invalid|failed',out,re.I): raise RuntimeError(out)

def live_mode(ms, main):
    active=[m for m in ms if not m.get('disabled')]
    if any(m.get('mirrorOf','none') not in ('none','',None) for m in active): return 'mirror'
    if len(active)>1: return 'extended'
    return 'main' if active and active[0]['name']==main else 'second'
def snapshot(ms):
    rules=[]; disabled=[]
    for m in ms:
        n=m['name']
        if m.get('disabled'): disabled.append({'output':n,'disabled':True}); continue
        r={'output':n,'disabled':False,'mode':f"{m['width']}x{m['height']}@{m['refreshRate']}", 'position':f"{m['x']}x{m['y']}", 'scale':m['scale'],'transform':m['transform'],'mirror':m.get('mirrorOf','none') if m.get('mirrorOf','none')!='none' else ''}
        rules.append(r)
    return sorted(rules,key=lambda r:bool(r['mirror']))+disabled

def valid_layout(ms, desired, primary, active):
    enabled=[m for m in ms if not m.get('disabled')]
    if {m['name'] for m in enabled} != set(active): return False
    if desired=='mirror':
        return all(m.get('mirrorOf','none') == (primary if m['name']!=primary else 'none') for m in enabled)
    if any(m.get('mirrorOf','none')!='none' for m in enabled): return False
    for i,a in enumerate(enabled):
        aw,ah=a['width']/a['scale'],a['height']/a['scale']
        if a['transform']%2: aw,ah=ah,aw
        for b in enabled[i+1:]:
            bw,bh=b['width']/b['scale'],b['height']/b['scale']
            if b['transform']%2: bw,bh=bh,bw
            if a['x']<b['x']+bw and b['x']<a['x']+aw and a['y']<b['y']+bh and b['y']<a['y']+ah: return False
    return True

def physical_connectors():
    result={}
    for path in pathlib.Path('/sys/class/drm').glob('card*-*/status'):
        name=path.parent.name.split('-',1)[1]
        try: result[name]=result.get(name,False) or path.read_text().strip()=='connected'
        except OSError: pass
    return result

def discover_monitors(ms,cfg,physical):
    # In unsafe/FALLBACK mode Hyprland may omit even the connected disabled panel.
    ms=[m for m in ms if m['name']!='FALLBACK' and physical.get(m['name'],True)]
    name=cfg.get('main')
    if name and physical.get(name) and not any(m['name']==name for m in ms):
        p=cfg.get('displays',{}).get(name,{})
        modes=p.get('availableModes',[])
        match=re.match(r'(\d+)x(\d+)',next(iter(modes),'1920x1080'))
        width,height=map(int,match.groups())
        ms.append(dict(name=name,id=-1,disabled=True,width=width,height=height,
                       scale=p.get('scale',1),transform=p.get('transform',0),x=0,y=0,
                       refreshRate=60,mirrorOf='none',availableModes=modes))
    return ms

def needs_recovery(ms, primary, saved_mode):
    # 'monitors all' includes disabled connectors but excludes unplugged ones.
    laptop=next((m for m in ms if m['name']==primary),None)
    if not laptop: return False
    externals=[m for m in ms if m['name']!=primary and m.get('availableModes')]
    usable=[m for m in ms if not m.get('disabled') and m.get('width',0)>0 and m.get('height',0)>0]
    return not usable or (not externals and (laptop.get('disabled') or saved_mode!='main'))

def main():
    lock=open(ROOT/'cycle.lock','w')
    try: fcntl.flock(lock,fcntl.LOCK_EX | (fcntl.LOCK_NB if len(sys.argv)>1 and sys.argv[1]=='reconcile' else 0))
    except BlockingIOError: return
    cfg=read('settings.json',{})
    order=[m for m in cfg.get('order',list(LABELS)) if m in LABELS]
    if sorted(order)!=sorted(LABELS): raise ValueError('order must contain main, extended, second once each')
    ms=discover_monitors(monitors(),cfg,physical_connectors())
    if not ms: raise RuntimeError('No connected displays found')
    for m in ms:
        if not re.fullmatch(r'[A-Za-z0-9_.-]+',m['name']): raise ValueError('Unsupported connector name')
    names=[m['name'] for m in ms]
    primary=cfg.get('main')
    if primary not in names: primary=next((n for n in names if re.match(r'^(eDP|LVDS|DSI)-',n)),names[0])
    others=[n for n in names if n!=primary]
    secondary=cfg.get('second') if cfg.get('second') in others else next(iter(others),None)
    profiles=cfg.setdefault('displays',{})
    for m in ms:
        if m['name'] not in profiles:
            profiles[m['name']]={'mode':'preferred','scale':m.get('scale',1) or 1,'transform':m.get('transform',0),'position':f"{m.get('x',0)}x{m.get('y',0)}",'availableModes':m.get('availableModes',[])}
    current=live_mode(ms,primary)
    arg=sys.argv[1] if len(sys.argv)>1 else 'status'
    if arg=='status':
        print(json.dumps({'mode':current,'order':order,'main':primary,'second':secondary or '', 'accent':cfg.get('accent','#CC6A18')}))
        return
    if arg=='reconcile':
        if not needs_recovery(ms, primary, read('state.json',{}).get('mode')):
            print(json.dumps({'recovery':'idle','outputs':[(m['name'],m.get('disabled')) for m in ms]}))
            return
        arg='main'
    desired=read('state.json',{}).get('mode',current) if arg=='restore' else (order[((order.index(current) if current in order else -1)+1)%len(order)] if arg=='cycle' else arg)
    if desired not in LABELS: raise ValueError('Unknown mode: '+desired)
    requested=desired
    note=''
    if not others and desired!='main': desired='main'; note='No second display connected'
    active=([primary] if desired=='main' else [secondary] if desired=='second' else [primary]+others)
    rules=[]
    offset=0
    by_name={m['name']:m for m in ms}
    for n in [primary]+others:
        p=profiles[n]
        position=f'{offset}x0'
        m=by_name[n]
        mode=p.get('mode','preferred')
        dimensions=re.match(r'(\d+)x(\d+)',mode)
        width,height=(map(int,dimensions.groups()) if dimensions else (m['width'],m['height']))
        if int(p.get('transform',0))%2: width,height=height,width
        offset+=math.ceil(width/float(p.get('scale',1)))
        r={'output':n,'disabled':False,'mode':p.get('mode','preferred'),'position':position,'scale':p.get('scale',1),'transform':p.get('transform',0),'mirror':primary if desired=='mirror' and n!=primary else ''}
        if n in active: rules.append(r)
    # Enable and verify the destination before disabling the old display.
    before=snapshot(ms)
    try:
        # Touch events may dereference a missing focused monitor in Hyprland 0.56.2.
        # Quiesce the internal touchscreen before any output transition.
        set_touch(cfg,False)
        # Bring the mirror source online before attaching any mirror to it.
        initial=[dict(r,mirror='') for r in rules] if desired=='mirror' else rules
        apply(initial)
        for _ in range(50):
            now=monitors()
            if all(any(m['name']==n and not m.get('disabled') for m in now) for n in active): break
            time.sleep(.1)
        else: raise RuntimeError('Destination display did not become active')
        if desired=='mirror': apply(rules)
        disabled=[{'output':n,'disabled':True} for n in dict.fromkeys(names+list(profiles)) if n not in active]
        if disabled: apply(disabled)
        for _ in range(50):
            now=monitors()
            if live_mode(now,primary)==desired and valid_layout(now,desired,primary,active): break
            time.sleep(.1)
        else: raise RuntimeError('Display mode verification failed')
        set_touch(cfg,primary in active and cfg.get('touchscreen_enabled',True))
    except Exception:
        try:
            apply(before)
            time.sleep(.25)
            set_touch(cfg,any(m['name']==primary and not m.get('disabled') for m in ms) and cfg.get('touchscreen_enabled',True))
        except Exception:
            pass  # Preserve the original failure; touchscreen stays safely disabled.
        raise
    config_path=ROOT/'layout.lua'
    temporary=ROOT/'layout.lua.tmp'
    temporary.write_text('-- Verified display mode; generated by monitor switcher.\n'+touch_code(cfg,False)+'\n'+rule_code(rules+disabled)+'\n'+touch_code(cfg,primary in active and cfg.get('touchscreen_enabled',True))+'\n')
    temporary.replace(config_path)
    save('state.json',{'mode':requested if arg=='restore' else desired})
    print(json.dumps({'mode':desired,'order':order,'label':LABELS[desired], 'note':note,'main':primary,'second':secondary or '', 'accent':cfg.get('accent','#CC6A18')}))
if __name__=='__main__':
    try: main()
    except Exception as e:
        print(json.dumps({'error':str(e)})); sys.exit(1)
