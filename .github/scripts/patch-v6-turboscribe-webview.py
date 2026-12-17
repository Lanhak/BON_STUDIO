from pathlib import Path
import re

root = Path("source")
mains = list(root.rglob("MainActivity.java"))
manifests = list(root.rglob("AndroidManifest.xml"))
if len(mains) != 1:
    raise SystemExit(f"Expected one MainActivity.java, found {len(mains)}")
if len(manifests) != 1:
    raise SystemExit(f"Expected one AndroidManifest.xml, found {len(manifests)}")

main = mains[0]
src = main.read_text(encoding="utf-8")
pkg_match = re.search(r"^\s*package\s+([\w.]+)\s*;", src, re.M)
if not pkg_match:
    raise SystemExit("Cannot determine MainActivity package")
package = pkg_match.group(1)

# Install a persistent entry point without depending on a fragile screen-layout anchor.
if "installTurboScribeShortcut();" not in src:
    match = re.search(r"protected\s+void\s+onCreate\s*\(\s*Bundle\s+\w+\s*\)\s*\{", src)
    if not match:
        match = re.search(r"public\s+void\s+onCreate\s*\(\s*Bundle\s+\w+\s*\)\s*\{", src)
    if not match:
        raise SystemExit("MainActivity onCreate(Bundle) not found")
    depth = 1
    i = match.end()
    while i < len(src) and depth:
        if src[i] == "{": depth += 1
        elif src[i] == "}": depth -= 1
        i += 1
    if depth:
        raise SystemExit("Unbalanced MainActivity onCreate braces")
    src = src[:i-1] + "\n        installTurboScribeShortcut();\n    " + src[i-1:]
    method = r"""
    private void installTurboScribeShortcut() {
        final android.widget.FrameLayout host = (android.widget.FrameLayout)findViewById(android.R.id.content);
        if (host == null || host.findViewWithTag("bon_turboscribe_shortcut") != null) return;
        android.widget.Button button = new android.widget.Button(this);
        button.setTag("bon_turboscribe_shortcut");
        button.setText("TURBOSCRIBE");
        button.setTextSize(12f);
        button.setAllCaps(false);
        button.setOnClickListener(v -> startActivity(new android.content.Intent(this, TurboScribeActivity.class)));
        android.widget.FrameLayout.LayoutParams lp = new android.widget.FrameLayout.LayoutParams(
            android.view.ViewGroup.LayoutParams.WRAP_CONTENT,
            android.view.ViewGroup.LayoutParams.WRAP_CONTENT,
            android.view.Gravity.BOTTOM | android.view.Gravity.END);
        int margin = (int)(getResources().getDisplayMetrics().density * 16f);
        lp.setMargins(margin, margin, margin, margin);
        host.addView(button, lp);
    }

"""
    # Insert before the final class brace.
    pos = src.rfind("}")
    if pos < 0: raise SystemExit("MainActivity class closing brace not found")
    src = src[:pos] + method + src[pos:]
    main.write_text(src, encoding="utf-8")

