// Vỏ ẩn để vẽ hiệu ứng 3D của phim: "VideoTranslate AI.exe" --film-fx=<việc.json>. Không mở cửa sổ, không đụng tới backend.
// Tệp việc: { trang: "đường dẫn index.html", cha: số tiến trình gọi, viec: ["mỗi chiêu một tệp json", ...] }
const { app, BrowserWindow, ipcMain } = require("electron");
const fs = require("fs");
const os = require("os");
const path = require("path");

const FLAG = "--film-fx=";

function run(arg) {
  const job = JSON.parse(fs.readFileSync(arg.slice(FLAG.length), "utf8"));
  // Thư mục riêng: dùng chung với app đang mở sẽ tranh khoá của nhau
  const data = fs.mkdtempSync(path.join(os.tmpdir(), "phim-fx-"));
  app.setPath("userData", data);
  app.commandLine.appendSwitch("force_high_performance_gpu");
  app.commandLine.appendSwitch("allow-file-access-from-files");
  const say = (text) => { try { process.stdout.write(`${text}\n`); } catch (e) {} };
  const finish = (code) => {
    app.exit(code);
  };
  process.stdout.on("error", () => finish(4)); // nơi nhận đã đóng
  setInterval(() => { // app chính tắt hoặc bấm Huỷ thì dừng theo
    try { process.kill(job.cha, 0); } catch (e) { finish(4); }
  }, 1000);
  app.on("window-all-closed", () => {});
  app.on("quit", () => { try { fs.rmSync(data, { recursive: true, force: true }); } catch (e) {} });

  app.whenReady().then(async () => {
    let failed = 0;
    for (const [n, file] of job.viec.entries()) {
      const code = await new Promise((resolve) => {
        const w = new BrowserWindow({
          show: false, width: 300, height: 300, skipTaskbar: true,
          webPreferences: { nodeIntegration: true, contextIsolation: false, backgroundThrottling: false },
        });
        const done = (c) => { ipcMain.removeAllListeners("xong"); if (!w.isDestroyed()) w.destroy(); resolve(c); };
        w.webContents.on("console-message", (e) => {
          say(e.message);
          if (/^Uncaught/.test(e.message)) done(5); // lỗi trước khi kịp vẽ: khỏi đợi hết giờ
        });
        w.webContents.on("render-process-gone", (e, d) => { say(`LOI ${d.reason}`); done(2); });
        ipcMain.once("xong", (e, c) => done(c || 0));
        w.loadFile(job.trang, { query: { viec: file } }).catch((e) => { say(`LOI ${e.message}`); done(3); });
      });
      if (code) failed++;
      say(`${code ? "HONG" : "XONG"} ${n}`);
    }
    finish(failed ? 1 : 0);
  });
}

module.exports = { arg: process.argv.find((a) => a.startsWith(FLAG)), run };
if (require.main === module || (process.argv[1] || "").endsWith("fx_host.cjs")) run(module.exports.arg);
