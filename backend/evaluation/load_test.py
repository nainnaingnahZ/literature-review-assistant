"""Concurrent load test for literature search, with live and local mock modes."""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import threading
import time
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import httpx

from metrics import percentile, write_json


QUERIES = [
    "retrieval augmented generation literature review",
    "large language model systematic review",
    "academic search reranking evaluation",
    "citation grounding factual consistency",
    "multi agent research assistant",
]


class MockHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        try:
            json.loads(body or b"{}")
            time.sleep(random.uniform(0.015, 0.045))
            payload = json.dumps({"total": 1, "items": [{"work_id": "mock:1", "title": "Mock paper"}]}).encode()
            self.send_response(200)
        except json.JSONDecodeError:
            payload = b'{"detail":"invalid json"}'
            self.send_response(400)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *_: Any) -> None:
        return


def start_mock_server() -> tuple[ThreadingHTTPServer, str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), MockHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    host, port = server.server_address
    return server, f"http://{host}:{port}/literature/search"


async def one_request(client: httpx.AsyncClient, url: str, index: int) -> tuple[float, int, str | None]:
    payload = {"query": QUERIES[index % len(QUERIES)], "limit_per_source": 20, "sources": ["openalex", "crossref"]}
    started = time.perf_counter()
    try:
        response = await client.post(url, json=payload)
        elapsed = (time.perf_counter() - started) * 1000
        return elapsed, response.status_code, None if response.is_success else response.text[:200]
    except Exception as exc:
        return (time.perf_counter() - started) * 1000, 0, f"{type(exc).__name__}: {exc}"


async def run_level(url: str, token: str, concurrency: int, total: int, timeout: float) -> dict[str, Any]:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    limits = httpx.Limits(max_connections=concurrency, max_keepalive_connections=concurrency)
    semaphore = asyncio.Semaphore(concurrency)
    async with httpx.AsyncClient(headers=headers, timeout=timeout, limits=limits) as client:
        async def bounded(index: int) -> tuple[float, int, str | None]:
            async with semaphore:
                return await one_request(client, url, index)

        started = time.perf_counter()
        results = await asyncio.gather(*(bounded(i) for i in range(total)))
        duration = time.perf_counter() - started
    latencies = [item[0] for item in results]
    statuses = Counter(str(item[1]) for item in results)
    errors = [item[2] for item in results if item[2]]
    success = sum(200 <= item[1] < 300 for item in results)
    return {
        "concurrency": concurrency,
        "request_count": total,
        "success_count": success,
        "error_count": total - success,
        "success_rate": round(success / total, 6),
        "duration_seconds": round(duration, 6),
        "qps": round(success / duration, 3) if duration else 0,
        "latency_ms": {
            "average": round(sum(latencies) / len(latencies), 3),
            "p50": round(percentile(latencies, 50), 3),
            "p95": round(percentile(latencies, 95), 3),
            "p99": round(percentile(latencies, 99), 3),
            "max": round(max(latencies), 3),
        },
        "status_counts": dict(statuses),
        "error_samples": errors[:5],
    }


async def main_async(args: argparse.Namespace) -> None:
    server: ThreadingHTTPServer | None = None
    url = args.url
    mode = "live"
    if args.mock:
        server, url = start_mock_server()
        mode = "local_mock_transport"
    try:
        levels = []
        for concurrency in args.concurrency:
            print(f"running concurrency={concurrency}, requests={args.requests_per_level}, mode={mode}")
            levels.append(await run_level(url, args.token, concurrency, args.requests_per_level, args.timeout))
        report = {
            "mode": mode,
            "target_url": url if mode == "live" else "in-process local mock",
            "warning": "模拟数据只能验证压测工具与客户端开销，不能作为项目真实性能数据。" if args.mock else "",
            "levels": levels,
        }
        write_json(args.output, report)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        print(f"report: {Path(args.output).resolve()}")
    finally:
        if server:
            server.shutdown()
            server.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(description="文献检索接口并发压测")
    parser.add_argument("--url", default="http://127.0.0.1:8000/literature/search")
    parser.add_argument("--token", default="")
    parser.add_argument("--concurrency", type=int, nargs="+", default=[50, 100])
    parser.add_argument("--requests-per-level", type=int, default=200)
    parser.add_argument("--timeout", type=float, default=60.0)
    parser.add_argument("--mock", action="store_true", help="使用进程内模拟服务，仅验证工具")
    parser.add_argument("--output", default="reports/load_test.json")
    args = parser.parse_args()
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
