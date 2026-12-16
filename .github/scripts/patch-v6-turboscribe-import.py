from pathlib import Path
import re

root = Path("source")
mains = list(root.rglob("MainActivity.java"))
manifests = list(root.rglob("AndroidManifest.xml"))
webviews = list(root.rglob("TurboScribeActivity.java"))
if len(mains) != 1 or len(manifests) != 1 or len(webviews) != 1:
    raise SystemExit("Expected exactly one MainActivity, AndroidManifest and TurboScribeActivity")

main = mains[0]
package_match = re.search(r"^\s*package\s+([\w.]+)\s*;", main.read_text(), re.M)
if not package_match:
    raise SystemExit("Cannot determine app package")
package = package_match.group(1)

activity = webviews[0]
s = activity.read_text()
if "sourceVideoUri" not in s:
    s = s.replace("    private ValueCallback<Uri[]> fileCallback;\n",
                  "    private ValueCallback<Uri[]> fileCallback;\n    private Uri sourceVideoUri;\n    private static final int SUBTITLE_PICKER_REQUEST = 7313;\n", 1)

# Add a dedicated import action beside Reload.
old = '''        bar.addView(reload,new LinearLayout.LayoutParams(-2,dp(48)));
        root.addView(bar,new LinearLayout.LayoutParams(-1,-2));'''
new = '''        bar.addView(reload,new LinearLayout.LayoutParams(-2,dp(48)));
        Button useSrt = new Button(this); useSrt.setText("DÙNG SRT");
        useSrt.setOnClickListener(v -> pickTranslatedSubtitle());
        bar.addView(useSrt,new LinearLayout.LayoutParams(-2,dp(48)));
        root.addView(bar,new LinearLayout.LayoutParams(-1,-2));'''
if old in s:
    s = s.replace(old,new,1)
elif "pickTranslatedSubtitle()" not in s:
    raise SystemExit("Could not find TurboScribe toolbar insertion point")

# Capture the video Uri selected for TurboScribe upload.
old = '''            Uri[] results=WebChromeClient.FileChooserParams.parseResult(resultCode,data);
            fileCallback.onReceiveValue(results);
            fileCallback=null;'''
new = '''            Uri[] results=WebChromeClient.FileChooserParams.parseResult(resultCode,data);
            if(results!=null && results.length>0) {
                Uri chosen=results[0];
                String type=getContentResolver().getType(chosen);
                if(type!=null && type.startsWith("video/")) sourceVideoUri=chosen;
            }
            fileCallback.onReceiveValue(results);
            fileCallback=null;'''
if old in s:
    s = s.replace(old,new,1)
elif "sourceVideoUri=chosen" not in s:
    raise SystemExit("Could not capture selected source video Uri")

# Let user pick TurboScribe's translated SRT and pass both files into the dubbing stage.
marker = "    private Context thisActivity(){ return this; }"
methods = r'''
    private void pickTranslatedSubtitle() {
        if(sourceVideoUri==null) {
            android.widget.Toast.makeText(this,"Hãy chọn video và tải video lên TurboScribe trước.",android.widget.Toast.LENGTH_LONG).show();
            return;
        }
        Intent pick=new Intent(Intent.ACTION_OPEN_DOCUMENT);
        pick.addCategory(Intent.CATEGORY_OPENABLE);
        pick.setType("*/*");
        pick.putExtra(Intent.EXTRA_MIME_TYPES,new String[]{"application/x-subrip","text/plain","text/vtt","application/octet-stream"});
        pick.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION|Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
        startActivityForResult(pick,SUBTITLE_PICKER_REQUEST);
    }

'''
if "private void pickTranslatedSubtitle()" not in s:
    if marker not in s: raise SystemExit("Activity method insertion point missing")
    s=s.replace(marker,methods+marker,1)

old = '''        if(requestCode==FILE_PICKER_REQUEST && fileCallback!=null) {
            Uri[] results=WebChromeClient.FileChooserParams.parseResult(resultCode,data);
            if(results!=null && results.length>0) {
                Uri chosen=results[0];
                String type=getContentResolver().getType(chosen);
                if(type!=null && type.startsWith("video/")) sourceVideoUri=chosen;
            }
            fileCallback.onReceiveValue(results);
            fileCallback=null;
        }'''
new = old + '''
        else if(requestCode==SUBTITLE_PICKER_REQUEST && resultCode==RESULT_OK && data!=null && data.getData()!=null) {
            Uri subtitle=data.getData();
            try { getContentResolver().takePersistableUriPermission(subtitle,Intent.FLAG_GRANT_READ_URI_PERMISSION); } catch(Exception ignored) {}
            Intent next=new Intent(this,TurboScribeImportActivity.class);
            next.setData(sourceVideoUri);
            next.putExtra("subtitle_uri",subtitle.toString());
            startActivity(next);
        }'''
