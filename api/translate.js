const REPLICATE_API = "https://api.replicate.com/v1";

module.exports = async function handler(req, res) {
  if (req.method !== "POST") {
    res.setHeader("Allow", "POST");
    return res.status(405).json({ error: "method_not_allowed" });
  }

  const expectedKey = process.env.BON_API_KEY;
  if (!expectedKey) {
    return res.status(503).json({ error: "server_not_configured", detail: "BON_API_KEY is missing" });
  }
  if ((req.headers.authorization || "") !== `Bearer ${expectedKey}`) {
    return res.status(401).json({ error: "unauthorized" });
  }

  const replicateToken = process.env.REPLICATE_API_TOKEN;
  const modelVersion = process.env.REPLICATE_MODEL_VERSION;
  if (!replicateToken || !modelVersion) {
    return res.status(503).json({
      error: "server_not_configured",
      detail: "REPLICATE_API_TOKEN or REPLICATE_MODEL_VERSION is missing"
    });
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
    const created = await fetch(`${REPLICATE_API}/predictions`, {
      method: "POST",
      headers: {
        "Authorization": `Bearer ${replicateToken}`,
        "Content-Type": "application/json",
        "Prefer": "wait=60"
      },
      body: JSON.stringify({
        version: `lanhak/bon_ai:${modelVersion}`,
        input: {
          text,
          source_language: sourceLanguage,
          context: context.slice(0, 4000)
        }
      })
    });

    const raw = await created.text();
    let prediction;
    try { prediction = JSON.parse(raw); } catch { prediction = { raw }; }

    if (!created.ok) {
      return res.status(502).json({
        error: "replicate_error",
        provider_status: created.status,
        detail: prediction
      });
    }

    // Replicate may return a still-running prediction after the synchronous wait.
    let current = prediction;
    const deadline = Date.now() + 220000;
    while (current.status !== "succeeded" &&
           current.status !== "failed" &&
           current.status !== "canceled" &&
           current.urls && current.urls.get &&
           Date.now() < deadline) {
      await new Promise(resolve => setTimeout(resolve, 2000));
      const polled = await fetch(current.urls.get, {
        headers: { "Authorization": `Bearer ${replicateToken}` }
      });
      const pollRaw = await polled.text();
      try { current = JSON.parse(pollRaw); }
      catch { return res.status(502).json({ error: "invalid_replicate_status", detail: pollRaw }); }
      if (!polled.ok) {
        return res.status(502).json({ error: "replicate_poll_error", provider_status: polled.status, detail: current });
      }
    }

    if (current.status !== "succeeded") {
      return res.status(502).json({
        error: "inference_not_completed",
        status: current.status || "unknown",
        detail: current.error || current
      });
    }

    const output = current.output;
    const translation = typeof output === "string"
      ? output
      : Array.isArray(output)
        ? output.join("")
        : output && typeof output.translation === "string"
          ? output.translation
          : "";

    if (!translation.trim()) {
      return res.status(502).json({ error: "invalid_model_response", detail: current });
    }

    return res.status(200).json({
      translation: translation.trim(),
      source_language: sourceLanguage,
      target_language: "vi",
      provider: "replicate",
      model: "lanhak/bon_ai"
    });
  } catch (error) {
    return res.status(502).json({ error: "upstream_unreachable", detail: error.message });
  }
};

module.exports.config = { maxDuration: 300 };
