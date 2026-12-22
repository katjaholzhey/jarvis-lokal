// Jarvis: einfach reden (Dauerzuhoeren) oder Sprechtaste ⌃⌥Leertaste halten. Kurz tippen oder zweimal Esc stoppt.
// Die App ist Ohr und Mund, entschieden und geklickt wird im Kern (skydive.py --dienst).
import AppKit
import AVFoundation
import Carbon.HIToolbox
import CoreAudio
import Speech

let satzendeStille = 0.35   // Sekunden Stille, dann geht "text" an den Kern
let vorabStille = 0.2       // schon hier wird finalisiert und der Endstand als "teil" geschickt (Kern denkt vor)
let geraeuschDeckel = 1.5   // unveraenderter Teiltext trotz Laerm: dann ist der Satz auch zu Ende
let denkpause = 1.2         // statt satzendeStille, wenn er Inhalt diktiert oder der Satz in der Luft haengt
let diktierWoerter: Set = ["schreib", "schreibe", "tipp", "tippe", "notier", "notiere", "diktiere", "antworte"]
let offeneWoerter: Set = ["und", "oder", "dass", "weil", "aber", "wenn", "ob", "sondern", "in", "mit", "für", "von", "der", "die", "den", "dem", "eine", "einen", "einem"]
let tastenNachlauf = 0.25   // nach dem Loslassen: der Tap liefert rund 100 ms am Stueck, das letzte Wort fehlt sonst
let erkennungsWorte = ["Jarvis", "Finder", "Chrome", "Outlook", "Teams", "neuer Tab", "scroll runter", "Asana"] + ((try? String(contentsOfFile: NSHomeDirectory() + "/Library/Application Support/Jarvis/worte.txt", encoding: .utf8))?.split(whereSeparator: \.isNewline).map(String.init) ?? [])   // eigene Namen und Begriffe: eine Zeile je Wort

/// Bevorzugte Erkennung: DictationTranscriber auf dauerhaft offenem Strom, lokal, ohne eingeschaltetes Diktat.
/// Das Satzende bestimmt die App und schliesst dann mit finalize ab.
final class Diktat {
    private let analyzer: SpeechAnalyzer, format: AVAudioFormat, zulauf: AsyncStream<AnalyzerInput>.Continuation
    private var wandler: AVAudioConverter?, pos: CMTimeValue = 0, grenze: CMTimeValue = 0, schnitt = CMTime.zero, fest = ""
    private var wartend: [(bis: CMTime, danach: () -> Void)] = []

    init(melde: @escaping (String) -> Void, tot: @escaping (String) -> Void) async throws {
        let t = DictationTranscriber(locale: Locale(identifier: "de-DE"), contentHints: [.shortForm], transcriptionOptions: [.punctuation], reportingOptions: [.volatileResults, .frequentFinalization], attributeOptions: [])
        // Nichts nachladen: fehlt das Sprachpaket, bleibt es bei SFSpeechRecognizer.
        guard await AssetInventory.status(forModules: [t]) != .unsupported, let f = await SpeechAnalyzer.bestAvailableAudioFormat(compatibleWith: [t]) else { throw CocoaError(.featureUnsupported) }
        format = f; analyzer = SpeechAnalyzer(modules: [t])
        let kontext = AnalysisContext(); kontext.contextualStrings[.general] = erkennungsWorte
        try await analyzer.setContext(kontext)
        try await analyzer.prepareToAnalyze(in: f)
        let (strom, c) = AsyncStream<AnalyzerInput>.makeStream(); zulauf = c
        Task { @MainActor [weak self] in
            var grund = "strom zu Ende"
            do {
                for try await r in t.results {
                    guard let self else { return }
                    if istAlt(r.range.start.seconds, r.range.end.seconds, schnitt: self.schnitt.seconds) { continue }
                    let gesamt = fuege(self.fest, String(r.text.characters))
                    melde(gesamt)
                    if r.isFinal { self.fest = gesamt; self.erledige { r.range.end >= $0 } }
                }
            } catch { grund = "\((error as NSError).domain) \((error as NSError).code)" }
            if self != nil { tot(grund) }
        }
        try await analyzer.start(inputSequence: strom)
    }
    deinit { zulauf.finish() }
    /// Auf dem Hauptfaden: auf das Wunschformat umrechnen und einreihen.
    func futter(_ b: AVAudioPCMBuffer) {
        if wandler?.inputFormat != b.format { wandler = AVAudioConverter(from: b.format, to: format); wandler?.primeMethod = .none }
        let platz = AVAudioFrameCount(Double(b.frameLength) * format.sampleRate / b.format.sampleRate) + 32
        guard let wandler, let aus = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: platz) else { return }
        var gegeben = false
        wandler.convert(to: aus, error: nil) { _, stand in
            if gegeben { stand.pointee = .noDataNow; return nil }
            gegeben = true; stand.pointee = .haveData; return b
        }
        guard aus.frameLength > 0 else { return }
        pos += CMTimeValue(aus.frameLength); zulauf.yield(AnalyzerInput(buffer: aus))
    }
    private func erledige(_ welche: (CMTime) -> Bool) {
        let dran = wartend.filter { welche($0.bis) }
        wartend.removeAll { welche($0.bis) }
        dran.forEach { $0.danach() }
    }
    /// Alles bisher Gehoerte endgueltig machen; danach() genau einmal, sobald das Endergebnis da ist.
    /// Eigene Task (in der Zulaufschleife abgewartet, haengt es).
    func abschliessen(_ danach: @escaping () -> Void) {
        grenze = pos
        let cm = CMTime(value: grenze, timescale: CMTimeScale(format.sampleRate))
        var erledigt = false
        let einmal = { if !erledigt { erledigt = true; danach() } }
        wartend.append((cm, einmal))
        let dran = { [weak self] in self?.erledige { $0 == cm }; einmal() }
        Task {
            try? await analyzer.finalize(through: cm)
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.03, execute: dran)   // falls es kein neues Endergebnis gibt
        }
        DispatchQueue.main.asyncAfter(deadline: .now() + 1, execute: dran)          // nur Notbremse
    }
    /// Naechste Aeusserung: alles bis zur letzten Grenze verwerfen.
    func neu() { fest = ""; schnitt = CMTime(value: grenze, timescale: CMTimeScale(format.sampleRate)) }
}

/// Gehoert ein Ergebnis noch zur vorigen Aeusserung? finalize(through:) trifft den Schnitt nicht genau: das Endergebnis
/// reicht bis ~0,1 s darueber hinaus und kaeme sonst doppelt. (Beginnt es weit davor und reicht weit darueber, lieber behalten.)
func istAlt(_ von: Double, _ bis: Double, schnitt: Double) -> Bool { bis <= schnitt || (von < schnitt - 0.3 && bis < schnitt + 2) }

/// Endgueltigen Text und neues Stueck zusammensetzen, ohne Woerter zu verkleben.
func fuege(_ fest: String, _ teil: String) -> String {
    let t = teil.trimmingCharacters(in: .whitespacesAndNewlines)
    if fest.isEmpty || t.isEmpty { return fest + t }
    return fest + (t.first!.isPunctuation ? "" : " ") + t
}

/// Hebt leise Mikrofone an (hoechstens 4-fach, den Rest regelt Voice Processing) und merkt sich, wann es laut war.
/// Zeiten auf die Probe genau, nicht auf den Puffer (der Tap liefert bis zu 100 ms am Stueck). Nur Zahlen, kein Ton.
final class Pegel {
    var spitze: Float = 0, laut: Float = 0.02, puffer = 0, frames = 0
    var zuletztLaut = Date.distantPast, stand = Date.distantPast, beginn = Date.distantPast
    var still: Double { stand.timeIntervalSince(zuletztLaut) }   // Stille, die wirklich schon angekommen ist
    /// Gibt die Spitze vor der Anhebung zurueck.
    @discardableResult func hebe(_ k: UnsafeMutablePointer<Float>, _ n: Int, _ rate: Double, _ jetzt: Date) -> Float {
        var s: Float = 0
        for i in 0..<n { s = max(s, abs(k[i])) }
        puffer += 1; frames = n; stand = jetzt; spitze = max(spitze, s); laut = max(s, laut * pow(0.995, Float(Double(n) / rate / 0.021)), 0.002)
        let schwelle = max(0.008, laut * 0.2)
        if s > schwelle, let erst = (0..<n).first(where: { abs(k[$0]) > schwelle }), let letzt = (0..<n).reversed().first(where: { abs(k[$0]) > schwelle }) {
            let von = jetzt.addingTimeInterval(-Double(n - erst) / rate)
            if von.timeIntervalSince(zuletztLaut) > satzendeStille { beginn = von }
            zuletztLaut = jetzt.addingTimeInterval(-Double(n - 1 - letzt) / rate)
        }
        let g = min(4, max(1, 0.5 / laut))
        if g > 1.05 { for i in 0..<n { k[i] = max(-1, min(1, k[i] * g)) } }
        return s
    }
}

/// Wie viele 10-ms-Stuecke liegen ueber der Schwelle?
func lauteStuecke(_ k: UnsafePointer<Float>, _ n: Int, _ rate: Double, _ schwelle: Float) -> Int {
    let w = max(1, Int(rate / 100))
    return stride(from: 0, to: n, by: w).filter { a in (a..<min(a + w, n)).contains { abs(k[$0]) > schwelle } }.count
}

