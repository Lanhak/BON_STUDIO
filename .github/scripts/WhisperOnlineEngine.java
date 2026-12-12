package com.bon.studio.engine;

import android.content.Context;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.*;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

/** Groq-hosted Whisper; chunks audio to stay below the free-tier upload limit. */
public final class WhisperOnlineEngine {
    private static final int RATE=16000, CHUNK_SECONDS=600;
    private static final String MODEL="whisper-large-v3-turbo";
    private WhisperOnlineEngine() {}

    public static String transcribe(Context context,File wav,String language) throws Exception {
        if(!wav.isFile()||wav.length()<46) throw new IOException("WAV nguồn không hợp lệ");
        String key=GroqTranslator.apiKey(context);
        long dataBytes=wav.length()-44L, chunkBytes=(long)RATE*CHUNK_SECONDS*2L;
        if(dataBytes<=0||(dataBytes&1)!=0) throw new IOException("Dữ liệu WAV không hợp lệ");
        StringBuilder result=new StringBuilder();
        File chunk=new File(context.getCacheDir(),"bon_whisper_online_chunk.wav");
        try(RandomAccessFile source=new RandomAccessFile(wav,"r")) {
            source.seek(44L); long offset=0;
            while(offset<dataBytes) {
                long count=Math.min(chunkBytes,dataBytes-offset);
                try(RandomAccessFile out=new RandomAccessFile(chunk,"rw")) {
                    out.setLength(0); header(out,count);
                    byte[] b=new byte[256*1024]; long left=count;
                    while(left>0){int n=source.read(b,0,(int)Math.min(b.length,left));if(n<0)throw new EOFException("WAV bị thiếu dữ liệu");out.write(b,0,n);left-=n;}
                }
                JSONObject response=request(chunk,key,language);
                JSONArray segments=response.optJSONArray("segments");
                long baseMs=offset*1000L/(RATE*2L);
                if(segments!=null&&segments.length()>0) {
                    for(int i=0;i<segments.length();i++){
                        JSONObject seg=segments.optJSONObject(i);if(seg==null)continue;
                        String txt=seg.optString("text","").trim();if(txt.isEmpty())continue;
                        long st=baseMs+Math.max(0,Math.round(seg.optDouble("start",0)*1000));
                        long en=baseMs+Math.max(0,Math.round(seg.optDouble("end",0)*1000));
                        append(result,st,Math.max(st,en),txt);
                    }
                } else {
                    String txt=response.optString("text","").trim();
                    if(!txt.isEmpty())append(result,baseMs,baseMs+count*1000L/(RATE*2L),txt);
                }
                offset+=count;
            }
        } finally { if(chunk.exists())chunk.delete(); }
        if(result.length()==0)throw new IOException("Whisper online không trả về lời thoại");
        return result.toString();
    }

    private static void append(StringBuilder b,long start,long end,String text){
        if(b.length()>0)b.append('\n');
        b.append(start).append('\t').append(end).append('\t').append(text.replace('\n',' ').replace('\r',' ').replace('\t',' '));
    }

    private static JSONObject request(File audio,String key,String language)throws Exception{
        String boundary="BONWhisper"+Long.toHexString(System.nanoTime());
        byte[] head=("--"+boundary+"\r\nContent-Disposition: form-data; name=\"model\"\r\n\r\n"+MODEL+"\r\n"+
          "--"+boundary+"\r\nContent-Disposition: form-data; name=\"response_format\"\r\n\r\nverbose_json\r\n").getBytes(StandardCharsets.UTF_8);
        byte[] lang=new byte[0];
        if(language!=null&&!language.trim().isEmpty()&&!language.equalsIgnoreCase("auto"))
          lang=("--"+boundary+"\r\nContent-Disposition: form-data; name=\"language\"\r\n\r\n"+language.trim()+"\r\n").getBytes(StandardCharsets.UTF_8);
        byte[] fileHead=("--"+boundary+"\r\nContent-Disposition: form-data; name=\"file\"; filename=\"audio.wav\"\r\nContent-Type: audio/wav\r\n\r\n").getBytes(StandardCharsets.UTF_8);
        byte[] tail=("\r\n--"+boundary+"--\r\n").getBytes(StandardCharsets.UTF_8);
        HttpURLConnection con=(HttpURLConnection)new URL("https://api.groq.com/openai/v1/audio/transcriptions").openConnection();
        con.setRequestMethod("POST");con.setConnectTimeout(30000);con.setReadTimeout(240000);con.setDoOutput(true);
        con.setRequestProperty("Authorization","Bearer "+key);con.setRequestProperty("Content-Type","multipart/form-data; boundary="+boundary);
        con.setFixedLengthStreamingMode((long)head.length+lang.length+fileHead.length+audio.length()+tail.length);
        try(OutputStream out=new BufferedOutputStream(con.getOutputStream());InputStream in=new BufferedInputStream(new FileInputStream(audio))){
            out.write(head);out.write(lang);out.write(fileHead);byte[] b=new byte[256*1024];int n;
            while((n=in.read(b))!=-1)out.write(b,0,n);out.write(tail);out.flush();
        }
        int code=con.getResponseCode();InputStream stream=code>=200&&code<300?con.getInputStream():con.getErrorStream();
        ByteArrayOutputStream bytes=new ByteArrayOutputStream();
        if(stream!=null){byte[] b=new byte[8192];int n;while((n=stream.read(b))!=-1)bytes.write(b,0,n);stream.close();}
        String body=bytes.toString("UTF-8");con.disconnect();
        if(code<200||code>=300)throw new IOException("Whisper online HTTP "+code+": "+body);
        return new JSONObject(body);
    }
    private static void header(RandomAccessFile f,long size)throws IOException{
        f.writeBytes("RIFF");le32(f,(int)(36+size));f.writeBytes("WAVE");f.writeBytes("fmt ");le32(f,16);
        le16(f,1);le16(f,1);le32(f,RATE);le32(f,RATE*2);le16(f,2);le16(f,16);f.writeBytes("data");le32(f,(int)size);
    }
    private static void le16(RandomAccessFile f,int n)throws IOException{f.write(n&255);f.write((n>>>8)&255);}
    private static void le32(RandomAccessFile f,int n)throws IOException{le16(f,n&65535);le16(f,(n>>>16)&65535);}
}
