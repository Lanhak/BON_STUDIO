from pathlib import Path

root = Path("source")
render = next(root.rglob("DubbingRenderPipeline.java"))
mixer = next(root.rglob("DubbingAudioMixer.java"))

render.write_text(r'''package com.bon.studio.engine;

import android.content.Context;
import android.net.Uri;
import java.io.*;
import java.util.*;

/** Render dialogue on the source timeline without silently clipping speech. */
public final class DubbingRenderPipeline {
    public static final class RenderResult {
        public final File mp4, mixedWav;
        RenderResult(File m, File w) { mp4=m; mixedWav=w; }
    }
    private static final float MIN_KORVA_SPEED = 0.90f;
    private static final float MAX_GENTLE_SPEED = 1.25f;
    private static final float LAST_RESORT_SPEED = 1.25f;
    private static final long SAFETY_GAP_MS = 80L;
    private DubbingRenderPipeline() {}

    public static RenderResult render(Context context, Uri original,
            DubbingPrepPipeline.Result prep, String voice, float originalVolume,
            DubbingPrepPipeline.Progress progress) throws Exception {
        return render(context,original,prep,voice,originalVolume,"vi",progress);
    }

    public static RenderResult render(Context context, Uri original,
            DubbingPrepPipeline.Result prep, String voice, float originalVolume,
            String targetLanguage, DubbingPrepPipeline.Progress progress) throws Exception {
        if (!ModelInstaller.isKorvaInstalled(context))
            throw new IOException("Model Korva chưa được tải đầy đủ trong Cài đặt");
        if (prep==null || prep.segments==null || prep.segments.isEmpty())
            throw new IOException("Không có lời thoại đã dịch để lồng tiếng");

        File voicesDir=new File(prep.workDir,"voice_parts");
        if(!voicesDir.mkdirs()&&!voicesDir.isDirectory())
            throw new IOException("Không tạo được thư mục giọng đọc");

        long sourceDurationMs;
        try(PcmWav src=new PcmWav(prep.sourceWav)) {
            sourceDurationMs=src.samples()*1000L/src.sampleRate;
        }
        if(sourceDurationMs<=0) throw new IOException("Không xác định được thời lượng âm thanh gốc");

        ArrayList<File> voiceFiles=new ArrayList<>();
        ArrayList<DialogueSegmenter.Segment> timeline=new ArrayList<>();
        try(KorvaTtsEngine tts=new KorvaTtsEngine(context,voice)) {
            int i=0, outputIndex=0;
            while(i<prep.segments.size()) {
                DialogueSegmenter.Segment first=prep.segments.get(i);
                if(first.translatedText==null||first.translatedText.trim().isEmpty())
                    throw new IOException("Đoạn "+(i+1)+" chưa có bản dịch");

                long start=Math.max(0,first.startMs);
                StringBuilder spoken=new StringBuilder(first.translatedText.trim());
                int last=i;
                File part=new File(voicesDir,String.format(Locale.US,"voice_%05d.wav",++outputIndex));
                float speed=1.0f;
                boolean fitted=false;

                while(!fitted) {
                    long nextStart=(last+1<prep.segments.size())
                            ? Math.max(start,prep.segments.get(last+1).startMs)
                            : sourceDurationMs;
                    long boundary=Math.min(sourceDurationMs,Math.max(start,nextStart-SAFETY_GAP_MS));
                    long availableMs=boundary-start;
                    if(availableMs<=0)
                        throw new IOException("Không còn khoảng thời gian để đặt lời thoại cuối video.");

                    if(part.exists()) part.delete();
                    tts.synthesizeToWav(spoken.toString(),part,speed,16,targetLanguage);
                    long actualMs=wavDurationMs(part);
                    if(actualMs<=availableMs) {
                        fitted=true;
                        break;
                    }

                    if(speed<MAX_GENTLE_SPEED) {
                        float needed=(float)(actualMs/(double)availableMs*1.015);
                        float adjusted=Math.min(MAX_GENTLE_SPEED,Math.max(1.04f,needed));
                        if(adjusted>speed+0.005f) {
                            speed=adjusted;
                            continue;
                        }
                    }

                    if(speed<LAST_RESORT_SPEED) {
                        speed=LAST_RESORT_SPEED;
                        continue;
                    }
                    long requiredShiftMs=Math.max(1,actualMs-availableMs+20L);
                    if(last+1>=prep.segments.size()) {
                        // Move the final cue earlier to fit inside the original video,
                        // cascading earlier only the preceding voices that would overlap.
                        long newStart=sourceDurationMs-actualMs-20L;
                        if(newStart>=0 && newStart<start) {
                            long cascadeStart=newStart;
                            boolean scheduleOk=true;
                            for(int p=voiceFiles.size()-1;p>=0;p--) {
                                DialogueSegmenter.Segment old=timeline.get(p);
                                long duration=wavDurationMs(voiceFiles.get(p));
                                long latestStart=cascadeStart-SAFETY_GAP_MS-duration;
                                if(old.startMs>latestStart) {
                                    if(latestStart<0) { scheduleOk=false; break; }
                                    DialogueSegmenter.Segment moved=new DialogueSegmenter.Segment(
                                            latestStart,old.endMs,old.translatedText);
                                    moved.translatedText=old.translatedText;
                                    timeline.set(p,moved);
                                    cascadeStart=latestStart;
                                } else {
                                    break;
                                }
                            }
                            if(scheduleOk) {
                                start=newStart;
                                continue;
                            }
                        }
                    }
                    // For non-final cues, use only the genuine silence immediately before them.
                    long previousEndMs=0;
                    if(!voiceFiles.isEmpty()) {
                        int prev=voiceFiles.size()-1;
                        previousEndMs=timeline.get(prev).startMs+wavDurationMs(voiceFiles.get(prev));
                    }
                    long earliestStartMs=previousEndMs+SAFETY_GAP_MS;
                    long shiftRoomMs=Math.max(0,start-earliestStartMs);
                    if(shiftRoomMs>0) {
                        long shiftMs=Math.min(shiftRoomMs,requiredShiftMs);
                        start-=shiftMs;
                        continue;
                    }
                    throw new IOException("Không thể đặt trọn lời thoại đoạn "+(i+1)+
                            ": cần "+actualMs+" ms, còn "+availableMs+
                            " ms ngay cả ở tốc độ tối đa 1.25x. Không cắt cụt lời; hãy rút gọn câu dịch.");
                }

                DialogueSegmenter.Segment scheduled =
                        new DialogueSegmenter.Segment(start,prep.segments.get(last).endMs,spoken.toString());
                scheduled.translatedText=spoken.toString();
                timeline.add(scheduled);
                voiceFiles.add(part);
                i=last+1;
                if(progress!=null) {
                    int pct=5+(int)(45.0*i/prep.segments.size());
                    String detail=speed>1.001f?" · tốc độ "+String.format(Locale.US,"%.2fx",speed):"";
                    progress.onProgress("Korva tạo giọng "+i+"/"+prep.segments.size()+detail,pct);
                }
            }
        }

        File mixed=new File(prep.workDir,"dub_mix_44100.wav");
        DubbingAudioMixer.mix(prep.sourceWav,voiceFiles,timeline,mixed,originalVolume,progress);
        File mp4=new File(prep.workDir,"BON_DUBBED_"+System.currentTimeMillis()+".mp4");
        Mp4MuxerEngine.mux(context,original,mixed,mp4,progress);
        if(!mp4.isFile()||mp4.length()<1024)
            throw new IOException("Không tạo được MP4 đầu ra hợp lệ");
        if(progress!=null) progress.onProgress("Hoàn tất video lồng tiếng",100);
        return new RenderResult(mp4,mixed);
    }

    private static void appendNext(StringBuilder text,DialogueSegmenter.Segment next)throws IOException {
        if(next.translatedText==null||next.translatedText.trim().isEmpty())
            throw new IOException("Đoạn "+next.startMs+" ms chưa có bản dịch");
        text.append(" ").append(next.translatedText.trim());
    }

    private static long wavDurationMs(File wav)throws IOException {
        try(PcmWav pcm=new PcmWav(wav)) {
            return pcm.samples()*1000L/pcm.sampleRate;
        }
    }
}
''')

