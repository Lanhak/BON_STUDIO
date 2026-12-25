const { randomUUID } = require("node:crypto");

const json = (res, status, body) => {
  res.status(status);
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  return res.json(body);
};
const trace = () => randomUUID();
const geminiApiKey = () => process.env.GEMINI_API_KEY || process.env.gemini_api_key;

module.exports = async function handler(req, res) {
  if (req.method === "GET") {
    return json(res, 200, {
      ok: true,
      services: {
        gemini: Boolean(geminiApiKey()),
        pixverse: Boolean(process.env.PIXVERSE_API_KEY),
        pixverseUserKeySupported: true
      },
      model: process.env.GEMINI_MODEL || "gemini-3.8-flash",
      videoProvider: "PixVerse", videoModel: "v7"
    });
  }
  if (req.method !== "POST") {
    res.setHeader("Allow", "GET, POST");
    return json(res, 405, { error: "Method not allowed" });
  }

  const { action } = req.body || {};

  try {
    if (action === "script") {
      if (!geminiApiKey()) return json(res, 503, { error: "Chưa cấu hình gemini_api_key hoặc GEMINI_API_KEY trong Vercel Environment Variables." });
      const { project, episodeNumber = 1 } = req.body || {};
      if (!project || !project.story) return json(res, 400, { error: "Thiếu dữ liệu dự án hoặc ý tưởng truyện." });
      const model = process.env.GEMINI_MODEL || "gemini-3.8-flash";
      const prompt = `Bạn là biên kịch và đạo diễn phim ngắn Trung Quốc. Viết riêng tập số ${episodeNumber} cho series sau. Bảo đảm logic nối tiếp, không tự ý đổi tên/ngoại hình nhân vật. Thể loại: ${project.genre || "Drama"}. Tên phim: ${project.title || "Untitled"}. Ý tưởng tổng: ${project.story}. Nhân vật cố định: ${JSON.stringify(project.characters || [])}. Tổng số tập: ${project.totalEpisodes || 1}. Thời lượng mục tiêu: ${project.duration || "3-5 phút"}. Hình ảnh: ${project.look || "Photorealistic Chinese drama"}. Khung hình: ${project.ratio || "9:16"}. Âm thanh: lời thoại tiếng Trung phổ thông, phân vai nam/nữ theo nhân vật; kèm bản dịch tiếng Việt. Tạo 12-24 cảnh ngắn có hành động quay được, lời thoại tự nhiên, mở đầu có hook và kết tập có cliffhanger. Chỉ trả JSON hợp lệ, không markdown, theo schema: {"episodeNumber":number,"title":string,"summary":string,"hook":string,"cliffhanger":string,"scenes":[{"sceneNumber":number,"duration":number,"location":string,"shot":string,"action":string,"videoPrompt":string,"dialogue":[{"character":string,"gender":"male|female|unknown","zh":"...","vi":"..."}]}]}. Mỗi videoPrompt viết tiếng Anh, mô tả shot/camera/acting/lighting, tránh chữ trên hình, giữ nguyên thiết kế nhân vật.`;
      const upstream = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(model)}:generateContent`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "x-goog-api-key": geminiApiKey() },
        body: JSON.stringify({
          contents: [{ role: "user", parts: [{ text: prompt }] }],
          generationConfig: { responseMimeType: "application/json", temperature: 0.85, maxOutputTokens: 12000 }
        })
      });
      const raw = await upstream.json().catch(() => ({}));
      if (!upstream.ok) return json(res, upstream.status, { error: raw.error?.message || "Gemini request failed", provider: "gemini" });
      const text = raw.candidates?.[0]?.content?.parts?.map(p => p.text || "").join("") || "";
      if (!text) return json(res, 502, { error: "Gemini trả về nội dung rỗng." });
      let episode;
      try { episode = JSON.parse(text.replace(/^```(?:json)?/i, "").replace(/```$/i, "").trim()); }
      catch { return json(res, 502, { error: "AI trả về JSON không hợp lệ.", raw: text.slice(0, 4000) }); }
      return json(res, 200, { ok: true, episode, model });
    }

    if (action === "video-create") {
      const pixverseKey = String(req.body?.apiKey || process.env.PIXVERSE_API_KEY || "").trim();
      if (!pixverseKey) return json(res, 400, { error: "Hãy nhập PixVerse API Key trong giao diện trước khi tạo video." });
      const { prompt, ratio = "9:16", duration = 6, model = "v7", quality = "720p", generateAudio = true } = req.body || {};
      const seconds = Number(duration);
      if (typeof prompt !== "string" || prompt.trim().length < 3) return json(res, 400, { error: "Hãy nhập chủ đề hoặc mô tả video (ít nhất 3 ký tự)." });
      const validDuration = model === "v7" ? Number.isInteger(seconds) && seconds >= 3 && seconds <= 60
        : ["v6", "v6-max"].includes(model) ? Number.isInteger(seconds) && seconds >= 1 && seconds <= 15 : false;
      if (!validDuration) return json(res, 400, { error: "Thời lượng không hợp lệ với model đã chọn." });
      const upstream = await fetch("https://app-api.pixverse.ai/openapi/v2/video/text/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json", "API-KEY": pixverseKey, "Ai-trace-id": trace() },
        body: JSON.stringify({ prompt: prompt.trim(), aspect_ratio: ratio, duration: seconds, model, quality, seed: 0, ...(model === "v7" ? { generate_audio_switch: Boolean(generateAudio) } : {}) })
      });
      const raw = await upstream.json().catch(() => ({}));
      if (!upstream.ok || raw.ErrCode !== 0) return json(res, upstream.status || 502, { error: raw.ErrMsg || "PixVerse request failed", code: raw.ErrCode });
      return json(res, 200, { ok: true, videoId: raw.Resp?.video_id, credits: raw.Resp?.credits ?? null, provider: "PixVerse" });
    }

    if (action === "video-status") {
      const pixverseKey = String(req.body?.apiKey || process.env.PIXVERSE_API_KEY || "").trim();
      if (!pixverseKey) return json(res, 400, { error: "Hãy nhập PixVerse API Key để kiểm tra video." });
      const id = String(req.body?.videoId || "").trim();
      if (!/^\d+$/.test(id)) return json(res, 400, { error: "videoId không hợp lệ." });
      const upstream = await fetch(`https://app-api.pixverse.ai/openapi/v2/video/result/${encodeURIComponent(id)}`, {
        headers: { "API-KEY": pixverseKey, "Ai-trace-id": trace() }
      });
      const raw = await upstream.json().catch(() => ({}));
      if (!upstream.ok || raw.ErrCode !== 0) return json(res, upstream.status || 502, { error: raw.ErrMsg || "Không lấy được trạng thái PixVerse." });
      const r = raw.Resp || {};
      return json(res, 200, { ok: true, status: r.status, url: r.url || null, duration: r.duration || null, credits: r.credits ?? null });
    }

    return json(res, 400, { error: "Action không được hỗ trợ." });
  } catch (error) {
    return json(res, 500, { error: error?.message || "Internal server error" });
  }
}