func woerter(_ t: String) -> Set<String> { Set(t.lowercased().split { !$0.isLetter && !$0.isNumber }.map(String.init)) }
func istStopp(_ t: String) -> Bool { ["stopp", "stop", "halt", "abbrechen", "aufhören"].contains(t.lowercased().trimmingCharacters(in: .whitespacesAndNewlines.union(.punctuationCharacters))) }
/// Zweite Sicherung neben der Echo-Unterdrueckung: besteht das Gehoerte ueberwiegend aus dem gerade Gesagten?
func istEcho(_ gehoert: String, _ gesagt: Set<String>) -> Bool {
    if istStopp(gehoert) { return false }
    let w = woerter(gehoert)
    return w.isEmpty || Double(w.intersection(gesagt).count) >= 0.6 * Double(w.count)
}
/// Wie viel Stille beendet diesen Satz?
func stilleFuer(_ t: String) -> Double {
    let w = t.lowercased().split { !$0.isLetter }.map(String.init)
    return w.prefix(3).contains(where: diktierWoerter.contains) || w.last.map(offeneWoerter.contains) == true ? denkpause : satzendeStille
}
/// PCM 16 bit mono (little endian) -> Float. Ein ungerades letztes Byte bleibt fuer den naechsten Block liegen.
func proben(_ rest: inout Data) -> [Float] {
    let n = rest.count / 2
    let f = rest.withUnsafeBytes { r in (0..<n).map { Float(Int16(littleEndian: r.loadUnaligned(fromByteOffset: $0 * 2, as: Int16.self))) / 32768 } }
    rest = Data(rest.dropFirst(n * 2))
    return f
}

/// Zweite Echo-Linie (ohne Voice Processing): was wurde gesagt, und wie laut kommt gerade etwas heraus?
struct Echo {
    var kopplung: Float = 0.3, gemessen: [Float] = []   // Eingangspegel / Ausgabepegel: Hoechstwert der letzten ~1,2 s Wiedergabe
    var worte: [String: Date] = [:], aus: [(von: Date, bis: Date, pegel: Float)] = [], ende = Date.distantPast
    mutating func sage(_ t: String) { for w in woerter(t) { worte[w] = .distantFuture } }
    mutating func fertig(_ jetzt: Date) {   // Wiedergabe zu Ende oder abgebrochen: Worte noch 8 s merken
        worte = worte.compactMapValues { $0 == .distantFuture ? jetzt.addingTimeInterval(8) : ($0 > jetzt ? $0 : nil) }
        aus = []; ende = jetzt
    }
    func gesagt(_ jetzt: Date) -> Set<String> { Set(worte.filter { $0.value > jetzt }.keys) }
    mutating func plane(_ proben: [Float], _ rate: Double, _ jetzt: Date) {   // wann klingt was, in 100-ms-Stuecken
        var t = max(jetzt, aus.last?.bis ?? jetzt)
        let w = max(1, Int(rate / 10))
        for a in stride(from: 0, to: proben.count, by: w) {
            let s = proben[a..<min(a + w, proben.count)], bis = t.addingTimeInterval(Double(s.count) / rate)
            aus.append((t, bis, s.reduce(0) { max($0, abs($1)) })); t = bis
        }
    }
    mutating func schiebe(_ dauer: Double) { aus = aus.map { ($0.von.addingTimeInterval(dauer), $0.bis.addingTimeInterval(dauer), $0.pegel) } }
    func ausgang(_ jetzt: Date) -> Float { aus.reduce(0) { $1.von <= jetzt.addingTimeInterval(0.05) && $1.bis >= jetzt.addingTimeInterval(-0.3) ? max($0, $1.pegel) : $0 } }
    func schwelle(_ jetzt: Date) -> Float { max(0.02, 1.8 * kopplung * ausgang(jetzt)) }
    /// Ohne Echo (Kopfhoerer) faellt die Schwelle nach ~1 s auf das Minimum, sonst ginge leises Dazwischenreden unter.
    mutating func lerne(_ verhaeltnis: Float) {
        gemessen = Array((gemessen + [verhaeltnis]).suffix(12))
        let m = gemessen.max()!
        kopplung = min(2, max(gemessen.count < 6 ? max(m, kopplung) : m, 0.01))
    }
}

/// Ist das waehrend/kurz nach der eigenen Wiedergabe Gehoerte Echo? klarLaut = Pegel deutlich ueber dem erwarteten Echo.
func echoVerdacht(_ t: String, gesagt: Set<String>, echofrei: Bool, klarLaut: Bool) -> Bool {
    if istStopp(t) { return !klarLaut && !echofrei && !woerter(t).isDisjoint(with: gesagt) }   // Stopp geht durch, ausser Jarvis sagte es selbst
    return istEcho(t, gesagt) || (!echofrei && !klarLaut)
}

enum Schritt: Equatable { case warte, vorab, liefere }
/// Zweistufiges Satzende. still = angekommene Stille, unveraendert = Sekunden seit dem letzten neuen Teiltext.
func satzSchritt(still: Double, unveraendert: Double, vorab: Bool, endstand: Bool, stopp: Bool, ende: Double = satzendeStille) -> Schritt {
    if still < vorabStille && unveraendert < geraeuschDeckel { return .warte }
    if !vorab { return .vorab }
    return endstand && (stopp || still >= ende || unveraendert >= geraeuschDeckel) ? .liefere : .warte
}

/// Eine Aeusserung, nur Zahlen.
final class Messung {
    let beginn: Date, ende: Date, weg: String, worte: Int
    var text: Date?, kern: Date?, aktion: Date?, pcm: Date?, ton: Date?, ergebnis: String?, gestoppt = false
    init(beginn: Date, ende: Date, weg: String, worte: Int) { self.beginn = beginn; self.ende = ende; self.weg = weg; self.worte = worte; text = Date() }
    func ms(_ d: Date?) -> Int { d.map { Int($0.timeIntervalSince(ende) * 1000) } ?? -1 }
    var zeile: String { "\(ISO8601DateFormatter().string(from: Date())) weg=\(weg) dauer=\(Int(max(0, ende.timeIntervalSince(beginn)) * 1000)) text=\(ms(text)) kern=\(ms(kern)) aktion=\(ms(aktion)) pcm=\(ms(pcm)) ton=\(ms(ton)) ergebnis=\(ergebnis ?? "offen") woerter=\(worte)" }
}
let zeitFelder = ["text", "kern", "aktion", "pcm", "ton"]
func median(_ a: [Int]) -> Int { a.isEmpty ? -1 : a.sorted()[a.count / 2] }
func werte(_ zeilen: [Substring], _ feld: String) -> [Int] {
    zeilen.compactMap { z in z.split(separator: " ").first { $0.hasPrefix(feld + "=") }.flatMap { Int($0.dropFirst(feld.count + 1)) } }.filter { $0 >= 0 }
}
func haengeAn(_ pfad: String, _ zeile: String) {
    var z = ((try? String(contentsOfFile: pfad, encoding: .utf8)) ?? "").split(separator: "\n").map(String.init)
    z.append(zeile)
    if z.count > 2000 { z.removeFirst(z.count - 1500) }
    try? (z.joined(separator: "\n") + "\n").write(toFile: pfad, atomically: true, encoding: .utf8)
}

/// Welche Programme nehmen gerade das Mikrofon auf? Entscheidung 22.12.2026: "immer zuhören" - deshalb keine Pause,
/// aber solange ein fremdes (Teams, Zoom) laeuft, wird kein Voice Processing versucht (-10875).
func mikroNutzer() -> [String] {
    var a = AudioObjectPropertyAddress(mSelector: kAudioHardwarePropertyProcessObjectList, mScope: kAudioObjectPropertyScopeGlobal, mElement: kAudioObjectPropertyElementMain), n: UInt32 = 0
    guard AudioObjectGetPropertyDataSize(AudioObjectID(kAudioObjectSystemObject), &a, 0, nil, &n) == noErr else { return [] }
    var l = [AudioObjectID](repeating: 0, count: Int(n) / 4)
    guard AudioObjectGetPropertyData(AudioObjectID(kAudioObjectSystemObject), &a, 0, nil, &n, &l) == noErr else { return [] }
    func wert(_ o: AudioObjectID, _ s: AudioObjectPropertySelector) -> UInt32 {
        var b = AudioObjectPropertyAddress(mSelector: s, mScope: kAudioObjectPropertyScopeGlobal, mElement: kAudioObjectPropertyElementMain), v: UInt32 = 0, g: UInt32 = 4
        return AudioObjectGetPropertyData(o, &b, 0, nil, &g, &v) == noErr ? v : 0
    }
    return l.filter { wert($0, kAudioProcessPropertyIsRunningInput) == 1 && wert($0, kAudioProcessPropertyPID) != UInt32(getpid()) }.map(name)
}
func name(_ o: AudioObjectID) -> String {
    var b = AudioObjectPropertyAddress(mSelector: kAudioProcessPropertyBundleID, mScope: kAudioObjectPropertyScopeGlobal, mElement: kAudioObjectPropertyElementMain), s: Unmanaged<CFString>?, g = UInt32(MemoryLayout<CFString?>.size)
    return AudioObjectGetPropertyData(o, &b, 0, nil, &g, &s) == noErr ? (s?.takeRetainedValue() as String? ?? "") : ""
}