if old in s:
    s=s.replace(old,new,1)
elif "SUBTITLE_PICKER_REQUEST &&" not in s:
    raise SystemExit("Could not patch TurboScribe onActivityResult")
activity.write_text(s)


# Public factory in the engine package keeps Segment and Result construction internal.
prep = next(root.rglob("DubbingPrepPipeline.java"))
prep_src = prep.read_text()
# Ensure Java collection types used by the external-SRT factory are imported.
package_line = re.search(r"^package [^;]+;\\s*", prep_src, re.M)
if package_line:
    imports = ""
    if "import java.util.ArrayList;" not in prep_src: imports += "import java.util.ArrayList;\\n"
    if "import java.util.Collections;" not in prep_src: imports += "import java.util.Collections;\\n"
    if imports: prep_src = prep_src[:package_line.end()] + "\\n" + imports + prep_src[package_line.end():]
if "public static Result fromExternalSrt(" not in prep_src:
    factory = r'''
    public static Result fromExternalSrt(Context context, Uri video, String srtText,
            String targetLanguage, Progress progress) throws Exception {
        if (srtText == null || srtText.trim().isEmpty()) throw new IOException("Tệp SRT rỗng");
        File work = new File(context.getFilesDir(), "turboscribe_import/" + System.currentTimeMillis());
        if (!work.mkdirs() && !work.isDirectory()) throw new IOException("Không tạo được thư mục làm việc");
        File wav = new File(work, "source.wav");
        report(progress, "Đang tách âm thanh video gốc...", 8);
        AndroidAudioDecoder.decodeToWav(context, video, wav);
        ArrayList<DialogueSegmenter.Segment> segments = new ArrayList<>();
        String normalized = srtText.replace("\r\n", "\n").replace('\r', '\n').replace("\uFEFF", "");
        String[] blocks = normalized.split("\\n\\s*\\n");
        for (String block : blocks) {
            String[] lines = block.split("\\n");
            int timeLine = -1;
            for (int i = 0; i < lines.length; i++) if (lines[i].contains("-->")) { timeLine = i; break; }
            if (timeLine < 0) continue;
            String[] times = lines[timeLine].split("-->");
            if (times.length != 2) continue;
            long start = parseExternalSrtTime(times[0].trim());
            long end = parseExternalSrtTime(times[1].trim().split("\\s+")[0]);
            StringBuilder value = new StringBuilder();
            for (int i = timeLine + 1; i < lines.length; i++) {
                String line = lines[i].trim();
                if (line.isEmpty()) continue;
                if (value.length() > 0) value.append(' ');
                value.append(line.replaceAll("<[^>]+>", "")
                    .replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">"));
            }
            String translated = value.toString().trim();
            if (!translated.isEmpty() && end > start) {
                DialogueSegmenter.Segment segment = new DialogueSegmenter.Segment(start, end, translated);
                segment.translatedText = translated;
                segments.add(segment);
            }
        }
        Collections.sort(segments, (a,b) -> Long.compare(a.startMs,b.startMs));
        if (segments.isEmpty()) throw new IOException("Không tìm thấy đoạn phụ đề SRT hợp lệ");
        File sourceSrt = new File(work, "source.srt");
        File translatedSrt = new File(work, "translated_" + targetLanguage + ".srt");
        writeExternalSrt(sourceSrt, normalized);
        writeExternalSrt(translatedSrt, normalized);
        report(progress, "Đã nhập " + segments.size() + " đoạn phụ đề TurboScribe", 25);
        return new Result(wav, sourceSrt, translatedSrt, segments.size(), segments, work);
    }

    private static long parseExternalSrtTime(String value) throws IOException {
        try {
            String[] parts = value.replace(',', '.').trim().split(":");
            if (parts.length != 3) throw new IllegalArgumentException();
            double seconds = Double.parseDouble(parts[0]) * 3600
                + Double.parseDouble(parts[1]) * 60 + Double.parseDouble(parts[2]);
            return Math.round(seconds * 1000);
        } catch (Exception ex) {
            throw new IOException("Mốc thời gian SRT không hợp lệ: " + value, ex);
        }
    }

    private static void writeExternalSrt(File file, String text) throws IOException {
        try (Writer writer = new OutputStreamWriter(new FileOutputStream(file), "UTF-8")) {
            writer.write(text);
        }
    }
'''
    pos = prep_src.rfind("}")
    if pos < 0: raise SystemExit("DubbingPrepPipeline closing brace not found")
    prep.write_text(prep_src[:pos] + factory + "\n" + prep_src[pos:])


