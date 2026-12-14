module.exports = function handler(_req, res) {
  const configured = Boolean(
    process.env.BON_API_KEY &&
    process.env.GROQ_API_KEY
  );

  res.status(configured ? 200 : 503).json({
    service: "BON AI Translation Gateway",
    configured,
    provider: "Groq",
    model: process.env.GROQ_MODEL || "qwen/qwen3.8-27b",
    target_language: "vi",
    required_environment: ["BON_API_KEY", "GROQ_API_KEY"],
    note: "Groq free-tier limits apply; no Replicate prediction is used."
  });
};
