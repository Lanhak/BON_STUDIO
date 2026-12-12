from pathlib import Path

root = Path("source")
matches = list(root.rglob("KorvaTtsEngine.java"))
if len(matches) != 1:
    raise SystemExit(f"Expected one KorvaTtsEngine.java, found {len(matches)}")
p = matches[0]
s = p.read_text()

old = '''        duration=env.createSession(new File(onnx,"duration_predictor.onnx").getAbsolutePath(),opt);
        encoder=env.createSession(new File(onnx,"text_encoder.onnx").getAbsolutePath(),opt);
        estimator=env.createSession(new File(onnx,"vector_estimator.onnx").getAbsolutePath(),opt);
        vocoder=env.createSession(new File(onnx,"vocoder.onnx").getAbsolutePath(),opt);'''
new = '''        File vectorModel=new File(onnx,"vector_estimator.onnx");
        try {
            estimator=env.createSession(vectorModel.getAbsolutePath(),opt);
        } catch(Exception modelError) {
            // A truncated/HTML/corrupt download can pass the old size-only check.
            // Remove it and any partial download so ModelInstaller can fetch it again.
            if(vectorModel.exists()) vectorModel.delete();
            File partial=new File(onnx,"vector_estimator.onnx.part");
            if(partial.exists()) partial.delete();
            throw new IOException("Model Korva vector_estimator.onnx bị hỏng hoặc tải chưa đầy đủ. Đã xóa tệp lỗi; hãy vào Cài đặt và tải lại model Korva.",modelError);
        }
        duration=env.createSession(new File(onnx,"duration_predictor.onnx").getAbsolutePath(),opt);
        encoder=env.createSession(new File(onnx,"text_encoder.onnx").getAbsolutePath(),opt);
        vocoder=env.createSession(new File(onnx,"vocoder.onnx").getAbsolutePath(),opt);'''
if old not in s:
    raise SystemExit("Korva session creation block not found; refusing unsafe patch")
p.write_text(s.replace(old, new, 1))
print("Patched Korva: detect invalid vector_estimator ONNX, delete corrupt model/partial, show re-download instruction.")
