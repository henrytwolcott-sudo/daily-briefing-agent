#!/usr/bin/env bash
# Start the Morning Briefing and open it in the browser.
# Usage: ./briefing.sh  (or just: briefing)

set -e

SCRIPT="$(readlink -f "${BASH_SOURCE[0]}" 2>/dev/null || readlink "${BASH_SOURCE[0]}")"
SCRIPT_DIR="$(cd "$(dirname "$SCRIPT")" && pwd)"
cd "$SCRIPT_DIR"

# Activate virtual environment
source briefing-env/bin/activate

PORT=5001

# Check if already running on the port (verify it's our Flask app, not something else)
if lsof -ti tcp:$PORT &>/dev/null; then
    if curl -s --max-time 1 "http://localhost:$PORT" &>/dev/null; then
        echo "Briefing already running — opening browser."
        open "http://localhost:$PORT"
        exit 0
    fi
fi

echo "Starting Morning Briefing..."
python app.py &
SERVER_PID=$!

# Wait for Flask to be ready (up to 10 seconds)
for i in $(seq 1 20); do
    if curl -s "http://localhost:$PORT" &>/dev/null; then
        break
    fi
    sleep 0.5
done

open "http://localhost:$PORT"
echo "Briefing open. Server PID: $SERVER_PID (run 'kill $SERVER_PID' to stop)"

# Keep script running so Ctrl+C kills the server cleanly
wait $SERVER_PID
