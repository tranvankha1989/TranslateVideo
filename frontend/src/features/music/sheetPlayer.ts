import type { SongSheet } from "./types";

const STEP: Record<string, number> = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 };
const semitone = (name: string) => STEP[name[0]] + (name[1] === "#" ? 1 : name[1] === "b" ? -1 : 0);
const hertz = (midi: number) => 440 * 2 ** ((midi - 69) / 12);

function chordNotes(chord: string): number[] {
  const m = /^([A-G][#b]?)([^/]*)/.exec(chord);
  if (!m) return [];
  const kind = m[2];
  const third = kind.startsWith("sus4") || kind === "7sus4" ? 5 : kind === "sus2" ? 2 : /^(m(?!aj)|dim)/.test(kind) ? 3 : 4;
  const fifth = /dim|b5/.test(kind) ? 6 : kind === "aug" ? 8 : 7;
  const notes = [0, third, fifth];
  if (/7/.test(kind)) notes.push(/maj|M/.test(kind) ? 11 : 10);
  const root = 48 + semitone(m[1]);
  return [root - 12, ...notes.map((n) => root + n)];
}

/** Đánh thử giai điệu và hợp âm ngay trên máy, không cần máy hát. Trả về hàm dừng. */
export function playSheet(sheet: SongSheet, onEnd: () => void): () => void {
  const ctx = new AudioContext();
  const out = ctx.createDynamicsCompressor();
  out.connect(ctx.destination);
  const unit = 60 / sheet.bpm / 4;
  const tone = (freq: number, from: number, length: number, volume: number, type: OscillatorType) => {
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = type;
    osc.frequency.value = freq;
    gain.gain.setValueAtTime(0, from);
    gain.gain.linearRampToValueAtTime(volume, from + 0.02);
    gain.gain.exponentialRampToValueAtTime(volume * 0.35, from + Math.max(0.1, length * 0.9));
    gain.gain.linearRampToValueAtTime(0, from + length);
    osc.connect(gain).connect(out);
    osc.start(from);
    osc.stop(from + length + 0.02);
  };
  const start = ctx.currentTime + 0.15;
  let at = 0;
  const chords: { at: number; name: string }[] = [];
  sheet.notes.forEach((n, i) => {
    if (n.c) chords.push({ at, name: n.c });
    if (n.p && !n.t) {
      let length = n.d;
      for (let k = i + 1; sheet.notes[k]?.t; k++) length += sheet.notes[k].d;
      tone(hertz((Number(n.p.slice(-1)) + 1) * 12 + semitone(n.p)), start + at * unit, length * unit, 0.32, "triangle");
    }
    at += n.d;
  });
  chords.forEach((c, i) => {
    const end = chords[i + 1]?.at ?? at;
    // Gảy lại mỗi nốt trắng để hợp âm dài không tắt tiếng
    for (let t = c.at; t < end; t += 8)
      for (const note of chordNotes(c.name)) tone(hertz(note), start + t * unit, Math.min(8, end - t) * unit, 0.07, "sine");
  });
  let done = false;
  const stop = () => {
    if (done) return;
    done = true;
    clearTimeout(timer);
    ctx.close();
    onEnd();
  };
  const timer = setTimeout(stop, (0.4 + at * unit) * 1000);
  return stop;
}
