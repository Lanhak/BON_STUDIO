const GROQ_API = "https://api.groq.com/openai/v1/chat/completions";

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

  const groqKey = process.env.GROQ_API_KEY;
  if (!groqKey) {
    return res.status(503).json({
      error: "server_not_configured",
      detail: "GROQ_API_KEY is missing. Add it to Vercel Environment Variables."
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

  const languageNames = {
    auto: "the detected source language",
    zh: "Chinese",
    en: "English",
    ja: "Japanese",
    ko: "Korean"
  };
  const model = process.env.GROQ_MODEL || "qwen/qwen3.8-27b";
  const systemPrompt = [
    "You are a professional movie and dialogue translator.",
    "Translate the supplied dialogue into natural, fluent Vietnamese.",
    "Preserve meaning, character intent, emotion, names, and conversational tone.",
    "Keep the translation concise enough for subtitles, but never omit meaningful content.",
    "Do not explain, add notes, add quotation marks, or repeat the source text.",
    "Return only the Vietnamese translation."
  ].join(" ");

  const userPrompt = [
    `Source language: ${languageNames[sourceLanguage]}.`,
    context ? `Previous dialogue for context: ${context.slice(0, 4000)}` : "",
    "Dialogue to translate:",
    text
  ].filter(Boolean).join("\n\n");

  try {
    const upstream = await fetch(GROQ_API, {
      method: "POST",
      headers: {
        "Authorization": `Bearer ${groqKey}`,
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        model,
        temperature: 0.2,
        messages: [
          { role: "system", content: systemPrompt },
          { role: "user", content: userPrompt }
        ]
      })
    });

    const raw = await upstream.text();
    let data;
    try { data = JSON.parse(raw); } catch { data = { raw }; }

    if (!upstream.ok) {
      return res.status(upstream.status === 429 ? 429 : 502).json({
        error: upstream.status === 429 ? "groq_rate_limit" : "groq_error",
        provider_status: upstream.status,
        detail: data
      });
    }

    const translation = data &&
      data.choices &&
      data.choices[0] &&
      data.choices[0].message &&
      typeof data.choices[0].message.content === "string"
        ? data.choices[0].message.content.trim()
        : "";

    if (!translation) {
      return res.status(502).json({ error: "invalid_model_response", detail: data });
    }

    return res.status(200).json({
      translation,
      source_language: sourceLanguage,
      target_language: "vi",
      provider: "groq",
      model
    });
  } catch (error) {
    return res.status(502).json({ error: "upstream_unreachable", detail: error.message });
  }
};

module.exports.config = { maxDuration: 120 };