final class App: NSObject, NSApplicationDelegate, URLSessionDataDelegate {
    var stumm = false   // Testmodus --kette: kein Mikrofon, keine Wiedergabe, Kern immer im Probemodus
    lazy var ordner = Bundle.main.object(forInfoDictionaryKey: "SkydiveOrdner") as? String ?? FileManager.default.currentDirectoryPath
    lazy var echt = !stumm && Bundle.main.object(forInfoDictionaryKey: "SkydiveEcht") as? Bool ?? false
    lazy var status = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
    let text = NSTextField(wrappingLabelWithString: "")
    lazy var tafel = NSPanel(contentRect: .init(x: 0, y: 0, width: 460, height: 92), styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
    var schalter = NSMenuItem(), rueckfrageSchalter = NSMenuItem(), weg: Timer?, escZeit = Date.distantPast
    var immer: Bool { get { stumm || UserDefaults.standard.object(forKey: "immer") as? Bool ?? true } set { if !stumm { UserDefaults.standard.set(newValue, forKey: "immer") } } }
    var rueckfrage: Bool { get { stumm || UserDefaults.standard.object(forKey: "rueckfrage") as? Bool ?? true } set { if !stumm { UserDefaults.standard.set(newValue, forKey: "rueckfrage") } } }
    /// Nur die echte App schreibt nach ~/Library/Logs; Testlaeufe in ihren eigenen Ordner.
    lazy var logOrdner: String = {
        if !stumm { return NSHomeDirectory() + "/Library/Logs" }
        let p = NSTemporaryDirectory() + "jarvispruef-\(getpid())"
        try? FileManager.default.createDirectory(atPath: p, withIntermediateDirectories: true)
        return p
    }()

    var sigterm: DispatchSourceSignal?, beende = false
    func applicationDidFinishLaunching(_ n: Notification) {
        if isatty(2) == 0 { freopen(logOrdner + "/jarvis-fehler.log", "a", stderr) }   // bei "open" ginge stderr sonst verloren
        signal(SIGTERM, SIG_IGN)   // Grund notieren, Kinder mitnehmen, dann wie gehabt sterben (launchd startet neu)
        sigterm = DispatchSource.makeSignalSource(signal: SIGTERM, queue: .main)
        sigterm?.setEventHandler { self.raeumeAuf("sigterm"); signal(SIGTERM, SIG_DFL); raise(SIGTERM) }
        sigterm?.resume()
        baueOberflaeche()
        motor.attach(spieler)
        starteKern(); starteStimme()
        NSWorkspace.shared.notificationCenter.addObserver(forName: NSWorkspace.didActivateApplicationNotification, object: nil, queue: .main) { _ in self.vorn() }
        taste()
        // Nur lesend; braucht die Freigabe Bedienungshilfen oder Eingabeueberwachung, sonst kommt nichts an.
        NSEvent.addGlobalMonitorForEvents(matching: .keyDown) { e in
            guard e.keyCode == UInt16(kVK_Escape), !e.isARepeat else { return }
            if Date().timeIntervalSince(self.escZeit) < 0.6 { self.stoppAlles() }
            self.escZeit = Date()
        }
        Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { _ in self.wache() }
        for (s, w) in [("com.apple.screenIsLocked", true), ("com.apple.screenIsUnlocked", false)] {
            DistributedNotificationCenter.default().addObserver(forName: .init(s), object: nil, queue: .main) { _ in self.gesperrt = w; self.wache() }
        }
        NotificationCenter.default.addObserver(forName: .AVAudioEngineConfigurationChange, object: nil, queue: .main) { n in   // Kopfhoerer an/ab: wache() startet neu
            guard n.object as? AVAudioEngine === self.motor, !self.motor.isRunning else { return }
            self.hoerAuf(); self.stoppSprache(); if self.aufnahme { self.hoch() }
        }
        AVCaptureDevice.requestAccess(for: .audio) { ok in
            if !ok { DispatchQueue.main.async { self.zeige("Mikrofon ist nicht erlaubt: Systemeinstellungen > Datenschutz > Mikrofon", 12) } }
            else { SFSpeechRecognizer.requestAuthorization { if $0 == .authorized { DispatchQueue.main.async { self.starteDiktat() } } } }
        }
    }
    func applicationWillTerminate(_ n: Notification) { raeumeAuf("beenden (Menue oder System)") }
    func raeumeAuf(_ grund: String) {
        beende = true
        fputs("\(Date()) ende: \(grund)\n", stderr)
        kern.terminationHandler = nil; try? rein.fileHandleForWriting.close(); kern.terminate()
        dienst?.terminationHandler = nil; dienst?.terminate()
    }

    // MARK: - Menue und Tafel
    func baueOberflaeche() {
        status.button?.title = "◎"
        let m = NSMenu()
        m.addItem(withTitle: echt ? "Jarvis (handelt wirklich)" : "Jarvis (nur Probe, klickt nicht)", action: nil, keyEquivalent: "")
        m.addItem(withTitle: "Einfach reden oder ⌃⌥Leertaste halten", action: nil, keyEquivalent: "")
        schalter = m.addItem(withTitle: "Immer zuhören", action: #selector(schalte), keyEquivalent: "")
        rueckfrageSchalter = m.addItem(withTitle: "Rückfrage vor Senden, Kaufen, Löschen", action: #selector(schalteRueckfrage), keyEquivalent: "")
        schalter.target = self; rueckfrageSchalter.target = self; rueckfrageSchalter.state = rueckfrage ? .on : .off
        m.addItem(withTitle: "Zeiten anzeigen", action: #selector(zeigeZeiten), keyEquivalent: "").target = self
        m.addItem(.separator())
        m.addItem(withTitle: "Beenden", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "")   // ohne Kuerzel: ein getipptes q bei offenem Menue hat Jarvis beendet
        status.menu = m
        tafel.level = .statusBar; tafel.isOpaque = false; tafel.backgroundColor = .clear; tafel.ignoresMouseEvents = true; tafel.hidesOnDeactivate = false
        tafel.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]
        let v = NSVisualEffectView(frame: .init(x: 0, y: 0, width: 460, height: 92))
        v.material = .hudWindow; v.state = .active; v.wantsLayer = true; v.layer?.cornerRadius = 16; v.layer?.masksToBounds = true
        text.frame = .init(x: 18, y: 10, width: 424, height: 72); text.font = .systemFont(ofSize: 15); text.maximumNumberOfLines = 4
        v.addSubview(text); tafel.contentView = v
    }
    func zeige(_ s: String, _ dauer: Double) {
        if stumm { return }
        text.stringValue = s
        if let f = NSScreen.main?.visibleFrame { tafel.setFrameOrigin(.init(x: f.midX - 230, y: f.minY + 40)) }
        tafel.orderFrontRegardless()
        weg?.invalidate(); weg = Timer.scheduledTimer(withTimeInterval: dauer, repeats: false) { _ in self.tafel.orderOut(nil) }
    }
    @objc func schalte() {
        immer.toggle(); if !immer { hoerAuf() }
        setzeFrei(immer); wache()
        zeige(immer ? "👂 Ich höre zu. Sprich einfach." : "Zuhören ist aus. ⌃⌥Leertaste geht weiter.", 4)
    }
    @objc func zeigeZeiten() {
        let z = ((try? String(contentsOfFile: zeitPfad, encoding: .utf8)) ?? "").split(separator: "\n").suffix(50)
        let t = zeitFelder.map { "\($0) \(median(werte(Array(z), $0)))" }.joined(separator: " · ")
        zeige(z.isEmpty ? "Noch keine Zeiten." : "Median ab Sprechende, ms (letzte \(z.count)):\n\(t)", 8)
    }
    @objc func schalteRueckfrage() {
        rueckfrage.toggle(); rueckfrageSchalter.state = rueckfrage ? .on : .off
        sende("rueckfrage " + (rueckfrage ? "an" : "aus"))
    }
    func stoppAlles() { sende("stopp"); stoppSprache(); zeige("⏹ gestoppt", 1.5) }

    // MARK: - Kern
    var kern = Process(), rein = Pipe(), puffer = Data(), kernFrei: Bool?, msGesamt = 0
    var kernStart = Date(), kernVersuche = 0, kernNeustarts = 0, schreibfehler = 0, fremdzeilen = 0, verworfeneSaetze = 0, kernBereit = false
    func umgebung() -> [String: String] {
        var e = ProcessInfo.processInfo.environment
        e["PATH"] = NSHomeDirectory() + "/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin"; e["PYTHONUNBUFFERED"] = "1"
        return e
    }
    func python(_ argumente: [String], _ e: [String: String]) -> Process {
        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/usr/bin/env"); p.currentDirectoryURL = URL(fileURLWithPath: ordner)
        p.arguments = ["python3"] + argumente; p.environment = e
        return p
    }
    func starteKern() {
        kern = python(["skydive.py", "--dienst"] + (echt ? ["--echt"] : []), umgebung())
        rein = Pipe(); puffer = Data(); kernFrei = nil
        let raus = Pipe()
        kern.standardInput = rein; kern.standardOutput = raus   // stderr erbt das Protokoll der App
        raus.fileHandleForReading.readabilityHandler = { h in
            let d = h.availableData
            if d.isEmpty { h.readabilityHandler = nil; return }
            DispatchQueue.main.async { self.lies(d) }
        }
        kern.terminationHandler = { _ in DispatchQueue.main.async { self.kernWeg() } }
        kernStart = Date(); kernBereit = false
        do { try kern.run() } catch { fehler = "kern \((error as NSError).code)"; kernWeg(); return }
        vorn(); sende("rueckfrage " + (rueckfrage ? "an" : "aus")); setzeFrei(immer)
    }
    func kernWeg() {   // unbegrenzt neu starten, mit Backoff bis 60 s
        guard !beende else { return }
        if Date().timeIntervalSince(kernStart) > 60 { kernVersuche = 0 }
        let warte = min(60, 0.5 * pow(2, Double(kernVersuche))); kernVersuche += 1; kernNeustarts += 1
        zeige("Der Kern ist beendet, ich starte ihn neu.", 4)
        DispatchQueue.main.asyncAfter(deadline: .now() + warte) { self.starteKern() }
    }
    func lies(_ d: Data) {
        puffer.append(d)
        while let i = puffer.firstIndex(of: 10) {
            let zeile = Data(puffer[puffer.startIndex..<i])
            puffer.removeSubrange(puffer.startIndex...i)
            guard let j = (try? JSONSerialization.jsonObject(with: zeile)) as? [String: Any] else { fremdzeilen += 1; continue }   // nie den Inhalt protokollieren
            if j["sag"] != nil || j["status"] != nil || j["aktion"] != nil || j["ignoriert"] != nil || j["frage"] != nil { marke(\.kern) }
            if j["aktion"] != nil || j["sag"] != nil { marke(\.aktion) }
            if let s = j["sag"] as? String { zeige(s, 6); sprich(s) }
            else if let s = j["frage"] as? String { zeige("❓ " + s, 30); sprich(s) }
            else if let s = (j["status"] ?? j["aktion"]) as? String {
                if s == "bereit" { kernBereit = true }
                if s == "gestoppt" { messungen.first { $0.ergebnis == nil }?.gestoppt = true }
                zeige(s, 4)
            } else if j["fertig"] != nil || j["ignoriert"] != nil {
                msGesamt = (j["ms_gesamt"] as? NSNumber)?.intValue ?? msGesamt
                let m = j["ignoriert"] != nil ? messungen.last { $0.ergebnis == nil } : messungen.first { $0.ergebnis == nil }
                m?.ergebnis = j["ignoriert"] != nil ? "ignoriert" : (m?.gestoppt == true ? "abgebrochen" : "fertig")
                schreibeFertige()
                if immer && !tastenlauf { setzeFrei(true) }   // erst jetzt: trifft den Sprechtasten-Befehl nicht mehr
            }
        }
    }
    func vorn() {   // im Testmodus die eigene (fensterlose) PID: der Kern liest dann keine fremden Fenster
        if stumm { sende("vorn \(getpid())") }
        else if let a = NSWorkspace.shared.frontmostApplication { sende("vorn \(a.processIdentifier)") }
    }
    func sende(_ s: String) {
        mitschnitt?(s)
        if kern.isRunning {
            do { try rein.fileHandleForWriting.write(contentsOf: Data((s.replacingOccurrences(of: "\n", with: " ") + "\n").utf8)); return }
            catch { schreibfehler += 1 }   // Kern gerade gestorben (SIGPIPE ist ignoriert), terminationHandler startet neu
        }
        // Ein Befehl darf nicht stumm verschwinden. Nachreichen waere riskanter: das Fenster kann inzwischen ein anderes sein.
        guard s.hasPrefix("text ") else { return }
        verworfeneSaetze += 1; messungen.last?.ergebnis = "verworfen"
        zeige("Der Kern startet gerade neu. Bitte sag es gleich noch einmal.", 6)
    }

    // MARK: - Zeitprotokoll (nur Zahlen)
    var messungen: [Messung] = [], gemessen: ((Messung) -> Void)?, mitschnitt: ((String) -> Void)?   // nur Testmodus
    lazy var zeitPfad = logOrdner + "/jarvis-zeiten.log"
    func neueMessung() {
        let jetzt = Date(), e = jetzt.timeIntervalSince(pegel.zuletztLaut) < 10 ? pegel.zuletztLaut : jetzt
        messungen.append(Messung(beginn: pegel.beginn, ende: e, weg: diktat != nil ? "diktat" : "sf", worte: woerter(stand).count))
        if messungen.count > 3 { messungen[0].ergebnis = messungen[0].ergebnis ?? "abgebrochen"; schreibe(messungen.removeFirst()) }
    }
    func marke(_ k: ReferenceWritableKeyPath<Messung, Date?>) {
        guard let m = messungen.last else { return }
        if m[keyPath: k] == nil { m[keyPath: k] = Date() }
    }
    func schreibe(_ m: Messung) { haengeAn(zeitPfad, m.zeile); gemessen?(m) }
    func schreibeFertige() {   // nach "fertig" noch auf den ersten Ton warten, solange gesprochen wird
        for m in messungen where m.ergebnis != nil && (m.ton != nil || !spricht) { messungen.removeAll { $0 === m }; schreibe(m) }
    }
    func setzeFrei(_ an: Bool) { if kernFrei != an { kernFrei = an; sende(an ? "frei an" : "frei aus") } }

    // MARK: - Audio: eine Engine fuer Mikrofon und Wiedergabe (noetig fuer die Echo-Unterdrueckung)
    lazy var motor = AVAudioEngine()
    lazy var spieler = AVAudioPlayerNode()
    var davor: [AVAudioPCMBuffer] = [], lernwerte: [(Float, Float)] = []
    var echofrei = false, pegel = Pegel(), vpVersuch = Date.distantPast, vpWarte = 30.0
    var eingangDa = false, erwartetSeit: Date?, neuaufbau = Date.distantPast, tonNeustarts = 0
    var startScheitert = false   // nur Selbsttest
    /// Nur Apple-Dienste (z. B. Siri) duerfen nebenher das Mikrofon halten.
    var mikroFrei: Bool { mikroNutzer().allSatisfy { $0.hasPrefix("com.apple.") } }
    func motorAn() -> Bool {
        if stumm { return !startScheitert }
        if motor.isRunning { return true }
        // Voice Processing nur bei gestoppter Engine, nicht waehrend Jarvis spricht und nicht, solange Teams/Zoom das Mikrofon halten.
        if !echofrei && !spricht && Date().timeIntervalSince(neuaufbau) > vpWarte && AVCaptureDevice.authorizationStatus(for: .audio) == .authorized && mikroFrei {
            vpVersuch = Date(); eingangDa = true
            do {
                motor.disconnectNodeOutput(spieler)
                try motor.inputNode.setVoiceProcessingEnabled(true)
                motor.inputNode.voiceProcessingOtherAudioDuckingConfiguration = .init(enableAdvancedDucking: false, duckingLevel: .min)
                echofrei = true
            } catch { fehler = "vp \((error as NSError).code)"; vpWarte = min(600, vpWarte * 2) }   // sonst alle 30 s ~1 s taub
        }
        _ = motor.mainMixerNode
        if eingangDa { _ = motor.inputNode }
        motor.prepare()
        do { try motor.start(); if echofrei { vpWarte = 30 }; return true } catch { fehler = "motor \((error as NSError).code)" }
        guard echofrei, (try? motor.inputNode.setVoiceProcessingEnabled(false)) != nil else { return false }
        echofrei = false; vpWarte = min(600, vpWarte * 2); motor.disconnectNodeOutput(spieler); motor.prepare()   // ohne weiter; Wort- und Pegelvergleich bleiben
        return (try? motor.start()) != nil
    }
    func motorAus() { if !stumm && !lauscht && !aufnahme && !spricht { motor.stop() } }
    func zapfe() -> Bool {
        erwartetSeit = erwartetSeit ?? Date()
        if stumm { return !startScheitert }
        // Der Eingang muss VOR dem Start in der Engine sein. Eine nur zur Ausgabe gestartete Engine (ohne Voice Processing
        // fasste bisher nichts den Eingang vorher an) liefert an den spaeter gesetzten Tap nichts.
        if !eingangDa { motor.stop(); eingangDa = true }
        guard motorAn() else { return false }
        let ein = motor.inputNode
        guard ein.outputFormat(forBus: 0).sampleRate > 0 else { return false }
        ein.removeTap(onBus: 0)
        ein.installTap(onBus: 0, bufferSize: 1024, format: nil) { [weak self] b, _ in
            // Mit Voice Processing kann der Eingang mehrkanalig sein: nur Kanal 0. Alles Weitere auf dem Hauptfaden (kein Wettlauf um diktat/anfrage).
            guard let quelle = b.floatChannelData, let f = AVAudioFormat(standardFormatWithSampleRate: b.format.sampleRate, channels: 1),
                  let mono = AVAudioPCMBuffer(pcmFormat: f, frameCapacity: b.frameLength), let ziel = mono.floatChannelData else { return }
            mono.frameLength = b.frameLength
            ziel[0].update(from: quelle[0], count: Int(b.frameLength))
            DispatchQueue.main.async { self?.hoert(mono) }
        }
        return true
    }
    func zapfEnde() { erwartetSeit = nil; if !stumm && eingangDa { motor.inputNode.removeTap(onBus: 0) } }
    /// Sicherung: wird zugehoert, muessen Tap-Stuecke ankommen. 2 s nichts (auch: Engine startet nicht) = alles neu.
    func tonWache(_ jetzt: Date = Date()) {
        if let seit = erwartetSeit, jetzt.timeIntervalSince(max(seit, pegel.stand)) > 2 { neuerMotor() }
    }
    /// Neue Engine ohne Voice Processing (das fruehestens nach vpWarte wieder versucht wird).
    func neuerMotor() {
        tonNeustarts += 1; fehler = "kein ton"
        stoppSprache()
        if !stumm {
            zapfEnde(); motor.stop()
            motor = AVAudioEngine(); spieler = AVAudioPlayerNode(); motor.attach(spieler); eingangDa = false
        }
        echofrei = false; erwartetSeit = nil; neuaufbau = Date(); vpVersuch = neuaufbau; vpWarte = min(600, vpWarte * 2)
        if lauscht || aufnahme { _ = zapfe() }
    }
    /// Ein Stueck Ton vom Mikrofon (oder im Testmodus aus der Datei).
    func hoert(_ b: AVAudioPCMBuffer) {
        guard lauscht || aufnahme, let k = b.floatChannelData?[0] else { return }
        let n = Int(b.frameLength), rate = b.format.sampleRate, jetzt = Date()
        let spielt = spricht && pausiert == nil && echo.ausgang(jetzt) > 0
        let ausgang = spielt ? echo.ausgang(jetzt) : 0
        let klar = lauteStuecke(k, n, rate, echofrei ? 0.04 : echo.schwelle(jetzt)) >= 3
        let ueberhaupt = lauteStuecke(k, n, rate, echofrei ? 0.03 : 0.02) >= 3   // waehrend der Pause: ohne Wiedergabe ist alles Laute von aussen
        let roh = pegel.hebe(k, n, rate, jetzt)
        // Solange etwas laeuft, heisst "laut" nur: sofort anhalten. Als "Nutzer redet" zaehlt erst, was danach noch laut ist (dann ist das Echo weg).
        let nachPause = pausiert.map { jetzt.timeIntervalSince($0) } ?? 0
        if pausiert != nil && nachPause > 0.25 && ueberhaupt {
            klarLaut = true
            if nachPause < 4 { planeWeiter() }   // er redet noch: nicht dazwischen weiterreden (hoechstens ~5 s)
        } else if klar && pausiert == nil && (spricht || jetzt.timeIntervalSince(echo.ende) < 1.5) {
            if spielt && !gemeint && lauscht && !tastenlauf {
                pausiere(roh / ausgang)          // sofort still, Pegel danach und Erkennung entscheiden
                pegel.laut = max(roh, 0.02)      // Satzende an seiner Stimme messen, nicht an frueher Lautem (leise Saetze wurden gekappt)
                if !echofrei { schneide(); davor.forEach { diktat?.futter($0) } }   // Echo abschneiden, sonst geht sein Satz darin unter; die 300 ms davor behalten den Satzanfang
            } else if !spielt { klarLaut = true }
            lernwerte = []
        } else if !echofrei {   // erst 300 ms spaeter lernen: klingt es dann nach dem Nutzer, war das schon sein Anlaut
            lernwerte.append((roh, ausgang))
            if lernwerte.count > 3 { let (e, a) = lernwerte.removeFirst(); if a > 0.05 { echo.lerne(e / a) } }
        }
        davor = Array((davor + [b]).suffix(3))
        if let q = anfrage { q.append(b) } else { diktat?.futter(b) }
        if lauscht { pruefeEnde() }
    }

    // MARK: - Zuhoeren: nur lokale Erkennung, keine Aufnahme auf der Platte
    // Bevorzugt Diktat (oben); SFSpeechRecognizer ist der Rueckfall, wenn dessen Start scheitert oder der Strom abreisst.
    var diktat: Diktat?, letzterText = Date.distantPast
    var klar: Bool { diktat != nil || hoerer?.supportsOnDeviceRecognition == true }
    var neuesDiktat: Diktat?, diktatNr = 0, diktatLaedt = false, diktatSeit = Date(), diktatWarte = 5.0
    func starteDiktat() {
        guard diktat == nil, neuesDiktat == nil, !diktatLaedt else { return }
        diktatLaedt = true; diktatNr += 1
        let g = diktatNr
        Task { @MainActor in
            do {
                let d = try await Diktat(
                    melde: { t in if g == self.diktatNr && self.diktat != nil && (self.lauscht || self.tastenlauf) { self.gehoert(t, false, self.nr) } },
                    tot: { grund in if g == self.diktatNr { self.diktatTot(grund) } })
                self.diktatLaedt = false; self.neuesDiktat = d; self.uebernimm()
            } catch { self.diktatLaedt = false; self.diktatTot("start \((error as NSError).code)") }
        }
    }
    func uebernimm() {   // nie mitten im Satz von SFSpeechRecognizer umschalten
        guard let d = neuesDiktat, !gemeint, !tastenlauf else { return }
        neuesDiktat = nil; hoerAuf(); aufgabe?.cancel(); anfrage = nil; diktatAus = false; diktat = d; diktatSeit = Date()   // wache() hoert damit neu zu
    }
    /// Strom abgerissen: SFSpeechRecognizer ueberbrueckt, Diktat wird mit Backoff (hoechstens alle 5 s) neu gebaut.
    func diktatTot(_ grund: String) {
        fehler = "diktat beendet: \(grund)"
        if diktat != nil { hoerAuf() }   // ein fehlgeschlagener Neuaufbau unterbricht SFSpeechRecognizer nicht
        diktat = nil; neuesDiktat = nil
        if Date().timeIntervalSince(diktatSeit) > 60 { diktatWarte = 5 }
        DispatchQueue.main.asyncAfter(deadline: .now() + diktatWarte) { self.starteDiktat() }
        diktatWarte = min(60, diktatWarte * 2); diktatSeit = Date()
    }
    let hoerer = SFSpeechRecognizer(locale: Locale(identifier: "de-DE"))
    var anfrage: SFSpeechAudioBufferRecognitionRequest?, aufgabe: SFSpeechRecognitionTask?, stand = "", nr = 0, runde = Date()
    var lauscht = false, gemeint = false, gesperrt = false, diktatAus = false, zustand = "", teile = 0, saetze = 0, fehler = "-"
    var nachlauf: DispatchWorkItem?
    var tastenlauf = false, aufnahme = false, seit = Date()   // Sprechtaste: aufnahme = gehalten, tastenlauf = bis der Satz raus ist
    var vorab = false, endstand = false, vorabNr = 0, verworfen = false, klarLaut = false, nachgehakt: Date?

    func wache() {   // jede Sekunde: darf und soll ich zuhoeren?
        let frei = SFSpeechRecognizer.authorizationStatus() == .authorized && AVCaptureDevice.authorizationStatus(for: .audio) == .authorized
        let soll = immer && frei && !gesperrt, nutzer = mikroNutzer()
        uebernimm()
        if tastenlauf {}   // nicht dazwischenfunken, sonst geht der Satz der Sprechtaste verloren
        else if soll && !lauscht { hoerZu() }
        else if !soll && lauscht { hoerAuf() }
        else if lauscht && !gemeint && diktat == nil && Date().timeIntervalSince(runde) > 45 { neueRunde() }
        // Voice Processing erneut versuchen: kein fremdes Mikrofon, niemand spricht. hoerAuf() stoppt die Engine, motorAn() schaltet um.
        else if lauscht && !echofrei && !gemeint && !spricht && pegel.still > 3 && Date().timeIntervalSince(vpVersuch) > vpWarte && nutzer.allSatisfy({ $0.hasPrefix("com.apple.") }) { hoerAuf() }
        if !soll && !lauscht && !aufnahme { erwartetSeit = nil }
        tonWache()
        let meldung = fehler == "-" && (soll || aufnahme) && Date().timeIntervalSince(pegel.stand) > 2 ? "kein ton" : fehler
        let z = !frei || diktatAus ? "◎!" : lauscht ? "◉" : "◎"
        if z != zustand { zustand = z; if !stumm { status.button?.title = z } }
        schalter.state = immer ? .on : .off
        // Nur Zahlen und Zustaende, nie Gesprochenes.
        try? "\(Date()) mikrofon=\(AVCaptureDevice.authorizationStatus(for: .audio).rawValue) sprache=\(SFSpeechRecognizer.authorizationStatus().rawValue) diktat=\(diktat != nil) lauscht=\(lauscht) echofrei=\(echofrei) spricht=\(spricht) esc_erlaubt=\(AXIsProcessTrusted()) spitze=\(pegel.spitze) puffer=\(pegel.puffer) tap_frames=\(pegel.frames) teiltexte=\(teile) saetze=\(saetze) mikro_nutzer=\(nutzer.joined(separator: ",")) echo_kopplung=\(echo.kopplung) kern_neustarts=\(kernNeustarts) dienst_neustarts=\(dienstNeustarts) schreibfehler=\(schreibfehler) verworfene_saetze=\(verworfeneSaetze) fremdzeilen=\(fremdzeilen) ms_gesamt=\(msGesamt) ton_neustarts=\(tonNeustarts) fehler=\(meldung)\n"
            .write(toFile: logOrdner + "/jarvis-zustand.txt", atomically: true, encoding: .utf8)
        pegel.spitze *= 0.8
    }
    func hoerZu() {
        guard klar, diktat != nil || hoerer?.isAvailable == true, zapfe() else { return }
        lauscht = true; neueRunde()
    }
    func hoerAuf() {
        guard lauscht else { return }
        lauscht = false; nr += 1; zapfEnde(); aufgabe?.cancel(); anfrage = nil
        diktat?.abschliessen {}   // Angefangenes verwerfen, sonst kommt es in der naechsten Runde wieder
        motorAus()
    }
    /// Bisher Gehoertes wegwerfen und ab hier neu erkennen.
    func schneide() { diktat?.abschliessen {}; neueRunde() }
    /// Neue Erkennung fuer die naechste Aeusserung (Dauerzuhoeren oder Sprechtaste).
    func neueRunde() {
        aufgabe?.cancel(); nr += 1; gemeint = false; vorab = false; verworfen = false; klarLaut = false; stand = ""; runde = Date(); anfrage = nil
        if let diktat { diktat.neu(); return }
        guard !stumm, let h = hoerer else { return }
        let n = nr, q = SFSpeechAudioBufferRecognitionRequest()
        q.requiresOnDeviceRecognition = true; q.shouldReportPartialResults = true
        q.contextualStrings = erkennungsWorte
        anfrage = q
        aufgabe = h.recognitionTask(with: q) { e, x in DispatchQueue.main.async {
            guard n == self.nr else { return }
            if let e { self.gehoert(e.bestTranscription.formattedString, e.isFinal, n) }
            else if let x = x as NSError? { self.erkennungsfehler(x, n) }
        } }
    }
    func gehoert(_ t: String, _ endgueltig: Bool, _ n: Int) {
        if tastenlauf {
            if !t.isEmpty && t != stand { stand = t; teile += 1; sende("teil " + t); if aufnahme { zeige("🎙 " + t, 60) } }
            if endgueltig && !aufnahme { fertig(n) }
            return
        }
        guard lauscht, !t.isEmpty, t != stand else { return }
        stand = t; teile += 1; letzterText = Date()
        if vorab && endstand { return }   // nur noch Satzzeichen/Schreibweise, geht mit "text" hinaus
        if diktatAus { diktatAus = false; zeige("👂 Diktat ist an. Sprich einfach.", 6) }
        // Waehrend und kurz nach der eigenen Wiedergabe zaehlt nur, was klar kein Echo ist.
        let jetzt = Date(), nah = spricht || (jetzt.timeIntervalSince(echo.ende) < (echofrei ? 0.6 : 1.5) && pegel.beginn < echo.ende.addingTimeInterval(0.5))
        if !gemeint && nah && echoVerdacht(t, gesagt: echo.gesagt(jetzt), echofrei: echofrei, klarLaut: klarLaut) { verworfen = true; return }   // eine Pause laeuft nach 1,2 s von selbst weiter
        verworfen = false
        stoppSprache()   // Dazwischenreden; "stopp" geht nur bei einem Stoppwort an den Kern
        if !gemeint { gemeint = true; saetze += 1; setzeFrei(true); sende("start") }
        sende("teil " + t); zeige("🎙 " + t, 8)
    }
    /// Satzende, getrieben von jedem ankommenden Tonstueck: keine Timer, kein Nachfragen.
    func pruefeEnde() {
        let jetzt = Date()
        if verworfen {   // Echo ausklingen lassen, dann verwerfen
            if pegel.still > 0.8 { verworfen = false; let n = nr; if let d = diktat { d.abschliessen { if n == self.nr && self.lauscht { self.neueRunde() } } } else { neueRunde() } }
            return
        }
        // Ein kurzes "Stopp" ueber der Wiedergabe liefert die Erkennung sonst erst Sekunden spaeter.
        if let p = pausiert, p != nachgehakt, !gemeint, pegel.still > vorabStille { nachgehakt = p; diktat?.abschliessen {} }
        guard gemeint else { return }
        if vorab && pegel.still < vorabStille && jetzt.timeIntervalSince(letzterText) < geraeuschDeckel { vorab = false }   // er redet weiter
        switch satzSchritt(still: pegel.still, unveraendert: jetzt.timeIntervalSince(letzterText), vorab: vorab, endstand: endstand, stopp: istStopp(stand), ende: stilleFuer(stand)) {
        case .warte: break
        case .vorab:
            vorab = true; vorabNr += 1; endstand = diktat == nil
            let n = nr, v = vorabNr
            diktat?.abschliessen {
                guard n == self.nr, v == self.vorabNr, self.vorab, self.lauscht else { return }
                self.endstand = true; self.sende("teil " + self.stand); self.pruefeEnde()
            }
        case .liefere: liefere()
        }
    }
    func liefere() {
        neueMessung()
        if istStopp(stand) { messungen.last?.ergebnis = "abgebrochen"; stoppAlles() } else { sende("text " + stand) }
        schreibeFertige()
        neueRunde()
    }
    func erkennungsfehler(_ x: NSError, _ n: Int) {
        fehler = "\(x.domain) \(x.code)"
        if x.code == 201 && x.domain == "kLSRErrorDomain" && !diktatAus {
            diktatAus = true
            zeige("Diktat ist ausgeschaltet. Bitte einschalten: Systemeinstellungen > Tastatur > Diktat. Danach höre ich von selbst zu.", 20)
        }
        guard lauscht else { return }
        DispatchQueue.main.asyncAfter(deadline: .now() + (diktatAus ? 3 : 0.5)) { if n == self.nr && self.lauscht { self.neueRunde() } }
    }

    // MARK: - Sprechtaste
    func runter() {
        if nachlauf != nil { schluss() }   // gleich wieder gedrueckt: vorige Aufnahme sofort abschliessen
        if aufnahme { return }
        if tastenlauf { fertig(nr) }   // vorigen Satz nicht verlieren
        stoppSprache(); hoerAuf()
        setzeFrei(false); sende("start")
        guard SFSpeechRecognizer.authorizationStatus() == .authorized, klar else { zeige("Spracherkennung ist nicht erlaubt oder nicht lokal verfügbar", 6); return }
        tastenlauf = true; aufnahme = true; seit = Date(); neueRunde()
        if zapfe() { zeige("🎙 Ich höre …", 60) } else { tastenlauf = false; aufnahme = false; zeige("Mikrofon nimmt nicht auf", 6) }
    }
    func hoch() {
        guard aufnahme, nachlauf == nil else { return }
        if Date().timeIntervalSince(seit) < 0.35 { aufnahme = false; zapfEnde(); motorAus(); nr += 1; aufgabe?.cancel(); tastenlauf = false; stoppAlles(); return }
        let w = DispatchWorkItem { self.schluss() }
        nachlauf = w; DispatchQueue.main.asyncAfter(deadline: .now() + tastenNachlauf, execute: w)
    }
    func schluss() {
        nachlauf?.cancel(); nachlauf = nil
        guard aufnahme else { return }
        aufnahme = false; zapfEnde(); motorAus()
        zeige(stand.isEmpty ? "…" : "🎙 " + stand, 20)
        let n = nr
        if let diktat { diktat.abschliessen { self.fertig(n) }; return }
        anfrage?.endAudio()
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.35) { self.fertig(n) }
    }
    func fertig(_ n: Int) {   // genau einmal je Aufnahme
        guard tastenlauf, !aufnahme, n == nr else { return }
        nr += 1; tastenlauf = false; aufgabe?.finish()
        if stand.isEmpty { zeige("Nichts verstanden", 2) }
        else if istStopp(stand) { stoppAlles() }
        else { saetze += 1; neueMessung(); sende("text " + stand) }
    }
    func taste() {
        var arten = [EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed)), EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyReleased))]
        InstallEventHandler(GetApplicationEventTarget(), { _, e, p in
            let a = Unmanaged<App>.fromOpaque(p!).takeUnretainedValue()
            if GetEventKind(e) == UInt32(kEventHotKeyPressed) { a.runter() } else { a.hoch() }
            return noErr
        }, 2, &arten, Unmanaged.passUnretained(self).toOpaque(), nil)
        var ref: EventHotKeyRef?
        if RegisterEventHotKey(UInt32(kVK_Space), UInt32(controlKey | optionKey), EventHotKeyID(signature: 0x534B5944, id: 1), GetApplicationEventTarget(), 0, &ref) != noErr { zeige("⌃⌥Leertaste ist schon belegt", 10) }
    }

    // MARK: - Stimme: lokaler Dienst (stimme/dienst.py), Rueckfall auf die macOS-Stimme
    var dienst: Process?
    lazy var port = ProcessInfo.processInfo.environment["SKYDIVE_TTS_PORT"].flatMap { Int($0) } ?? (try? String(contentsOfFile: ordner + "/stimme/port.txt", encoding: .utf8)).flatMap { Int($0.trimmingCharacters(in: .whitespacesAndNewlines)) } ?? 8012
    lazy var netz = URLSession(configuration: .ephemeral, delegate: self, delegateQueue: .main)
    var schlange: [String] = [], laufend: URLSessionDataTask?, satz = "", ton: AVAudioFormat?, rest = Data(), kamTon = false
    var spricht = false, offen = 0, runden = 0, synthOffen = 0, echo = Echo()
    var pausiert: Date?, pauseNr = 0, pauseR: Float = 0, pausen = 0, gestopptUm: Date?, pausiertUm: Date?
    var stummTon: [Float] = [], stummRate = 24000.0, stummBytes = 0
    var dienstStart = Date(), dienstVersuche = 0, dienstNeustarts = 0
    var stimme = AVSpeechSynthesizer()
    lazy var wahl = AVSpeechSynthesisVoice.speechVoices().filter { $0.language == "de-DE" }.max { ($0.quality.rawValue, $0.name == "Anna" ? 1 : 0) < ($1.quality.rawValue, $1.name == "Anna" ? 1 : 0) }

    func starteStimme() {
        guard dienst?.isRunning != true, FileManager.default.fileExists(atPath: ordner + "/stimme/dienst.py") else { return }
        URLSession.shared.dataTask(with: URL(string: "http://127.0.0.1:\(port)/bereit")!) { _, antwort, _ in DispatchQueue.main.async {
            guard (antwort as? HTTPURLResponse)?.statusCode != 200, self.dienst?.isRunning != true else { return }
            var e = self.umgebung(); e["SKYDIVE_TTS_PORT"] = String(self.port)
            let p = self.python(["stimme/dienst.py"], e)
            p.terminationHandler = { _ in DispatchQueue.main.async {   // unbegrenzt neu starten, mit Backoff
                guard !self.beende else { return }
                if Date().timeIntervalSince(self.dienstStart) > 60 { self.dienstVersuche = 0 }
                let warte = min(60, 0.5 * pow(2, Double(self.dienstVersuche))); self.dienstVersuche += 1; self.dienstNeustarts += 1
                DispatchQueue.main.asyncAfter(deadline: .now() + warte) { self.starteStimme() }
            } }
            self.dienstStart = Date()
            do { try p.run(); self.dienst = p } catch { self.fehler = "stimmdienst \((error as NSError).code)" }
        } }.resume()
    }
    func sprich(_ t: String) {
        guard !aufnahme else { return }   // Sprechtaste gehalten: nur anzeigen, sonst landet der eigene Satz im Befehl
        spricht = true; echo.sage(t); schlange.append(t)
        naechster()
    }
    func naechster() {
        guard laufend == nil, synthOffen == 0, !schlange.isEmpty else { return }
        satz = schlange.removeFirst(); ton = nil; rest = Data(); kamTon = false
        var q = URLRequest(url: URL(string: "http://127.0.0.1:\(port)/sag")!, timeoutInterval: 15)
        q.httpMethod = "POST"; q.setValue("application/json", forHTTPHeaderField: "Content-Type")
        q.httpBody = try? JSONSerialization.data(withJSONObject: ["text": satz])
        laufend = netz.dataTask(with: q); laufend?.resume()
    }
    func urlSession(_ s: URLSession, dataTask: URLSessionDataTask, didReceive response: URLResponse, completionHandler: @escaping (URLSession.ResponseDisposition) -> Void) {
        guard dataTask === laufend, let r = response as? HTTPURLResponse, r.statusCode == 200,
              let rate = Double(r.value(forHTTPHeaderField: "X-Rate") ?? ""), rate >= 8000,
              let f = AVAudioFormat(standardFormatWithSampleRate: rate, channels: 1), motorAn() else { completionHandler(.cancel); return }
        guard bereite(f) else { completionHandler(.cancel); return }
        ton = f; completionHandler(.allow)
    }
    /// Player auf die Abtastrate stellen und starten: er laeuft schon, wenn der erste Ton kommt.
    func bereite(_ f: AVAudioFormat) -> Bool {
        guard motorAn() else { return false }
        if stumm { stummRate = f.sampleRate; return true }
        // ponytail: wechselt die Abtastrate mitten in der Schlange (Studio faellt auf Piper), wird der Rest davor abgeschnitten.
        if spieler.outputFormat(forBus: 0).sampleRate != f.sampleRate || motor.outputConnectionPoints(for: spieler, outputBus: 0).isEmpty {
            spieler.stop(); motor.connect(spieler, to: motor.mainMixerNode, format: f)
        }
        if pausiert == nil && !spieler.isPlaying { spieler.play() }
        return true
    }
    func urlSession(_ s: URLSession, dataTask: URLSessionDataTask, didReceive data: Data) {
        guard dataTask === laufend, let f = ton else { return }
        marke(\.pcm)
        rest.append(data)
        let p = proben(&rest)
        guard !p.isEmpty else { return }
        kamTon = true; spiele(p, f)
    }
    /// Jeder Ton geht hier durch, damit der Echoschutz ihn kennt.
    func spiele(_ p: [Float], _ f: AVAudioFormat) {
        guard stumm || motor.isRunning, let b = AVAudioPCMBuffer(pcmFormat: f, frameCapacity: AVAudioFrameCount(p.count)), let k = b.floatChannelData else { return }
        b.frameLength = b.frameCapacity; k[0].update(from: p, count: p.count)
        // Neuer Ton nach einer Luecke: was in der Luecke laut war, sagt nichts ueber das, was jetzt kommt.
        if !gemeint && pausiert == nil && (echo.aus.last?.bis ?? .distantPast) < Date() { klarLaut = false }
        echo.plane(p, f.sampleRate, pausiert ?? Date())
        if stumm { stummTon += p; stummBytes += p.count * 2; offen = 1 }
        else {
            offen += 1
            let r = runden
            spieler.scheduleBuffer(b, completionCallbackType: .dataPlayedBack) { _ in DispatchQueue.main.async {
                if r == self.runden { self.offen -= 1; self.pruefeGesprochen() }
            } }
            if pausiert == nil && !spieler.isPlaying { spieler.play() }
        }
        if messungen.last?.ton == nil && p.contains(where: { abs($0) > 0.01 }) { marke(\.ton); schreibeFertige() }
    }
    /// Rueckfall macOS-Stimme: nur erzeugen (write spielt nichts ab) und wie den Dienst-Ton abspielen.
    func ersatz(_ t: String) {
        let u = AVSpeechUtterance(string: t); u.voice = wahl; u.rate = 0.55
        synthOffen += 1; stimme = AVSpeechSynthesizer()   // je Satz neu: ein abgebrochenes write() blockiert sonst das naechste
        let r = runden, f = AVAudioFormat(standardFormatWithSampleRate: 24000, channels: 1)!
        stimme.write(u) { [weak self] roh in
            guard let b = roh as? AVAudioPCMBuffer else { return }
            let n = Int(b.frameLength), rate = b.format.sampleRate
            var p: [Float] = []
            if n > 0 {   // auf 24 kHz wie der Dienst, sonst schneidet der Ratenwechsel den Satz davor ab
                let w: (Int) -> Float
                if let k = b.floatChannelData { w = { k[0][$0] } } else if let k = b.int16ChannelData { w = { Float(k[0][$0]) / 32768 } } else { return }
                p = (0..<Int(Double(n) * 24000 / rate)).map { w(min(n - 1, Int(Double($0) * rate / 24000))) }
            }
            DispatchQueue.main.async {
                guard let self, r == self.runden else { return }
                if n == 0 { self.synthOffen = max(0, self.synthOffen - 1); self.naechster(); self.pruefeGesprochen() }
                else if self.bereite(f) { self.spiele(p, f) }
            }
        }
    }
    /// Jemand faengt an zu reden: sofort anhalten. Bestaetigt die Erkennung das nicht, geht es weiter.
    func pausiere(_ r: Float) {
        pausiert = Date(); pausiertUm = pausiertUm ?? pausiert; pauseR = r; pausen += 1
        if !stumm { spieler.pause() }
        planeWeiter()
    }
    func planeWeiter() {   // ponytail: ein Knall haelt Jarvis 1,2 s an
        pauseNr += 1
        let n = pauseNr
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.2) { if n == self.pauseNr { self.weiter(echo: !self.klarLaut) } }
    }
    func weiter(echo warEcho: Bool) {
        guard let seit = pausiert else { return }
        pausiert = nil; pauseNr += 1
        echo.schiebe(Date().timeIntervalSince(seit))
        if warEcho { echo.lerne(max(echo.kopplung, pauseR / 1.5)) }   // das war er selbst: Schwelle anheben
        if !stumm && spricht { spieler.play() }
    }
    func urlSession(_ s: URLSession, task: URLSessionTask, didCompleteWithError error: Error?) {
        guard task === laufend else { return }   // abgebrochene Anfragen zaehlen nicht
        laufend = nil
        if !kamTon { starteStimme(); ersatz(satz) }   // Dienst nicht erreichbar oder ohne Ton
        naechster(); pruefeGesprochen()
    }
    func pruefeGesprochen() {
        guard spricht && schlange.isEmpty && laufend == nil && offen == 0 && synthOffen == 0 else { return }
        sprachEnde()
        if verworfen && lauscht { schneide() }   // eine schnelle Antwort nicht an das eigene Echo haengen
    }
    func stoppSprache() {
        guard spricht else { return }
        runden += 1; schlange = []; offen = 0; synthOffen = 0; stummTon = []; gestopptUm = Date()
        laufend?.cancel(); laufend = nil
        if !stumm { spieler.stop(); stimme.stopSpeaking(at: .immediate) }
        sprachEnde()
    }
    func sprachEnde() {   // auch nach Abbruch: aus Sicht des Kerns ist nichts mehr zu hoeren
        spricht = false; pausiert = nil; pauseNr += 1; echo.fertig(Date())
        sende("gesprochen")
        schreibeFertige()
        motorAus()
    }
}

