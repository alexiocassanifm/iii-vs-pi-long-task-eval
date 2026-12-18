#!/usr/bin/env python3
"""Proxy di logging tra harness e llama-server, uguale per tutti gli harness.

    pip install aiohttp
    python3 logproxy.py --upstream http://127.0.0.1:8080 --port 8081 --log runs/<run_id>/proxy.jsonl

Gli harness puntano a http://<host>:8081/v1 (da Docker: http://host.docker.internal:8081/v1).
Per ogni richiesta scrive una riga JSON con: endpoint, modello, temperatura chiesta,
numero di messaggi e di tool definiti, caratteri del system prompt, token di prompt e
output, token in cache, tempi di prefill e decode (campo `timings` di llama-server),
latenza totale, stato HTTP. Non salva il testo dei messaggi, salvo --keep-text.
Con --force-temperature sovrascrive la temperatura di tutte le richieste.
Registra anche i parametri di generazione che l'harness manda (max_tokens, reasoning_effort, thinking...) per le
sonde di parità. Con --upstream-key-env NOME, per un upstream cloud, sostituisce la chiave dell'harness (un segnaposto
nel container) con quella della variabile NOME dell'host, sia in Authorization sia in x-api-key: la chiave vera non
entra mai nel container né nei log.
"""
import argparse, json, os, time
from aiohttp import web, ClientSession, ClientTimeout

HOP = {"host", "content-length", "transfer-encoding", "connection", "accept-encoding"}


def summarize_request(body):
    msgs = body.get("messages") or body.get("input") or []
    sys_chars = 0
    if isinstance(msgs, list):
        for m in msgs:
            if isinstance(m, dict) and m.get("role") in ("system", "developer"):
                c = m.get("content")
                sys_chars += len(c) if isinstance(c, str) else len(json.dumps(c))
    if isinstance(body.get("instructions"), str):
        sys_chars += len(body["instructions"])
    return dict(model=body.get("model"), temperature=body.get("temperature"),
                stream=bool(body.get("stream")), n_messages=len(msgs) if isinstance(msgs, list) else None,
                n_tools=len(body.get("tools") or []), system_chars=sys_chars,
                gen_params={k: body[k] for k in GEN_KEYS if k in body})


GEN_KEYS = ("max_tokens", "max_completion_tokens", "max_output_tokens", "reasoning_effort", "reasoning", "thinking",
            "output_config", "top_p", "top_k", "chat_template_kwargs", "parallel_tool_calls")


def harvest(obj, rec):
    """Prende usage e timings da una risposta o da un chunk SSE."""
    if not isinstance(obj, dict):
        return
    u = obj.get("usage") or (obj.get("response") or {}).get("usage") or (obj.get("message") or {}).get("usage")
    if isinstance(u, dict):
        # Anthropic streams usage in parts (message_start, then message_delta): keep what each part gives.
        for dst, srcs in (("prompt_tokens", ("prompt_tokens", "input_tokens")),
                          ("completion_tokens", ("completion_tokens", "output_tokens"))):
            for k in srcs:
                if u.get(k) is not None:
                    rec[dst] = u[k]
                    break
        det = u.get("prompt_tokens_details") or u.get("input_tokens_details") or {}
        if det.get("cached_tokens") is not None:
            rec["cached_tokens"] = det["cached_tokens"]
        for k in ("prompt_cache_hit_tokens", "prompt_cache_miss_tokens", "cache_read_input_tokens",
                  "cache_creation_input_tokens"):
            if u.get(k) is not None:
                rec[k] = u[k]
        rd = (u.get("completion_tokens_details") or u.get("output_tokens_details") or {}).get("reasoning_tokens")
        if rd is not None:
            rec["reasoning_tokens"] = rd
    t = obj.get("timings")
    if isinstance(t, dict):
        for k in ("prompt_n", "prompt_ms", "predicted_n", "predicted_ms", "cache_n"):
            if k in t:
                rec[k] = t[k]
    for ch in obj.get("choices") or []:
        msg = ch.get("message") or ch.get("delta") or {}
        if msg.get("tool_calls"):
            rec["tool_calls"] = rec.get("tool_calls", 0) + (len(msg["tool_calls"]) if "message" in ch else 0)
        if ch.get("finish_reason"):
            rec["finish_reason"] = ch["finish_reason"]


