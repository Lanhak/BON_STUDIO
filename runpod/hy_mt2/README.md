# BON AI — RunPod worker for Hy-MT2

This worker runs Tencent Hy-MT2 1.8B 2-bit GGUF with the llama.cpp STQ support branch used by the existing BON deployment attempt.

## Build and publish

Build the image from this directory and push it to a container registry accessible to RunPod:

```bash
docker build -t YOUR_REGISTRY/bon-hy-mt2:latest .
docker push YOUR_REGISTRY/bon-hy-mt2:latest
```

Create a RunPod Serverless **queue** endpoint using that image. Configure a network volume mounted at `/runpod-volume` so the Hugging Face and llama.cpp model caches persist. Set worker GPU memory according to the model and context requirements. Start with one worker and a low maximum worker count to control spend.

The worker accepts:
```json
{"input":{"text":"你好","source_language":"zh","context":""}}
```
and returns:
```json
{"translation":"Xin chào","source_language":"zh","target_language":"vi"}
```

The first worker start downloads the model and can take several minutes. Subsequent starts can reuse the mounted cache.

## Vercel gateway

Deploy the repository root to Vercel. Add these **Production** environment variables:

- `BON_API_KEY`: a long random secret used by BON STUDIO to authenticate requests to the gateway.
- `RUNPOD_API_KEY`: RunPod API key.
- `RUNPOD_ENDPOINT_ID`: the Serverless endpoint ID.

Redeploy after setting variables. Test `GET /api/health`, then `POST /api/translate` with JSON `{"text":"你好","source_language":"zh"}` and header `Authorization: Bearer YOUR_BON_API_KEY`.

Do not put RunPod credentials in the Android app. Only the gateway key is used by the app; it is still extractable from a modified APK, so treat it as an app-level access gate, not strong user identity or abuse protection.

## Important

- This is an infrastructure scaffold, not a deployed endpoint. A RunPod account, GPU endpoint, container registry, Vercel project, and their secrets are required.
- GPU time and persistent storage may incur charges. Keep the endpoint at zero minimum workers when idle if cost is the priority; this increases cold-start latency.
- The gateway currently uses RunPod's synchronous `/runsync` endpoint. Keep each translation chunk short. Vercel Function execution limits can still cause timeouts; long-form video translation should use an async submit/status flow.
