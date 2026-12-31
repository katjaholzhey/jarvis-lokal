"""Eine dauerhafte Verbindung zu cua-driver (MCP ueber stdio), mit Zeitlimit und Neustart bei Haengern und session_ended."""
import ctypes, json, os, queue, subprocess, threading, time


def ziehbilder():
    """Programme, deren Zieh-Vorgang laeuft: ihr Ziehbild ist ein Fenster auf Ebene 500. Selbst gefragt, weil cua list_windows nur Ebene 0 zeigt. Rund 20 ms."""
    cg, cf = (ctypes.CDLL(f"/System/Library/Frameworks/{n}.framework/{n}") for n in ("CoreGraphics", "CoreFoundation"))
    z = ctypes.c_void_p
    cg.CGWindowListCopyWindowInfo.restype = cf.CFArrayGetValueAtIndex.restype = cf.CFDictionaryGetValue.restype = z
    cf.CFArrayGetCount.argtypes = cf.CFRelease.argtypes = [z]; cf.CFArrayGetValueAtIndex.argtypes = [z, ctypes.c_long]
    cf.CFDictionaryGetValue.argtypes = [z, z]; cf.CFNumberGetValue.argtypes = [z, ctypes.c_int, z]
    def zahl(d, name):
        x = ctypes.c_int(); cf.CFNumberGetValue(cf.CFDictionaryGetValue(d, z.in_dll(cg, name)), 3, ctypes.byref(x)); return x.value   # 3 = SInt32
    alle = cg.CGWindowListCopyWindowInfo(1, 0)   # nur was auf dem Bildschirm ist
    if not alle: return set()
    try: return {zahl(d, "kCGWindowOwnerPID") for i in range(cf.CFArrayGetCount(alle)) if zahl(d := cf.CFArrayGetValueAtIndex(alle, i), "kCGWindowLayer") == 500}
    finally: cf.CFRelease(alle)


class Cua:
    def __init__(s):
        s.sperre = threading.Lock(); s.p = None; s.n = 0; s.neustarts = 0
        s._start()

    def _laeuft(s): return "is running" in subprocess.run(["cua-driver", "status"], capture_output=True, text=True, timeout=10).stdout

    def _start(s):
        if not s._laeuft():   # z. B. nach einem Neustart des Macs
            subprocess.run(["open", "-n", "-g", "--env", "CUA_DRIVER_KEY_GAP_MS=2", "-a", "CuaDriver", "--args", "serve"])   # Tastenabstand 2 statt 8 ms
            for _ in range(40):
                time.sleep(.25)
                if s._laeuft(): break
        s.p = subprocess.Popen(["cua-driver", "mcp", "--legacy-mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        s.q = queue.Queue(); s.sitzung = f"skydive-{os.getpid()}-{s.n}"   # je Verbindung ein eigenes Label: das alte gilt nach einem Abbruch noch als belegt

        def lies(p=s.p, q=s.q):
            for z in p.stdout: q.put(z)
            q.put(None)
        threading.Thread(target=lies, daemon=True).start()
        s._ruf("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "skydive-lokal", "version": "1"}}, 10)
        s.p.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n')

    def _ruf(s, methode, params, zeit):
        s.n += 1
        s.p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": s.n, "method": methode, "params": params}) + "\n")
        ende = time.time() + zeit
        while True:
            z = s.q.get(timeout=max(.01, ende - time.time()))
            if z is None: raise BrokenPipeError("cua-driver beendet")
            d = json.loads(z)
            if d.get("id") == s.n: return d.get("result") or d

    def ablage_stand(s):
        """Aenderungszaehler der Zwischenablage (ohne ihren Inhalt zu lesen)."""
        ctypes.CDLL("/System/Library/Frameworks/AppKit.framework/AppKit"); o = ctypes.CDLL("/usr/lib/libobjc.A.dylib")
        o.objc_getClass.restype = o.sel_registerName.restype = ctypes.c_void_p
        o.objc_getClass.argtypes = o.sel_registerName.argtypes = [ctypes.c_char_p]
        ruf = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(("objc_msgSend", o))
        return ruf(ruf(o.objc_getClass(b"NSPasteboard"), o.sel_registerName(b"generalPasteboard")), o.sel_registerName(b"changeCount"))

    def _ablage(s, js, ein=""):
        return subprocess.run(["osascript", "-l", "JavaScript", "-e", 'ObjC.import("AppKit");var p=$.NSPasteboard.generalPasteboard;' + js], input=ein, capture_output=True, text=True, timeout=10, check=True).stdout

    def ablage_sichern(s):
        """Ganze Zwischenablage (alle Eintraege und Formate), nur im Speicher; nie ausgeben oder speichern."""
        return s._ablage('var o=[],l=p.pasteboardItems.js||[];for(var i of l){var d={};for(var t of ObjC.deepUnwrap(i.types)){var x=i.dataForType(t);if(!x.isNil())d[t]=x.base64EncodedStringWithOptions(0).js}o.push(d)}JSON.stringify(o)')

    def ablage_herstellen(s, inhalt):
        s._ablage('var s=$.NSString.alloc.initWithDataEncoding($.NSFileHandle.fileHandleWithStandardInput.readDataToEndOfFile,4).js;p.clearContents;var a=$.NSMutableArray.alloc.init;'
                  'for(var d of JSON.parse(s)){var n=$.NSPasteboardItem.alloc.init;for(var k in d)n.setDataForType($.NSData.alloc.initWithBase64EncodedStringOptions(d[k],0),k);a.addObject(n)}if(a.count)p.writeObjects(a);""', inhalt)

    def __call__(s, werkzeug, zeit=20, **a):
        with s.sperre:
            for versuch in (1, 2):
                a["session"] = s.sitzung
                try: r = s._ruf("tools/call", {"name": werkzeug, "arguments": a}, zeit)
                except (queue.Empty, OSError, ValueError):   # Haenger oder Absturz: neu verbinden, Aktion NICHT wiederholen (koennte doppelt wirken)
                    s.neustarts += 1; s.p.kill(); s._start()
                    return {"isError": True, "structuredContent": {"code": "timeout"}}
                if versuch == 1 and ("session_ended" in json.dumps(r)[:600] or "is live on another connection" in json.dumps(r)[:600]):   # abgelehnt, also nichts passiert: neues Label, noch einmal
                    s.sitzung += "x"; continue
                return r


if __name__ == "__main__":
    t = time.time(); c = Cua(); print("start", round(time.time() - t, 2))
    t = time.time(); r = c("list_windows", on_screen_only=True); print("list_windows", round(time.time() - t, 3), len(r["structuredContent"]["windows"]), "Fenster")