if CommandLine.arguments.contains("--test") {   // ohne Ton und Mikrofon
    precondition(istStopp("Stopp.") && istStopp(" aufhören!") && !istStopp("halt mal die Musik an"))
    precondition(istEcho("die Mail geöffnet", woerter("Ich habe die Mail geöffnet.")) && !istEcho("nein öffne Teams", woerter("Ich habe die Mail geöffnet.")) && !istEcho("stopp", ["stopp"]))
    var d = Data([0x00, 0x40, 0x00, 0xC0, 0x07])
    precondition(proben(&d) == [0.5, -0.5] && d == Data([0x07]))
    precondition(istAlt(23.2, 24.8, schnitt: 24.7) && istAlt(1, 2, schnitt: 2) && !istAlt(24.9, 26, schnitt: 24.7) && !istAlt(24.6, 26, schnitt: 24.7))
    precondition(fuege("Öffne", " den Finder") == "Öffne den Finder" && fuege("Öffne den Finder", ".") == "Öffne den Finder." && fuege("", " Hallo") == "Hallo")
    precondition(echoVerdacht("heute ist Dienstag", gesagt: ["heute", "ist", "dienstag"], echofrei: false, klarLaut: true))
    precondition(echoVerdacht("irgendwas anderes", gesagt: ["heute"], echofrei: false, klarLaut: false))   // zu leise ueber der Wiedergabe
    precondition(!echoVerdacht("öffne Teams", gesagt: ["heute"], echofrei: false, klarLaut: true) && !echoVerdacht("stopp", gesagt: ["heute"], echofrei: false, klarLaut: false))
    precondition(echoVerdacht("stopp", gesagt: ["stopp"], echofrei: false, klarLaut: false))
    precondition(satzSchritt(still: 0.1, unveraendert: 0.2, vorab: false, endstand: false, stopp: false) == .warte)
    precondition(satzSchritt(still: 0.25, unveraendert: 0.2, vorab: false, endstand: false, stopp: false) == .vorab)
    precondition(satzSchritt(still: 0.25, unveraendert: 0.2, vorab: true, endstand: true, stopp: false) == .warte)
    precondition(satzSchritt(still: 0.4, unveraendert: 0.2, vorab: true, endstand: true, stopp: false) == .liefere)
    precondition(satzSchritt(still: 0, unveraendert: 2, vorab: true, endstand: true, stopp: false) == .liefere)
    var e = Echo(); let t0 = Date(); e.sage("Guten Tag"); e.plane([Float](repeating: 0.5, count: 2400), 24000, t0)
    precondition(e.ausgang(t0) == 0.5 && e.schwelle(t0) > 0.26 && e.schwelle(t0.addingTimeInterval(1)) == 0.02)
    e.fertig(t0); precondition(e.gesagt(t0.addingTimeInterval(7)) == ["guten", "tag"] && e.gesagt(t0.addingTimeInterval(9)).isEmpty)
    precondition(median([5, 1, 9]) == 5 && werte(["a text=12 ton=-1", "b text=30 ton=7"], "ton") == [7])
    let p = Pegel(); var k = [Float](repeating: 0, count: 4800); k[0] = 0.5; k[479] = 0.5
    p.hebe(&k, 4800, 48000, t0); precondition(abs(p.still - 0.09) < 0.001 && lauteStuecke(k, 4800, 48000, 0.1) == 1)
    precondition(stilleFuer("Schreibe in das Dokument") == denkpause && stilleFuer("Öffne Teams und") == denkpause && stilleFuer("Bitte schreib Erika") == denkpause)
    precondition(stilleFuer("Öffne den Finder.") == satzendeStille && stilleFuer("Mach den Kalender auf") == satzendeStille && stilleFuer("füg das ein") == satzendeStille && stilleFuer("speichere das") == satzendeStille)
    precondition(satzSchritt(still: 0.6, unveraendert: 0.2, vorab: true, endstand: true, stopp: false, ende: denkpause) == .warte)
    var h = Echo(); for _ in 0..<5 { h.lerne(0) }; precondition(h.kopplung == 0.3); h.lerne(0); precondition(h.kopplung == 0.01)   // Kopfhoerer
    h.lerne(0.4); h.lerne(0); precondition(h.kopplung == 0.4)   // Lautsprecher: eine Luecke senkt nichts
    let x = App(); x.stumm = true
    var raus: [String] = []; x.mitschnitt = { raus.append($0) }
    let f = AVAudioFormat(standardFormatWithSampleRate: 48000, channels: 1)!
    func stueck(_ a: Float) -> AVAudioPCMBuffer { let b = AVAudioPCMBuffer(pcmFormat: f, frameCapacity: 4800)!; b.frameLength = 4800; for i in 0..<4800 { b.floatChannelData![0][i] = i % 2 == 0 ? a : -a }; return b }
    x.lauscht = true; x.spricht = true; x.hoert(stueck(0.05))          // Luecke: nichts klingt
    precondition(x.klarLaut); x.spiele([Float](repeating: 0.5, count: 24000), f); precondition(!x.klarLaut && x.echo.ausgang(Date()) == 0.5)
    x.lauscht = false; x.spricht = false
    x.tastenlauf = true; x.aufnahme = true; x.seit = Date(timeIntervalSinceNow: -1); x.stand = "x"
    x.sprich("y"); precondition(!x.spricht && x.schlange.isEmpty)      // Sprechtaste: nicht dazwischenreden
    DispatchQueue.main.async { x.hoert(stueck(0.1)) }; x.hoch(); let vorher = x.pegel.puffer
    RunLoop.main.run(until: Date().addingTimeInterval(1))
    precondition(x.pegel.puffer == vorher + 1 && !x.aufnahme && raus.last == "text x" && x.verworfeneSaetze == 1)   // Nachlauf; ohne Kern gezaehlt
    // Ton bleibt aus: Tap liefert nichts bzw. Engine startet nicht -> Neuaufbau; sonst keiner.
    let y = App(); y.stumm = true
    let jetzt = { Date() }, spaeter = { Date(timeIntervalSinceNow: 3) }
    y.lauscht = true; precondition(y.zapfe()); y.tonWache(jetzt()); precondition(y.tonNeustarts == 0)
    y.tonWache(spaeter()); precondition(y.tonNeustarts == 1 && y.erwartetSeit != nil && y.fehler == "kein ton")   // Tap stumm
    y.erwartetSeit = Date(timeIntervalSinceNow: -10); y.hoert(stueck(0.1)); y.tonWache(jetzt()); precondition(y.tonNeustarts == 1)   // Ton fliesst
    y.zapfEnde(); y.lauscht = false; y.tonWache(spaeter()); precondition(y.tonNeustarts == 1)   // niemand hoert zu
    y.startScheitert = true; precondition(!y.zapfe()); y.tonWache(Date(timeIntervalSinceNow: 6)); precondition(y.tonNeustarts == 2)   // Start scheitert
    y.fehler = "-"; y.tastenlauf = true; y.aufnahme = true; y.pegel.stand = .distantPast; y.wache()   // Zustand landet im Testordner
    let z = (try? String(contentsOfFile: y.logOrdner + "/jarvis-zustand.txt", encoding: .utf8)) ?? ""
    precondition(!y.logOrdner.contains("Library/Logs") && y.zeitPfad.hasPrefix(y.logOrdner) && z.contains("ton_neustarts=") && !z.contains("fehler=-"))
    try? FileManager.default.removeItem(atPath: y.logOrdner)
    print("Selbsttest ok"); exit(0)
}
signal(SIGPIPE, SIG_IGN)   // Schreiben an einen beendeten Kern darf die App nie still beenden
if let i = CommandLine.arguments.firstIndex(of: "--kette"), i + 1 < CommandLine.arguments.count {
    setvbuf(stdout, nil, _IOLBF, 0)
    let d = App(); d.stumm = true
    Task { @MainActor in await Kette(d, CommandLine.arguments[i + 1]).lauf(); d.raeumeAuf("testmodus fertig"); exit(0) }
    RunLoop.main.run()
}
let a = NSApplication.shared, d = App(); a.delegate = d; a.setActivationPolicy(.accessory); a.run()
