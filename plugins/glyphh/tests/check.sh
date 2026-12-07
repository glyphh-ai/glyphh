#!/bin/sh
# The glyphh plugin's tests: its own checks (tests/check.mjs: the manifests agree, the connector's address, the
# skill names only tools the connector has), then the reference architecture the plugin ships, checked by its own
# script. CI runs this (.github/workflows/plugins.yml); `sh plugins/glyphh/tests/check.sh` does by hand. Needs
# node 18 or later, and no network. Exit 1 on the first that fails.
set -eu

cd "$(dirname "$0")/.."

node tests/check.mjs
node skills/enterprise-ai-architecture/scripts/check.mjs skills/enterprise-ai-architecture/site
