#!/usr/bin/env python3
import json, re, subprocess, sys

def run(*args):
    return subprocess.run(args, capture_output=True, text=True, timeout=10).stdout.strip()

def active_monitors():
    return [m for m in json.loads(run('hyprctl', '-j', 'monitors')) if m.get('name') != 'FALLBACK']

def pick(ms):
    for m in ms:
        if re.match(r'^(eDP|LVDS|DSI)-', m.get('name', '')):
            return m
    return ms[0] if ms else None

def apply(m, rate):
    mode = f"{m['width']}x{m['height']}@{rate}"
    pos = f"{int(m['x'])}x{int(m['y'])}"
    scale = m.get('scale') or 1
    code = "hl.monitor({output = '" + m['name'] + "', mode = '" + mode + "', position = '" + pos + "', scale = " + str(scale) + "})"
    subprocess.run(['hyprctl', 'repl', code], capture_output=True, text=True, timeout=10)

def main():
    ms = active_monitors()
    if not ms:
        print(json.dumps({'rate': None, 'error': 'no active monitor'}))
        return
    m = pick(ms)
    rate = int(round(m.get('refreshRate') or 0))
    if len(sys.argv) > 1 and sys.argv[1] == 'toggle':
        new_rate = 60 if rate > 119 else 180
        apply(m, new_rate)
        rate = new_rate
    print(json.dumps({'rate': rate}))

if __name__ == '__main__':
    main()