def make_app(a):
    app = web.Application(client_max_size=64 * 1024 * 1024)
    logf = open(a.log, "a", buffering=1)

    async def handle(req):
        t0 = time.time()
        raw = await req.read()
        rec = dict(ts=t0, path=req.path, method=req.method)
        body = None
        if raw and "json" in req.headers.get("content-type", ""):
            try:
                body = json.loads(raw)
            except ValueError:
                body = None
        if isinstance(body, dict):
            rec.update(summarize_request(body))
            if a.force_temperature is not None:
                rec["temperature_forced"] = a.force_temperature
                body["temperature"] = a.force_temperature
                raw = json.dumps(body).encode()
            if a.keep_text:
                rec["request"] = body
        headers = {k: v for k, v in req.headers.items() if k.lower() not in HOP}
        if a.upstream_key_env:
            key = os.environ[a.upstream_key_env]
            headers = {k: v for k, v in headers.items() if k.lower() not in ("authorization", "x-api-key")}
            headers["Authorization"] = f"Bearer {key}"
            headers["x-api-key"] = key
        async with ClientSession(timeout=ClientTimeout(total=None)) as s:
            async with s.request(req.method, a.upstream + req.path_qs, data=raw, headers=headers) as up:
                rec["status"] = up.status
                ctype = up.headers.get("content-type", "")
                if "event-stream" in ctype:
                    resp = web.StreamResponse(status=up.status, headers={"content-type": ctype})
                    await resp.prepare(req)
                    buf, first = b"", None
                    async for chunk in up.content.iter_any():
                        if first is None:
                            first = time.time()
                        await resp.write(chunk)
                        buf += chunk
                        while b"\n" in buf:
                            line, buf = buf.split(b"\n", 1)
                            if line.startswith(b"data:") and line[5:].strip() not in (b"", b"[DONE]"):
                                try:
                                    o = json.loads(line[5:])
                                    if any(c.get("delta", {}).get("tool_calls") for c in o.get("choices") or []):
                                        rec["tool_call_chunks"] = rec.get("tool_call_chunks", 0) + 1
                                    harvest(o, rec)
                                except ValueError:
                                    pass
                    rec["ttfb_ms"] = round(((first or time.time()) - t0) * 1000)
                    await resp.write_eof()
                else:
                    data = await up.read()
                    if up.status >= 400:
                        # Keep the upstream error text (e.g. context overflow on HTTP 500), capped at 4 KB.
                        rec["error_body"] = data[:4096].decode("utf-8", errors="replace")
                    try:
                        harvest(json.loads(data), rec)
                    except ValueError:
                        pass
                    resp = web.Response(status=up.status, body=data, headers={"content-type": ctype or "application/json"})
        rec["total_ms"] = round((time.time() - t0) * 1000)
        logf.write(json.dumps(rec) + "\n")
        return resp

    app.router.add_route("*", "/{tail:.*}", handle)
    return app


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--upstream", default="http://127.0.0.1:8080")
    p.add_argument("--port", type=int, default=8081)
    p.add_argument("--host", default="0.0.0.0")
    p.add_argument("--log", default="proxy.jsonl")
    p.add_argument("--force-temperature", type=float)
    p.add_argument("--keep-text", action="store_true")
    p.add_argument("--upstream-key-env", help="host env var whose value replaces the harness's key upstream")
    a = p.parse_args()
    if a.upstream_key_env and not os.environ.get(a.upstream_key_env):
        p.error(f"{a.upstream_key_env} is not set")
    web.run_app(make_app(a), host=a.host, port=a.port)
