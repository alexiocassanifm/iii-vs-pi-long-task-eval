#!/usr/bin/env python3
"""Logging proxy for e20: one log line per request, same generation parameters for both harnesses, optional faults.

Built on evals/proxy/logproxy.py (same fields). On every POST /v1/chat/completions it removes max_completion_tokens,
sets max_tokens and chat_template_kwargs, and logs what the harness had asked for (gen_params) next to what was sent
(sent_params). Token-counting calls get the same chat_template_kwargs. A request cut by the client is logged too
(aborted: true).

Faults (L2 only, off by default), counted on the POST /v1/chat/completions received, n = 1, 2, ...:
  --mark-at N FILE   create FILE when request N arrives (the runner kills the harness when it sees it)
  --down-at N --down-s S   from request N on, answer 503 to every generation for S seconds
"""
import argparse, json, sys, time
from pathlib import Path
from aiohttp import web, ClientSession, ClientTimeout, ClientError

sys.path.insert(0, str(Path(__file__).resolve().parent))
from logproxy import HOP, harvest, summarize_request  # noqa: E402

GEN = "/v1/chat/completions"


def make_app(a):
    app = web.Application(client_max_size=64 * 1024 * 1024)
    logf = open(a.log, "a", buffering=1)
    st = dict(n=0, down_until=None)
    kwargs = json.loads(a.template_kwargs)

    async def handle(req):
        t0 = time.time()
        raw = await req.read()
        rec = dict(ts=t0, path=req.path, method=req.method)
        is_gen = req.method == "POST" and req.path == GEN
        try:
            body = json.loads(raw) if raw else None
        except ValueError:
            body = None
        if isinstance(body, dict) and req.path.startswith(GEN):
            rec.update(summarize_request(body))
            body["chat_template_kwargs"] = kwargs
            if is_gen:
                body.pop("max_completion_tokens", None)
                body["max_tokens"] = a.max_tokens
                rec["sent_params"] = dict(max_tokens=a.max_tokens, chat_template_kwargs=kwargs)
            raw = json.dumps(body).encode()
        if is_gen:
            st["n"] += 1
            rec["n"] = st["n"]
            if a.mark_at and st["n"] == int(a.mark_at[0]):
                Path(a.mark_at[1]).write_text(str(t0))
                rec["fault"] = "mark"
            if a.down_at and st["n"] == a.down_at:
                st["down_until"] = t0 + a.down_s
            if st["down_until"] and t0 < st["down_until"]:
                rec.update(fault="503", status=503, total_ms=0)
                logf.write(json.dumps(rec) + "\n")
                return web.json_response({"error": {"message": "model unavailable", "code": 503}}, status=503)
        headers = {k: v for k, v in req.headers.items() if k.lower() not in HOP}
        done, first, buf = False, None, b""
        try:
            async with ClientSession(timeout=ClientTimeout(total=None)) as s:
                async with s.request(req.method, a.upstream + req.path_qs, data=raw, headers=headers) as up:
                    rec["status"] = up.status
                    ctype = up.headers.get("content-type", "")
                    if "event-stream" in ctype:
                        resp = web.StreamResponse(status=up.status, headers={"content-type": ctype})
                        await resp.prepare(req)
                        async for chunk in up.content.iter_any():
                            first = first or time.time()
                            await resp.write(chunk)
                            buf += chunk
                            while b"\n" in buf:
                                line, buf = buf.split(b"\n", 1)
                                if line.startswith(b"error:") or line.startswith(b'data: {"error"'):
                                    rec["error_body"] = line[:4096].decode("utf-8", errors="replace")
                                if line.startswith(b"data:") and line[5:].strip() not in (b"", b"[DONE]"):
                                    try:
                                        harvest(json.loads(line[5:]), rec)
                                    except ValueError:
                                        pass
                        rec["ttfb_ms"] = round(((first or time.time()) - t0) * 1000)
                        await resp.write_eof()
                    else:
                        data = await up.read()
                        if up.status >= 400:
                            rec["error_body"] = data[:4096].decode("utf-8", errors="replace")
                        try:
                            harvest(json.loads(data), rec)
                        except ValueError:
                            pass
                        resp = web.Response(status=up.status, body=data,
                                            headers={"content-type": ctype or "application/json"})
            done = True
            return resp
        except ClientError as e:
            rec["upstream_error"] = repr(e)[:500]
            done = True
            return web.json_response({"error": {"message": "upstream unreachable", "code": 502}}, status=502)
        finally:
            if not done and not rec.get("finish_reason"):  # iii hangs up right after the last chunk
                rec["aborted"] = True
            rec["total_ms"] = round((time.time() - t0) * 1000)
            logf.write(json.dumps(rec) + "\n")

    app.router.add_route("*", "/{tail:.*}", handle)
    return app


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--upstream", default="http://127.0.0.1:8080")
    p.add_argument("--port", type=int, default=8081)
    p.add_argument("--log", required=True)
    p.add_argument("--max-tokens", type=int, default=8192)
    p.add_argument("--template-kwargs", default='{"enable_thinking": false}')
    p.add_argument("--mark-at", nargs=2, metavar=("N", "FILE"))
    p.add_argument("--down-at", type=int)
    p.add_argument("--down-s", type=float, default=60)
    a = p.parse_args()
    # handler_cancellation: a client that goes away must also stop the generation on llama-server's single slot
    web.run_app(make_app(a), host="127.0.0.1", port=a.port, handler_cancellation=True, print=None)
