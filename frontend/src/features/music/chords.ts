/** Hợp âm viết trong lời: "[Dm]Đêm nay [Gm]gió về", hoặc nằm riêng ở dòng phía trên lời. */
const CHORD = "[A-G][#b]?(?:maj7|maj9|M7|m7b5|m7|m9|m6|madd9|min|m|dim7|dim|aug|sus2|sus4|7sus4|7|6|9|add9)?(?:/[A-G][#b]?)?";
const INLINE = new RegExp(`\\[${CHORD}\\]`, "g");
const ONLY = new RegExp(`^${CHORD}$`);
const TAG_LINE = /^\s*\[[^\]]{3,}\]\s*$/;

export const isChord = (text: string) => ONLY.test(text);

export const hasChords = (text: string) => (text.match(INLINE) ?? []).length > 0;

export const stripChords = (text: string) => text.replace(INLINE, "");

const squash = (text: string) => stripChords(text).replace(/\s+/g, " ").trim();

/** Bản nhạc còn đúng với lời đang có không (thêm bớt dấu cách thì không sao). */
export const sameLyrics = (a: string, b: string) => squash(a) === squash(b);

const chordLine = (line: string) => {
  const words = line.trim().split(/\s+/).filter((w) => !/^[|.\-–]+$/.test(w));
  return words.length > 0 && words.every((w) => ONLY.test(w.replace(/^[[(]|[\])]$/g, "")));
};

/** Dán bản có hợp âm nằm dòng trên thì đưa hợp âm vào ngay trước tiếng ở dưới nó. null = không phải dạng này. */
export function mergeChordLines(text: string): string | null {
  const lines = text.replace(/\r\n/g, "\n").split("\n");
  const out: string[] = [];
  let merged = false;
  for (let i = 0; i < lines.length; i++) {
    const words = lines[i + 1];
    const alone = /^\s*\[/.test(lines[i]) && TAG_LINE.test(lines[i]) && !chordLine(lines[i]);
    if (alone || !chordLine(lines[i]) || !words?.trim() || TAG_LINE.test(words) || chordLine(words)) {
      out.push(lines[i]);
      continue;
    }
    const starts = [...words.matchAll(/\S+/g)].map((m) => m.index);
    const at = new Map<number, string>();
    for (const m of lines[i].matchAll(/\S+/g)) {
      const chord = m[0].replace(/^[[(]|[\])]$/g, "");
      if (!ONLY.test(chord)) continue;
      const spot = [...starts].reverse().find((s) => s <= m.index + 1) ?? starts[0];
      at.set(spot, (at.get(spot) ?? "") + `[${chord}]`);
    }
    let line = "";
    for (let c = 0; c < words.length; c++) line += (at.get(c) ?? "") + words[c];
    out.push(line.trim());
    merged = true;
    i++;
  }
  return merged ? out.join("\n") : null;
}

/** Lời dán vào chưa có nhãn đoạn: đặt [Verse] cho từng khổ, khổ ghi "ĐK" là [Chorus]. */
export function addTags(text: string): string {
  if (text.split("\n").some((l) => TAG_LINE.test(l) && !chordLine(l))) return text;
  return text
    .split(/\n\s*\n/)
    .filter((block) => block.trim())
    .map((block) => {
      const chorus = /^\s*(đk|điệp khúc|chorus)\s*[:.]?\s*/i;
      return chorus.test(block) ? `[Chorus]\n${block.replace(chorus, "").trim()}` : `[Verse]\n${block.trim()}`;
    })
    .join("\n\n");
}
