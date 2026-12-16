from pathlib import Path
import re

files = list(Path("source").rglob("TurboScribeActivity.java"))
if len(files) != 1:
    raise SystemExit(f"Expected one TurboScribeActivity.java, found {len(files)}")
p = files[0]
s = p.read_text(encoding="utf-8")

def add_import(name):
    global s
    if name not in s:
        m = re.search(r"^package [^;]+;\s*", s, re.M)
        if not m:
            raise SystemExit("Cannot locate Java package declaration")
        s = s[:m.end()] + "\nimport " + name + ";\n" + s[m.end():]

for imp in [
    "android.content.BroadcastReceiver",
    "android.content.IntentFilter",
    "android.database.Cursor",
    "android.os.Build",
    "android.app.DownloadManager"
]:
    add_import(imp)

if "private long pendingSrtDownloadId" not in s:
    anchor = "    private Uri sourceVideoUri;"
    if anchor not in s:
        raise SystemExit("sourceVideoUri field missing; import patch must run first")
    s = s.replace(anchor, anchor + r"""
    private long pendingSrtDownloadId = -1L;
    private boolean downloadReceiverRegistered = false;
    private final BroadcastReceiver srtDownloadReceiver = new BroadcastReceiver() {
        @Override public void onReceive(Context context, Intent intent) {
            long completed = intent.getLongExtra(DownloadManager.EXTRA_DOWNLOAD_ID, -1L);
            if (completed != pendingSrtDownloadId || completed < 0) return;
            DownloadManager dm = (DownloadManager)getSystemService(Context.DOWNLOAD_SERVICE);
            Cursor cursor = null;
            try {
                cursor = dm.query(new DownloadManager.Query().setFilterById(completed));
                if (cursor == null || !cursor.moveToFirst()) throw new IllegalStateException("Không tìm thấy tệp SRT vừa tải");
                int statusCol = cursor.getColumnIndex(DownloadManager.COLUMN_STATUS);
                if (statusCol < 0 || cursor.getInt(statusCol) != DownloadManager.STATUS_SUCCESSFUL)
                    throw new IllegalStateException("TurboScribe chưa tải SRT thành công");
                Uri subtitle = dm.getUriForDownloadedFile(completed);
                if (subtitle == null) throw new IllegalStateException("Không mở được SRT đã tải");
                if (sourceVideoUri == null) throw new IllegalStateException("Mất đường dẫn video gốc; hãy chọn video lại");
                Intent next = new Intent(TurboScribeActivity.this, TurboScribeImportActivity.class);
                next.setData(sourceVideoUri);
                next.putExtra("subtitle_uri", subtitle.toString());
                next.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                startActivity(next);
                pendingSrtDownloadId = -1L;
            } catch (Exception ex) {
                android.widget.Toast.makeText(TurboScribeActivity.this,
                    "Không tự nhập được SRT: " + ex.getMessage(), android.widget.Toast.LENGTH_LONG).show();
            } finally {
                if (cursor != null) cursor.close();
            }
        }
    };
""", 1)

# Register the receiver once after the WebView is attached.
if "registerSrtDownloadReceiver();" not in s:
    anchor = "        setContentView(root);\n        webView.loadUrl("
    if anchor not in s:
        raise SystemExit("Could not locate WebView initialization point")
    s = s.replace(anchor, "        setContentView(root);\n        registerSrtDownloadReceiver();\n        webView.loadUrl(", 1)

# Mark only SRT downloads for automatic import; other downloads remain ordinary.
if "pendingSrtDownloadId=dm.enqueue(req)" not in s:
    if "dm.enqueue(req);" not in s:
        raise SystemExit("Could not locate DownloadManager enqueue call")
    s = s.replace("                    dm.enqueue(req);",
                  "                    long queuedId = dm.enqueue(req);\n                    if (lower.endsWith(\".srt\")) pendingSrtDownloadId = queuedId;", 1)

methods = r"""
    private void registerSrtDownloadReceiver() {
        if (downloadReceiverRegistered) return;
        IntentFilter filter = new IntentFilter(DownloadManager.ACTION_DOWNLOAD_COMPLETE);
        if (Build.VERSION.SDK_INT >= 33) {
            registerReceiver(srtDownloadReceiver, filter, Context.RECEIVER_NOT_EXPORTED);
        } else {
            registerReceiver(srtDownloadReceiver, filter);
        }
        downloadReceiverRegistered = true;
    }

"""
if "private void registerSrtDownloadReceiver()" not in s:
    anchor = "    private Context thisActivity(){ return this; }"
    if anchor not in s:
        raise SystemExit("Could not locate activity helper insertion point")
    s = s.replace(anchor, methods + anchor, 1)

# Unregister to avoid leaking the Activity.
anchor = "    @Override protected void onDestroy() {"
if "unregisterReceiver(srtDownloadReceiver)" not in s:
    if anchor not in s:
        raise SystemExit("Could not locate onDestroy")
    s = s.replace(anchor, anchor + r"""
        if (downloadReceiverRegistered) {
            try { unregisterReceiver(srtDownloadReceiver); } catch (Exception ignored) {}
            downloadReceiverRegistered = false;
        }
""", 1)

# Tell the user the SRT download will launch dubbing automatically.
s = s.replace(
    "Đăng nhập TurboScribe nếu cần → Upload Files → chọn video → Transcribe. Khi xong, tải SRT hoặc TXT; tệp sẽ lưu trong Downloads/TurboScribe.",
    "Đăng nhập nếu cần → Upload Files → chọn video → Transcribe → Translate sang Tiếng Việt. Khi xong, bấm Download SRT; BON STUDIO sẽ tự nhận SRT và bắt đầu lồng tiếng Korva."
)

p.write_text(s, encoding="utf-8")
print("Enabled automatic SRT download detection and handoff to Korva/FFmpeg pipeline.")
