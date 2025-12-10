from flask import Flask, request, jsonify
import time
import threading

app = Flask('mock_server')

# Simple failure counters keyed by appointment id
failure_counters = {}


@app.route('/api/v2/schedule', methods=['POST'])
def schedule():
    body = request.get_json() or {}
    typ = body.get('type', 'immediate')
    aid = body.get('id')
    if typ == 'immediate':
        return jsonify({'status': 'scheduled'}), 200
    if typ == 'delayed':
        # simulate a slow response
        time.sleep(2.0)
        return jsonify({'status': 'scheduled', 'note': 'delayed'}), 200
    if typ == 'pending':
        return jsonify({'status': 'pending'}), 202
    if typ == 'error':
        # fail first two times, then succeed
        cnt = failure_counters.get(aid, 0)
        failure_counters[aid] = cnt + 1
        if cnt < 2:
            return jsonify({'status': 'error'}), 500
        return jsonify({'status': 'scheduled', 'note': 'recovered'}), 200
    return jsonify({'status': 'unknown-type'}), 400


def run_server(port=5001):
    t = threading.Thread(target=lambda: app.run(host='127.0.0.1', port=port, debug=False, use_reloader=False), daemon=True)
    t.start()
    return t


if __name__ == '__main__':
    run_server(5001)
    print('Mock server running on 5001')
    while True:
        time.sleep(1)
