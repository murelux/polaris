#!/bin/bash
set -euo pipefail

GITHUB_USER="murelux"
GITHUB_REPO="polaris"
GITHUB_BRANCH="av"
GITHUB_FILE="hysteria/rule.acl"
GITHUB_TOKEN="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"

DEST_PATH="/etc/hysteria/hy2-acl.acl"
TMP_PATH="/tmp/hysteria_acl.tmp"
SERVICE_NAME="hysteria-server.service"
LOG_PREFIX="[$(date '+%Y-%m-%d %H:%M:%S')] [hysteria-acl-update]"

if [[ $EUID -ne 0 ]]; then
    echo "$LOG_PREFIX ERROR: Must be run as root." >&2
    exit 1
fi

if [[ -z "$GITHUB_TOKEN" || "$GITHUB_TOKEN" == "REPLACE_WITH_GITHUB_TOKEN" ]]; then
    echo "$LOG_PREFIX ERROR: Set GITHUB_TOKEN in this script before running." >&2
    exit 1
fi

trap 'rm -f "$TMP_PATH"' EXIT

API_URL="https://api.github.com/repos/${GITHUB_USER}/${GITHUB_REPO}/contents/${GITHUB_FILE}?ref=${GITHUB_BRANCH}"

echo "$LOG_PREFIX Downloading ${GITHUB_FILE} from private repo..."
if ! curl -fsSL --max-time 30 \
    -H "Authorization: token ${GITHUB_TOKEN}" \
    -H "Accept: application/vnd.github.v3.raw" \
    "$API_URL" \
    -o "$TMP_PATH"; then
    echo "$LOG_PREFIX ERROR: Download failed." >&2
    exit 1
fi

if [[ ! -s "$TMP_PATH" ]]; then
    echo "$LOG_PREFIX ERROR: Downloaded file is empty." >&2
    exit 1
fi

mv "$TMP_PATH" "$DEST_PATH"
chmod 644 "$DEST_PATH"
echo "$LOG_PREFIX ACL file updated."

if [[ "${1:-}" == "--restart" ]]; then
    echo "$LOG_PREFIX Restarting $SERVICE_NAME..."
    if ! systemctl restart "$SERVICE_NAME"; then
        echo "$LOG_PREFIX ERROR: Service restart failed." >&2
        exit 1
    fi
    echo "$LOG_PREFIX Service restarted successfully."
else
    echo "$LOG_PREFIX Skipping service restart."
fi
