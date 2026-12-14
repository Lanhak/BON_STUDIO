module.exports = function handler(_req, res) {
  const configured = Boolean(
    process.env.BON_API_KEY &&
    process.env.REPLICATE_API_TOKEN &&
    process.env.REPLICATE_MODEL_VERSION
  );

  res.status(configured ? 200 : 503).json({
    service: "BON AI Translation Gateway",
    configured,
    provider: "Replicate",
    model: "lanhak/bon_ai",
    target_language: "vi",
    required_environment: [
      "BON_API_KEY",
      "REPLICATE_API_TOKEN",
      "REPLICATE_MODEL_VERSION"
    ]
  });
};
