"""adb helpers for the app test: ui.py dump | shot NAME | tap TEXT | taps X Y | type TEXT | key CODE | back"""
import os, re, subprocess, sys, time
ADB = r'C:\Android\Sdk\platform-tools\adb.exe'
OUT = os.path.dirname(os.path.abspath(__file__))


def adb(*a, binary=False):
    r = subprocess.run([ADB, *a], capture_output=True)
    return r.stdout if binary else r.stdout.decode('utf-8', 'replace')


def nodes():
    adb('shell', 'uiautomator', 'dump', '/sdcard/u.xml')
    x = adb('shell', 'cat', '/sdcard/u.xml')
    res = []
    for m in re.finditer(r'<node [^>]*>', x):
        n = m.group(0)
        t = re.search(r' text="([^"]*)"', n).group(1)
        d = re.search(r'content-desc="([^"]*)"', n).group(1)
        b = list(map(int, re.findall(r'\d+', re.search(r'bounds="([^"]*)"', n).group(1))))
        cls = re.search(r'class="([^"]*)"', n).group(1).split('.')[-1]
        if t or d:
            res.append(((t or d), cls, b))
    return res


def main():
    cmd, *rest = sys.argv[1:]
    if cmd == 'dump':
        for t, c, b in nodes():
            print(f'{t[:70]!r} {c} {b}')
    elif cmd == 'shot':
        open(f'{OUT}/{rest[0]}.png', 'wb').write(adb('exec-out', 'screencap', '-p', binary=True))
    elif cmd == 'tap':
        want = rest[0]; idx = int(rest[1]) if len(rest) > 1 else 0
        hits = [b for t, c, b in nodes() if want.lower() in t.lower()]
        if not hits:
            print('NOT FOUND', want); sys.exit(1)
        b = hits[idx]; adb('shell', 'input', 'tap', str((b[0] + b[2]) // 2), str((b[1] + b[3]) // 2)); print('tapped', want, b)
    elif cmd == 'taps':
        adb('shell', 'input', 'tap', *rest)
    elif cmd == 'type':
        adb('shell', 'input', 'text', rest[0].replace(' ', '%s').replace('@', '\\@'))
    elif cmd == 'key':
        adb('shell', 'input', 'keyevent', rest[0])
    elif cmd == 'back':
        adb('shell', 'input', 'keyevent', '4')
    if len(rest) and cmd != 'shot' and os.environ.get('WAIT'):
        time.sleep(float(os.environ['WAIT']))


main()
