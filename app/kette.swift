// Testmodus ohne Mikrofon und ohne Ton: jarvis --kette <ordner-mit-wav> [--echo 0.3]
// WAV-Dateien laufen in Echtzeit (100-ms-Stuecke wie der Tap) durch Erkennung und Satzende, der Kern laeuft im Probemodus,
// die Wiedergabe wird verworfen (mit --echo anteilig wieder ins "Mikrofon" gemischt, --verzug Sekunden spaeter).
// dazwischen.wav = Dazwischenreden, auch leise (Spitze 0,05 und 0,12) und mit der macOS-Ersatzstimme.
import AVFoundation

@MainActor final class Kette {
    let app: App, ordner: URL, echoAnteil: Float
    let rate = 48000.0
    var ein: [Float] = [], gefuettert = 0, start = Date(), uhr: Timer?
    var fertig: [Messung] = [], gesendet: [String] = [], einsatz = -1, einsatzUm: Date?

    init(_ app: App, _ pfad: String) {
        self.app = app; ordner = URL(fileURLWithPath: pfad)
        let a = CommandLine.arguments
        echoAnteil = a.firstIndex(of: "--echo").flatMap { $0 + 1 < a.count ? Float(a[$0 + 1]) : nil } ?? 0.3
        let v = a.firstIndex(of: "--verzug").flatMap { $0 + 1 < a.count ? Double(a[$0 + 1]) : nil } ?? 0.15
        unterwegs = [Float](repeating: 0, count: Int(v * rate))
    }

    func lies(_ u: URL) -> [Float] {
        guard let f = try? AVAudioFile(forReading: u), f.processingFormat.sampleRate == rate,
              let b = AVAudioPCMBuffer(pcmFormat: f.processingFormat, frameCapacity: AVAudioFrameCount(f.length)), (try? f.read(into: b)) != nil,
              let k = b.floatChannelData else { print("nicht lesbar (48 kHz erwartet): \(u.lastPathComponent)"); return [] }
        return Array(UnsafeBufferPointer(start: k[0], count: Int(b.frameLength)))
    }

    var echoAn = false, unterwegs: [Float] = []   // Echo, das noch in der Luft ist
    /// Alle 100 ms: was "das Mikrofon" in diesem Stueck gehoert hat (Datei, sonst Stille, dazu Echo der Wiedergabe).
    func takt() {
        let n = Int(rate / 10)
        while Double(gefuettert + n) / rate <= Date().timeIntervalSince(start) {
            var k = [Float](repeating: 0, count: n)
            let m = min(n, ein.count)
            if m > 0 {
                k.replaceSubrange(0..<m, with: ein[0..<m]); ein.removeFirst(m)
                if einsatz >= 0 {
                    if einsatz < m { einsatzUm = Date().addingTimeInterval(-Double(n - einsatz) / rate); einsatz = -1 } else { einsatz -= m }
                }
            }
            var schall = [Float](repeating: 0, count: n)
            if app.spricht && app.pausiert == nil && !app.stummTon.isEmpty {   // Wiedergabe "abspielen": Bytes verbrauchen
                let v = min(Int(app.stummRate / 10), app.stummTon.count)
                if echoAn { for i in 0..<n { let j = Int(Double(i) / rate * app.stummRate); if j < v { schall[i] = app.stummTon[j] * echoAnteil } } }
                app.stummTon.removeFirst(v)
                if app.stummTon.isEmpty { app.offen = 0; app.pruefeGesprochen() }
            }
            unterwegs += schall
            for i in 0..<n { k[i] += unterwegs[i] }
            unterwegs.removeFirst(n)
            gefuettert += n
            let f = AVAudioFormat(standardFormatWithSampleRate: rate, channels: 1)!
            let b = AVAudioPCMBuffer(pcmFormat: f, frameCapacity: AVAudioFrameCount(n))!
            b.frameLength = AVAudioFrameCount(n); b.floatChannelData![0].update(from: k, count: n)
            app.hoert(b)
        }
    }

    func schlafe(_ s: Double) async { try? await Task.sleep(nanoseconds: UInt64(s * 1e9)) }
    @discardableResult func warte(_ sek: Double, _ bis: () -> Bool) async -> Bool {
        let ende = Date().addingTimeInterval(sek)
        while Date() < ende { if bis() { return true }; await schlafe(0.02) }
        return bis()
    }