# Import activity: uses the engine's public SRT factory and feeds Korva + FFmpeg directly.
java = r'''package __PACKAGE__;

import android.app.Activity;
import android.app.AlertDialog;
import android.net.Uri;
import android.os.Bundle;
import android.os.Environment;
import android.view.Gravity;
import android.widget.*;
import android.graphics.Color;
import com.bon.studio.engine.AndroidAudioDecoder;
import com.bon.studio.engine.DubbingPrepPipeline;
import com.bon.studio.engine.DubbingRenderPipeline;
import java.io.*;
import java.nio.charset.Charset;
import java.text.SimpleDateFormat;
import java.util.*;

public class TurboScribeImportActivity extends Activity {
    private TextView status;
    private ProgressBar progress;
    private Spinner language,voice;
    private Uri videoUri,subtitleUri;
    private Button start;
    private final String[] langs={"vi","en","ko","es","pt","fr"};
    private final String[] langNames={"Tiếng Việt","English","한국어","Español","Português","Français"};
    private final String[] voiceIds={"phuong_linh","hoang_nam"};
    private final String[] voiceNames={"Giọng nữ · Phương Linh","Giọng nam · Hoàng Nam"};

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        videoUri=getIntent().getData();
        String sub=getIntent().getStringExtra("subtitle_uri");
        if(sub!=null) subtitleUri=Uri.parse(sub);

        LinearLayout root=new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(18),dp(18),dp(18),dp(18));
        root.setBackgroundColor(Color.rgb(18,20,26));

        TextView title=new TextView(this);
        title.setText("DÙNG BẢN DỊCH TURBOSCRIBE");
        title.setTextColor(Color.WHITE); title.setTextSize(20); title.setGravity(Gravity.CENTER);
        root.addView(title,new LinearLayout.LayoutParams(-1,dp(58)));

        TextView info=new TextView(this);
        info.setText("BON STUDIO sẽ dùng trực tiếp nội dung SRT đã dịch từ TurboScribe để tạo giọng Korva và ghép vào video gốc. Không chạy dịch Groq lần nữa.");
        info.setTextColor(Color.LTGRAY); info.setTextSize(14); info.setPadding(0,dp(12),0,dp(18));
        root.addView(info);

        addLabel(root,"NGÔN NGỮ CỦA BẢN SRT ĐÃ DỊCH");
        language=new Spinner(this);
        language.setAdapter(new ArrayAdapter<String>(this,android.R.layout.simple_spinner_dropdown_item,langNames));
        root.addView(language,new LinearLayout.LayoutParams(-1,dp(50)));

        addLabel(root,"GIỌNG KORVA");
        voice=new Spinner(this);
        voice.setAdapter(new ArrayAdapter<String>(this,android.R.layout.simple_spinner_dropdown_item,voiceNames));
        root.addView(voice,new LinearLayout.LayoutParams(-1,dp(50)));

        progress=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);
        progress.setMax(100); progress.setProgress(0);
        LinearLayout.LayoutParams pp=new LinearLayout.LayoutParams(-1,dp(10)); pp.topMargin=dp(22);
        root.addView(progress,pp);

        status=new TextView(this);
        status.setText("Đã chọn video và phụ đề. Kiểm tra ngôn ngữ rồi bắt đầu.");
        status.setTextColor(Color.WHITE); status.setTextSize(13); status.setPadding(0,dp(14),0,dp(14));
        root.addView(status);

        start=new Button(this); start.setText("TẠO VIDEO LỒNG TIẾNG");
        start.setOnClickListener(v->render());
        root.addView(start,new LinearLayout.LayoutParams(-1,dp(54)));

        Button cancel=new Button(this); cancel.setText("QUAY LẠI");
        cancel.setOnClickListener(v->finish());
        root.addView(cancel,new LinearLayout.LayoutParams(-1,dp(48)));
        setContentView(root);
    }

    private void addLabel(LinearLayout root,String label) {
        TextView t=new TextView(this); t.setText(label); t.setTextColor(0xFF62D9C7);
        t.setTextSize(12); t.setPadding(0,dp(12),0,dp(4)); root.addView(t);
    }
    private int dp(int n){return (int)(n*getResources().getDisplayMetrics().density+0.5f);}

    private void render() {
        if(videoUri==null||subtitleUri==null){status.setText("Thiếu video hoặc tệp SRT.");return;}
        start.setEnabled(false);
        final String lang=langs[language.getSelectedItemPosition()];
        final String voiceId=voiceIds[voice.getSelectedItemPosition()];
        new Thread(()->{
            File work=null;
            try {
                work=new File(getFilesDir(),"turboscribe_import/"+System.currentTimeMillis());
                if(!work.mkdirs()&&!work.isDirectory()) throw new IOException("Không tạo được thư mục làm việc");
                update("Đang đọc phụ đề dịch TurboScribe...",12);
                String srt=readUri(subtitleUri);
                DubbingPrepPipeline.Result prep=DubbingPrepPipeline.fromExternalSrt(
                    this,videoUri,srt,lang,(stage,pct)->update(stage,12+(int)(pct*0.22))
                );
                File translated=prep.translatedSrt;
                update("Đã nhận "+prep.segments.size()+" đoạn dịch. Đang tạo giọng Korva...",35);
                DubbingRenderPipeline.RenderResult result=DubbingRenderPipeline.render(
                    this,videoUri,prep,voiceId,0.20f,lang,
                    (stage,pct)->update(stage,35+(int)(pct*0.60))
                );

                update("Đang lưu MP4 và phụ đề...",97);
                File outDir=getExternalFilesDir(Environment.DIRECTORY_MOVIES);
                if(outDir==null) outDir=new File(getFilesDir(),"Movies");
                if(!outDir.exists()&&!outDir.mkdirs()) throw new IOException("Không tạo được thư mục lưu video");
                String stamp=new SimpleDateFormat("yyyyMMdd_HHmmss",Locale.US).format(new Date());
                File mp4=new File(outDir,"BON_TURBOSCRIBE_"+stamp+".mp4");
                File subOut=new File(outDir,"BON_TURBOSCRIBE_"+stamp+".srt");
                copy(result.mp4,mp4); copy(translated,subOut);
                File finalOut=mp4;
                runOnUiThread(()->{
                    progress.setProgress(100);
                    status.setText("HOÀN TẤT\nVideo: "+finalOut.getAbsolutePath());
                    start.setEnabled(true);
                    new AlertDialog.Builder(this).setTitle("Đã tạo video")
                        .setMessage("Đã dùng bản dịch TurboScribe để lồng tiếng Korva.\n\n"+finalOut.getAbsolutePath())
                        .setPositiveButton("OK",(d,w)->finish()).show();
                });
            } catch(Exception ex) {
                String message=ex.getMessage()==null?ex.toString():ex.getMessage();
                runOnUiThread(()->{status.setText("Lỗi: "+message);start.setEnabled(true);});
            }
        },"bon-turboscribe-import").start();
    }

    private void update(String message,int pct) {
        runOnUiThread(()->{status.setText(message);progress.setProgress(Math.max(0,Math.min(100,pct)));});
    }
    private String readUri(Uri uri)throws Exception {
        try(InputStream in=getContentResolver().openInputStream(uri);
            ByteArrayOutputStream out=new ByteArrayOutputStream()) {
            if(in==null) throw new IOException("Không mở được tệp SRT");
            byte[] b=new byte[8192]; int n;
            while((n=in.read(b))>0) out.write(b,0,n);
            byte[] bytes=out.toByteArray();
            String text=new String(bytes,Charset.forName("UTF-8"));
            if(text.indexOf('\uFFFD')>=0) text=new String(bytes,Charset.forName("UTF-16"));
            return text.replace("\uFEFF","").replace("\r\n","\n").replace('\r','\n');
        }
    }
    private void writeUtf8(File f,String value)throws Exception {
        try(Writer w=new OutputStreamWriter(new FileOutputStream(f),Charset.forName("UTF-8"))){w.write(value);}
    }
    private void copy(File a,File b)throws Exception {
        try(InputStream in=new FileInputStream(a);OutputStream out=new FileOutputStream(b)){
            byte[] buf=new byte[65536];int n;while((n=in.read(buf))>0)out.write(buf,0,n);
        }
    }
}
'''.replace("__PACKAGE__", package)
import_file=activity.parent/"TurboScribeImportActivity.java"
import_file.write_text(java)

manifest=manifests[0]
xml=manifest.read_text()
entry='        <activity android:name="'+package+'.TurboScribeImportActivity" android:exported="false" />'
if "TurboScribeImportActivity" not in xml:
    if "</application>" not in xml: raise SystemExit("Manifest application closing tag missing")
    xml=xml.replace("</application>",entry+"\n    </application>",1)
    manifest.write_text(xml)

print("Added TurboScribe translated-SRT import into Korva/FFmpeg render pipeline.")

# Trigger CI after wiring the patch into the workflow.
