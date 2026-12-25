const MAX_SIDE = 2400; // đủ để đọc rõ dấu hóa và lời in nhỏ mà ảnh vẫn nhẹ

async function toBase64(file: File): Promise<string> {
  const bitmap = await createImageBitmap(file).catch(() => {
    throw new Error(`Không mở được ảnh ${file.name || "vừa dán"}. Hãy thử ảnh PNG hoặc JPG khác.`);
  });
  const scale = Math.min(1, MAX_SIDE / Math.max(bitmap.width, bitmap.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(bitmap.width * scale);
  canvas.height = Math.round(bitmap.height * scale);
  const ctx = canvas.getContext("2d")!;
  ctx.fillStyle = "#fff"; // ảnh PNG nền trong suốt sẽ thành nền đen nếu không tô trước
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  bitmap.close();
  return canvas.toDataURL("image/jpeg", 0.92).split(",")[1];
}

export async function imagesToBase64(files: File[]): Promise<string[]> {
  if (files.length > 4) throw new Error("Mỗi lần đọc tối đa 4 trang nhạc.");
  return Promise.all(files.map(toBase64));
}
