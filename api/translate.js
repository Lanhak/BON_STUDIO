const RUNPOD_API = "https://api.runpod.ai/v2";

module.exports = async function handler(req, res) {
  if (req.method !== "POST") {
    res.setHeader("Allow", "POST");
    return res.status(405).json({ error: "method_not_allowed" });
  }

  const expectedKey = process.env.BON_API_KEY;
  if (!expectedKey) {
    return res.status(503).json({ error: "server_not_configured", detail: "BON_API_KEY is missing" });
  }
  const auth = req.headers.authorization || "";
  if (auth !== `Bearer ${expectedKey}`) {
    return res.status(401).json({ error: "unauthorized" });
  }

  const endpointId = process.env.RUNPOD_ENDPOINT_ID;
  const runpodKey = process.env.RUNPOD_API_KEY;
  if (!endpointId || !runpodKey) {
    return res.status(503).json({ error: "server_not_configured", detail: "RunPod environment variables are missing" });
  }

  const body = req.body || {};
  const text = typeof body.text === "string" ? body.text.trim() : "";
  const sourceLanguage = typeof body.source_language === "string" ? body.source_language : "auto";
  const context = typeof body.context === "string" ? body.context : "";

  if (!text) return res.status(400).json({ error: "text_required" });
  if (text.length > 12000) return res.status(413).json({ error: "text_too_long", max_chars: 12000 });
  if (!["auto", "zh", "en", "ja", "ko"].includes(sourceLanguage)) {
    return res.status(400).json({ error: "unsupported_source_language" });
  }

  try {
    const upstream = await fetch(`${RUNPOD_API}/${encodeURIComponent(endpointId)}/runsync`, {
      method: "POST",
      headers: {
        "Authorization": `Bearer ${runpodKey}`,
        "Content-Type": "application/json"
      },
      body: JSON.stringify({ input: { text, source_language: sourceLanguage, context } })
    });

    const raw = await upstream.text();
    let data;
    try { data = JSON.parse(raw); } catch { data = { raw }; }

    if (!upstream.ok) {
      return res.status(502).json({ error: "inference_provider_error", provider_status: upstream.status, detail: data });
    }
    if (data.status && data.status !== "COMPLETED") {
      return res.status(502).json({ error: "inference_not_completed", status: data.status, detail: data });
    }

    const output = data.output || data;
    const translation = typeof output === "string" ? output : output.translation;
    if (!translation || typeof translation !== "string") {
      return res.status(502).json({ error: "invalid_model_response", detail: data });
    }
    return res.status(200).json({
      translation: translation.trim(),
      source_language: sourceLanguage,
      target_language: "vi",
      provider: "runpod",
      model: "tencent/Hy-MT2-1.8B-2Bit-GGUF"
    });
  } catch (error) {
    return res.status(502).json({ error: "upstream_unreachable", detail: error.message });
  }
};

module.exports.config = { maxDuration: 300 };