# Dedicated WebView activity: login and upload happen on TurboScribe's own website.
activity = main.parent / "TurboScribeActivity.java"
java = r'''package __PACKAGE__;

import android.app.Activity;
import android.app.DownloadManager;
import android.content.Context;
import android.net.Uri;
import android.os.Bundle;
import android.os.Environment;
import android.webkit.CookieManager;
import android.webkit.DownloadListener;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.view.Gravity;
import android.view.ViewGroup;
import android.graphics.Color;
import android.content.Intent;
import java.net.URLDecoder;
import java.util.Locale;

public class TurboScribeActivity extends Activity {
    private static final int FILE_PICKER_REQUEST = 7312;
    private WebView webView;
    private ValueCallback<Uri[]> fileCallback;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(Color.rgb(18,20,26));

        LinearLayout bar = new LinearLayout(this);
        bar.setGravity(Gravity.CENTER_VERTICAL);
        bar.setPadding(dp(8),dp(4),dp(8),dp(4));
        Button back = new Button(this); back.setText("← BON STUDIO");
        back.setOnClickListener(v -> finish());
        bar.addView(back,new LinearLayout.LayoutParams(0,dp(48),1));
        Button reload = new Button(this); reload.setText("Tải lại");
        reload.setOnClickListener(v -> { if(webView!=null) webView.reload(); });
        bar.addView(reload,new LinearLayout.LayoutParams(-2,dp(48)));
        root.addView(bar,new LinearLayout.LayoutParams(-1,-2));

        TextView hint = new TextView(this);
        hint.setText("Đăng nhập TurboScribe nếu cần → Upload Files → chọn video → Transcribe. Khi xong, tải SRT hoặc TXT; tệp sẽ lưu trong Downloads/TurboScribe.");
        hint.setTextColor(Color.WHITE); hint.setTextSize(12); hint.setPadding(dp(12),dp(8),dp(12),dp(8));
        root.addView(hint,new LinearLayout.LayoutParams(-1,-2));

        webView = new WebView(this);
        webView.getSettings().setJavaScriptEnabled(true);
        webView.getSettings().setDomStorageEnabled(true);
        webView.getSettings().setAllowFileAccess(true);
        webView.getSettings().setMediaPlaybackRequiresUserGesture(false);
        CookieManager.getInstance().setAcceptCookie(true);
        CookieManager.getInstance().setAcceptThirdPartyCookies(webView,true);
        webView.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                String host = request.getUrl().getHost();
                return false; // Allow TurboScribe sign-in providers and official redirects inside the WebView.
            }
        });
        webView.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
                if(fileCallback!=null) fileCallback.onReceiveValue(null);
                fileCallback=callback;
                try {
                    Intent intent=params.createIntent();
                    startActivityForResult(intent,FILE_PICKER_REQUEST);
                    return true;
                } catch(Exception ex) {
                    fileCallback=null;
                    return false;
                }
            }
        });
        webView.setDownloadListener(new DownloadListener() {
            @Override public void onDownloadStart(String url,String userAgent,String contentDisposition,String mimeType,long contentLength) {
                try {
                    String name = android.webkit.URLUtil.guessFileName(url,contentDisposition,mimeType);
                    if(name==null || name.trim().isEmpty()) name="turboscribe-transcript.srt";
                    String lower=name.toLowerCase(Locale.ROOT);
                    if(!(lower.endsWith(".srt")||lower.endsWith(".txt")||lower.endsWith(".vtt"))) {
                        name += lower.endsWith(".txt")?".txt":".srt";
                    }
                    DownloadManager.Request req = new DownloadManager.Request(Uri.parse(url));
                    req.setTitle("TurboScribe · "+name);
                    req.setDescription("Đang tải phụ đề về BON STUDIO");
                    req.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
                    req.setAllowedOverMetered(true);
                    req.setAllowedOverRoaming(true);
                    req.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS,"TurboScribe/"+name);
                    if(userAgent!=null) req.addRequestHeader("User-Agent",userAgent);
                    String cookie=CookieManager.getInstance().getCookie(url);
                    if(cookie!=null) req.addRequestHeader("Cookie",cookie);
                    DownloadManager dm=(DownloadManager)getSystemService(Context.DOWNLOAD_SERVICE);
                    dm.enqueue(req);
                    android.widget.Toast.makeText(thisActivity(),"Đã đưa phụ đề vào hàng đợi tải. Kiểm tra Downloads/TurboScribe.",android.widget.Toast.LENGTH_LONG).show();
                } catch(Exception ex) {
                    android.widget.Toast.makeText(thisActivity(),"Không tải được phụ đề: "+ex.getMessage(),android.widget.Toast.LENGTH_LONG).show();
                }
            }
        });
        root.addView(webView,new LinearLayout.LayoutParams(-1,0,1));
        setContentView(root);
        webView.loadUrl("https://turboscribe.com/vi/");
    }

    private Context thisActivity(){ return this; }
    private int dp(int v){ return (int)(v*getResources().getDisplayMetrics().density+0.5f); }

    @Override protected void onActivityResult(int requestCode,int resultCode,Intent data) {
        super.onActivityResult(requestCode,resultCode,data);
        if(requestCode==FILE_PICKER_REQUEST && fileCallback!=null) {
            Uri[] results=WebChromeClient.FileChooserParams.parseResult(resultCode,data);
            fileCallback.onReceiveValue(results);
            fileCallback=null;
        }
    }

    @Override public void onBackPressed() {
        if(webView!=null && webView.canGoBack()) webView.goBack();
        else super.onBackPressed();
    }

    @Override protected void onDestroy() {
        if(fileCallback!=null){ fileCallback.onReceiveValue(null); fileCallback=null; }
        if(webView!=null){ webView.stopLoading(); webView.destroy(); webView=null; }
        super.onDestroy();
    }
}
'''.replace("__PACKAGE__", package)
activity.write_text(java, encoding="utf-8")

manifest = manifests[0]
xml = manifest.read_text(encoding="utf-8")
entry = '        <activity android:name="' + package + '.TurboScribeActivity" android:exported="false" android:configChanges="keyboard|keyboardHidden|orientation|screenSize" />'
if "TurboScribeActivity" not in xml:
    if "</application>" not in xml: raise SystemExit("Manifest application closing tag not found")
    xml = xml.replace("</application>", entry + "\n    </application>", 1)
    manifest.write_text(xml, encoding="utf-8")

if "https://turboscribe.ai/" in activity.read_text(encoding="utf-8"):
    raise SystemExit("Incorrect TurboScribe domain remains in generated activity")
if "webView.loadUrl(\"https://turboscribe.com/vi/\")" not in activity.read_text(encoding="utf-8"):
    raise SystemExit("TurboScribe WebView must open https://turboscribe.com/vi/")

print("Added TurboScribe WebView entry point, Android video file picker, retained website login session, and transcript download to Downloads/TurboScribe.")
