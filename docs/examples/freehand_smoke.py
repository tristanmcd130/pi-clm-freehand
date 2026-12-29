"""Offline smoke test with the checkout's pinned Pi CLI and a scripted loopback provider."""
import json
import os
import re
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / 'node_modules/@earendil-works/pi-coding-agent/dist/cli.js'
FACT = 'ticket-7483'
LOG = 'discard-me ' * 1200


class Provider(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        messages = json.loads(self.rfile.read(int(self.headers['Content-Length'])))['messages']
        requests = self.server.requests
        requests.append(json.dumps(messages))
        step = len(requests)
        delta = {'role': 'assistant', 'content': FACT}
        if self.server.staged and step <= 2:
            if step == 1:
                tool, args = 'read', {'path': 'log.txt'}
            else:
                mirror = re.search(r'mirrored at `([^`]+)`', requests[-1])[1]
                tool, args = 'write', {'path': mirror, 'content': 'Finding: ' + FACT}
            delta = {'role': 'assistant', 'tool_calls': [{
                'index': 0, 'type': 'function', 'id': f'call_{step}',
                'function': {'name': tool, 'arguments': json.dumps(args)},
            }]}
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.end_headers()
        for part, finish in [(delta, None), ({}, 'tool_calls' if 'tool_calls' in delta else 'stop')]:
            chunk = {'id': f'resp{step}', 'object': 'chat.completion.chunk', 'model': 'fixture',
                     'choices': [{'index': 0, 'delta': part, 'finish_reason': finish}]}
            if finish:
                chunk['usage'] = {'prompt_tokens': 800, 'completion_tokens': 20, 'total_tokens': 820}
            self.wfile.write(f'data: {json.dumps(chunk)}\n\n'.encode())
        self.wfile.write(b'data: [DONE]\n\n')


def smoke(server, mode, staged):
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        agent = work / 'agent'
        agent.mkdir()
        (work / 'log.txt').write_text(LOG + FACT)
        (agent / 'models.json').write_text(json.dumps({'providers': {'loopback': {
            'baseUrl': f'http://127.0.0.1:{server.server_port}/v1', 'api': 'openai-completions',
            'apiKey': 'fixture', 'models': [{'id': 'fixture', 'contextWindow': 65536, 'maxTokens': 4096}],
        }}}))
        server.requests = []
        server.staged = staged

        def run(policy, *args):
            env = {k: os.environ[k] for k in ('PATH', 'HOME')}
            env.update(PI_CODING_AGENT_DIR=str(agent), PI_CLM_NATIVE_COMPACTION=policy,
                       PI_SKIP_VERSION_CHECK='1', PI_OFFLINE='1')
            result = subprocess.run(['node', CLI, '-p', '-e', ROOT / 'index.ts', '--provider', 'loopback',
                                     '--model', 'fixture', '--tools', 'read,write', *args], cwd=work,
                                    env=env, timeout=30, capture_output=True, text=True)
            assert result.returncode == 0 and FACT in result.stdout, (result.stdout, result.stderr)

        run(mode, 'Find the ticket' if staged else 'Short lookup')
        requests = server.requests
        assert len(requests) == (3 if staged else 1), len(requests)
        for i, request in enumerate(requests):
            assert request.count('[CLM] turn') == int(mode == 'freehand')
            if mode == 'freehand':
                assert f'[CLM] turn {i} |' in request
        if staged:
            assert LOG in requests[1] and LOG not in requests[2] and 'Finding: ' + FACT in requests[2]
            run(mode, '-c', 'Recall the ticket')
            assert len(requests) == 4 and 'Finding: ' + FACT in requests[-1] and LOG not in requests[-1]
            if mode == 'freehand':
                assert '[CLM] turn 3 |' in requests[-1]
                run('auto', '-c', 'Repeat the ticket')
                assert len(requests) == 5 and '[CLM] turn' not in requests[-1]
        session, = (agent / 'sessions').rglob('*.jsonl')
        history = session.read_text()
        assert '[CLM] turn' not in history
        assert not any(json.loads(line)['type'] == 'compaction' for line in history.splitlines())
        print(mode, 'staged' if staged else 'short', len(requests), 'requests, no summaries')


if __name__ == '__main__':
    with ThreadingHTTPServer(('127.0.0.1', 0), Provider) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            for mode in ['auto', 'freehand']:
                for staged in [False, True]:
                    smoke(server, mode, staged)
        finally:
            server.shutdown()