mixer.write_text(r'''package com.bon.studio.engine;

import java.io.*;
import java.nio.*;
import java.util.*;

/** Mixes dubbing on the original timeline and keeps the source audio duration exact. */
public final class DubbingAudioMixer {
    public static final int OUTPUT_RATE=44100;
    private DubbingAudioMixer(){}

    public static void mix(File sourceWav,List<File> voiceWavs,
            List<DialogueSegmenter.Segment> segments,File output,
            float originalVolume,DubbingPrepPipeline.Progress progress)throws Exception {
        if(originalVolume<0||originalVolume>1)
            throw new IllegalArgumentException("Âm lượng gốc phải từ 0 đến 100%");
        if(voiceWavs==null||segments==null||voiceWavs.size()!=segments.size())
            throw new IOException("Timeline giọng đọc không hợp lệ");

        try(PcmWav src=new PcmWav(sourceWav);
            RandomAccessFile out=new RandomAccessFile(output,"rw")) {
            long sourceSamples=Math.max(1,Math.round(src.samples()*(double)OUTPUT_RATE/src.sampleRate));
            long bytes=sourceSamples*2L;
            if(bytes>0xffffffffL-36)
                throw new IOException("Video quá dài để xuất WAV tiêu chuẩn");
            out.setLength(0);
            PcmWav.writeHeader(out,OUTPUT_RATE,bytes);
            out.setLength(44+bytes);

            final int block=8192;
            byte[] buf=new byte[block*2];
            ByteBuffer bb=ByteBuffer.wrap(buf).order(ByteOrder.LITTLE_ENDIAN);
            for(long base=0;base<sourceSamples;base+=block) {
                int n=(int)Math.min(block,sourceSamples-base);
                bb.clear();
                for(int i=0;i<n;i++) {
                    double pos=(base+i)*(double)src.sampleRate/OUTPUT_RATE;
                    long a=(long)pos;
                    double value=0;
                    if(a<src.samples()) {
                        double frac=pos-a;
                        short s0=src.sample(a);
                        short s1=src.sample(Math.min(src.samples()-1,a+1));
                        value=(s0*(1-frac)+s1*frac)*originalVolume;
                    }
                    bb.putShort((short)clamp(value));
                }
                out.seek(44+base*2);
                out.write(buf,0,n*2);
                if(progress!=null&&base%(OUTPUT_RATE*30L)<block)
                    progress.onProgress("Đang giữ âm thanh gốc",10+(int)(20.0*base/sourceSamples));
            }

            for(int k=0;k<segments.size();k++) {
                File vf=voiceWavs.get(k);
                if(vf==null||!vf.isFile())
                    throw new IOException("Thiếu tệp giọng đọc đoạn "+(k+1));
                long startMs=Math.max(0,segments.get(k).startMs);
                long start=startMs*OUTPUT_RATE/1000L;
                try(PcmWav voice=new PcmWav(vf)) {
                    if(voice.sampleRate!=OUTPUT_RATE)
                        throw new IOException("Korva phải xuất âm thanh 44.1 kHz để trộn timeline");
                    long count=voice.samples();
                    long available=Math.max(0,sourceSamples-start);
                    if(count>available)
                        throw new IOException("Giọng đọc đoạn "+(k+1)+" vượt thời lượng video; từ chối cắt cụt âm thanh.");
                    if(k+1<segments.size()) {
                        long nextStart=Math.max(0,segments.get(k+1).startMs)*OUTPUT_RATE/1000L;
                        if(start+count>nextStart)
                            throw new IOException("Hai đoạn lồng tiếng bị chồng thời gian tại đoạn "+(k+1)+
                                    "; cần gộp hoặc điều chỉnh lại trước khi trộn.");
                    }

                    short[] vbuf=new short[8192];
                    byte[] obuf=new byte[8192*2];
                    ByteBuffer ob=ByteBuffer.wrap(obuf).order(ByteOrder.LITTLE_ENDIAN);
                    for(long off=0;off<count;off+=8192) {
                        int n=(int)Math.min(8192,count-off);
                        voice.readSamples(off,vbuf,n);
                        out.seek(44+(start+off)*2);
                        out.readFully(obuf,0,n*2);
                        ob.position(0);
                        for(int i=0;i<n;i++) {
                            short bg=ob.getShort();
                            ob.position(i*2);
                            ob.putShort((short)clamp(bg+vbuf[i]));
                        }
                        out.seek(44+(start+off)*2);
                        out.write(obuf,0,n*2);
                    }
                }
                if(progress!=null)
                    progress.onProgress("Đang trộn giọng đọc "+(k+1)+"/"+voiceWavs.size(),
                            30+(int)(50.0*(k+1)/Math.max(1,voiceWavs.size())));
            }
            out.getFD().sync();
        }
    }

    private static int clamp(double value) {
        return (int)Math.max(-32768,Math.min(32767,Math.round(value)));
    }
}
''')
print("Installed timing-aware renderer and exact-duration mixer.")

# Use 800 ms of silence as the dialogue split boundary (not audio deletion).
segmenter = next(root.rglob("DialogueSegmenter.java"))
segment_text = segmenter.read_text()
import re
updated, count = re.subn(
    r'(DEFAULT_SILENCE_GAP_MS\s*=\s*)1500(L?)(\s*;)',
    r'\g<1>800\g<2>\g<3>',
    segment_text,
    count=1
)
if count != 1:
    if re.search(r'DEFAULT_SILENCE_GAP_MS\s*=\s*800L?\s*;', segment_text):
        print("Dialogue silence threshold already 800 ms")
    else:
        raise SystemExit("Could not safely find DEFAULT_SILENCE_GAP_MS=1500 in DialogueSegmenter.java")
else:
    segmenter.write_text(updated)
    print("Changed dialogue silence split threshold: 1500 ms -> 800 ms")
