"""Windows companion process. Codex starts its own copy in stdio mode."""
import sys
import threading

if __name__ == "__main__":
    if sys.argv[1:2] == ["--mcp"]:
        from server import mcp
        # The SDK wraps the binary streams and can close them on exit.
        # Keep the original handles available for the frozen runtime's final flush.
        import os
        original = sys.stdin, sys.stdout
        with os.fdopen(os.dup(sys.stdin.fileno()), "r", encoding="utf-8") as reader, \
             os.fdopen(os.dup(sys.stdout.fileno()), "w", encoding="utf-8") as writer:
            sys.stdin, sys.stdout = reader, writer
            try:
                mcp.run()
            finally:
                sys.stdin, sys.stdout = original
    else:
        import dashboard
        with dashboard.ThreadingHTTPServer(("127.0.0.1", 0), dashboard.Handler) as http:
            threading.Thread(target=http.serve_forever, daemon=True).start()
            print(f"http://127.0.0.1:{http.server_port}/#{dashboard.TOKEN}", flush=True)
            sys.stdin.buffer.read()
            http.shutdown()