    func lauf() async {
        app.logOrdner = ordner.path
        app.zeitPfad = ordner.appendingPathComponent("zeiten.log").path
        try? FileManager.default.removeItem(atPath: app.zeitPfad)
        app.gemessen = { self.fertig.append($0) }
        app.mitschnitt = { if $0.hasPrefix("text ") { self.gesendet.append(String($0.dropFirst(5))) } else if $0 == "stopp" { self.gesendet.append("-> stopp") } }
        app.starteKern(); app.starteStimme(); app.starteDiktat()
        guard await warte(30, { app.kernBereit && app.diktat != nil }) else { print("nicht bereit: kern=\(app.kernBereit) diktat=\(app.diktat != nil) fehler=\(app.fehler)"); return }
        app.lauscht = true; app.neueRunde()
        start = Date()
        uhr = Timer.scheduledTimer(withTimeInterval: 0.01, repeats: true) { _ in MainActor.assumeIsolated { self.takt() } }
        await schlafe(1)
        let alle = ((try? FileManager.default.contentsOfDirectory(at: ordner, includingPropertiesForKeys: nil)) ?? []).filter { $0.pathExtension == "wav" }.sorted { $0.lastPathComponent < $1.lastPathComponent }
        print("Datei  Weg    Dauer text kern aktion pcm ton  Ergebnis  gesendet (erfundene Testsaetze)")
        var zeilen: [Substring] = []
        for u in alle where !u.lastPathComponent.hasPrefix("dazwischen") {
            fertig = []; gesendet = []
            ein += lies(u)
            await warte(25) { !fertig.isEmpty && ein.isEmpty }
            await warte(20) { !app.spricht }
            await schlafe(1.5)
            if fertig.isEmpty { print("\(u.lastPathComponent): keine Messung (gesendet: \(gesendet))") }
            for (i, m) in fertig.enumerated() {
                zeilen.append(Substring(m.zeile))
                let w = m.zeile.split(separator: " ").dropFirst().joined(separator: " ")
                print("\(u.lastPathComponent)\(i > 0 ? " (\(i + 1). Aeusserung)" : "")  \(w)  \(gesendet)")
            }
        }
        for f in zeitFelder { let w = werte(zeilen, f); print("\(f): median \(median(w)) ms, max \(w.max() ?? -1) ms, n=\(w.count)") }
        guard let d = alle.first(where: { $0.lastPathComponent.hasPrefix("dazwischen") }) else { return }
        let voll = lies(d), spitze = voll.map { abs($0) }.max() ?? 1
        func leise(_ t: [Float], _ s: Float) -> [Float] { let m = t.map { abs($0) }.max() ?? 1; return t.map { $0 * s / m } }
        print("Datei dazwischen.wav Spitze \(spitze)")
        await dazwischen(voll, echo: false, reden: true)
        await dazwischen(voll, echo: true, reden: false)
        await dazwischen(voll, echo: true, reden: true)
        for s: Float in [0.05, 0.12] { print("leise, Spitze \(s):"); await dazwischen(leise(voll, s), echo: false, reden: true) }
        print("leise, Spitze 0.05, MIT Echo:"); await dazwischen(leise(voll, 0.05), echo: true, reden: true)
        if let stopp = alle.first(where: { $0.lastPathComponent == "12.wav" }) { print("leises Stoppwort, Spitze 0.05:"); await dazwischen(leise(lies(stopp), 0.05), echo: false, reden: true) }
        print("Ersatzstimme (macOS, write):")
        await dazwischen(voll, echo: true, reden: false, ersatz: true)
        await dazwischen(voll, echo: true, reden: true, ersatz: true)
        // Selbstheilung: Kern weg und Diktat-Strom weg
        var t0 = Date(); app.kern.terminate(); await warte(1) { !app.kernBereit || !app.kern.isRunning }
        await warte(15) { app.kern.isRunning && app.kernBereit && app.kernNeustarts == 1 }
        print("Kern beendet -> wieder bereit=\(app.kernBereit && app.kern.isRunning) nach \(Int(Date().timeIntervalSince(t0) * 1000)) ms, kern_neustarts=\(app.kernNeustarts)")
        t0 = Date(); app.diktatTot("test"); await warte(20) { app.diktat != nil }
        print("Diktat beendet -> neu aufgebaut=\(app.diktat != nil) nach \(Int(Date().timeIntervalSince(t0) * 1000)) ms")
        print("verworfene Wiedergabe: \(app.stummBytes) Bytes, kern_neustarts=\(app.kernNeustarts) schreibfehler=\(app.schreibfehler) fehler=\(app.fehler)")
    }

    func dazwischen(_ ton: [Float], echo: Bool, reden: Bool, ersatz: Bool = false) async {
        echoAn = echo; app.echo = Echo(); gesendet = []; app.pausen = 0; app.gestopptUm = nil; app.pausiertUm = nil; fertig = []
        let s0 = app.saetze
        let vorlage = "Gern. Ich lese dir jetzt langsam vor, was heute noch ansteht. Zuerst die Ablage aufräumen, danach die Blumen gießen und am Abend den Zug nach Hause nehmen."
        if ersatz { app.spricht = true; app.echo.sage(vorlage); app.ersatz(vorlage) } else { app.sprich(vorlage) }
        guard await warte(20, { !app.stummTon.isEmpty }) else { print("Dazwischenreden: kein Ton"); return }
        if reden {
            await schlafe(1.5)
            einsatz = ton.firstIndex { abs($0) > 0.05 } ?? 0; einsatzUm = nil; app.pausen = 0; app.pausiertUm = nil
            ein += ton
            await warte(6) { app.gestopptUm != nil }
            func ms(_ d: Date?) -> String { d.flatMap { x in einsatzUm.map { "\(Int(x.timeIntervalSince($0) * 1000)) ms" } } ?? "nie" }
            print("Dazwischenreden echo=\(echo ? echoAnteil : 0): still (Pause) nach \(ms(app.pausiertUm)), endgueltig gestoppt nach \(ms(app.gestopptUm)), kopplung=\(app.echo.kopplung)")
            await warte(10) { !gesendet.isEmpty }
            print("  danach gesendet: \(gesendet)")
        } else {
            await warte(30) { !app.spricht }
            await schlafe(2)
            print("Nur eigene Stimme echo=\(echoAnteil): faelschlich gestoppt=\(app.gestopptUm != nil ? "JA" : "nein"), Pausen=\(app.pausen), neue Saetze=\(app.saetze - s0), kopplung=\(app.echo.kopplung)")
        }
        await warte(20) { !app.spricht && ein.isEmpty }
        await schlafe(3)
    }
}
