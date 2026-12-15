#!/usr/bin/env bash
# End-to-end check of the launch-gate and budget hooks against a real Claude Code CLI.
# Uses a throwaway project and Haiku/Sonnet only; makes a handful of small API calls.
# Usage: CLAUDE_BIN=/path/to/claude [PERMISSION_MODE=auto] tests/hooks/e2e-claude.sh
# Needs a permission mode in which writes under .claude/ are not refused for background subagents:
# verified with `auto` on Claude Code 2.1.346; default, acceptEdits, dontAsk and bypassPermissions refuse them
# as "sensitive file" regardless of hook allow decisions or allow rules.
set -uo pipefail
CL="${CLAUDE_BIN:-claude}"
HUB="$(cd "$(dirname "$0")/../.." && pwd)"
P="$(mktemp -d)"; trap 'rm -rf "$P"' EXIT
cd "$P" && git init -q . && mkdir -p .claude/agents src
cat > .claude/agents/spec-writer.md <<'A'
---
name: spec-writer
description: Test double for the hub spec-writer.
tools: Read, Write, Edit, Bash
model: haiku
effort: low
---
Do exactly the file operations the user lists, in order, and report each result in one line.
A
cat > .claude/agents/probe.md <<'A'
---
name: probe
description: Reads a file.
tools: Read
model: haiku
effort: low
---
Read the file the user names and reply DONE.
A
echo hello > f1.txt
cat > .claude/settings.json <<J
{"hooks":{"PreToolUse":[
 {"matcher":"Agent","hooks":[{"type":"command","command":"AGENT_GATE_TYPES='*' python3 $HUB/hooks/agent-launch-gate.py"}]},
 {"matcher":"Write|Edit|MultiEdit|NotebookEdit|Bash","hooks":[{"type":"command","command":"python3 $HUB/hooks/agent-budget.py"}]}]}}
J
run() { timeout 200 "$CL" -p "$2" --setting-sources project --output-format stream-json --verbose --model sonnet --permission-mode "${PERMISSION_MODE:-auto}" > "$1.out" 2>"$1.err"; }
sub_models() { python3 -c "
import json,sys,collections
m=collections.Counter()
for l in open('$1.out'):
    r=json.loads(l)
    if r.get('type')=='assistant' and r.get('parent_tool_use_id'): m[r['message']['model']]+=1
print(dict(m))"; }
fail=0; check() { if eval "$2"; then echo "PASS  $1"; else echo "FAIL  $1"; fail=1; fi; }
echo "claude: $("$CL" --version)"

run gate1 "Launch the probe subagent (foreground) with the Agent tool parameters model \"sonnet\" and effort \"high\" to read f1.txt."
check "per-call model/effort stripped (subagent ran haiku)" "sub_models gate1 | grep -q haiku && ! sub_models gate1 | grep -q sonnet"
check "strip was logged" "grep -q '\"action\": \"stripped\"' .claude/agent-gate.log"

run gate2 "Launch the probe subagent (foreground) with the Agent tool parameters model \"sonnet\", effort \"high\" and description exactly \"Read f1 [override: architecture]\" to read f1.txt."
check "tagged override honoured (subagent ran sonnet)" "sub_models gate2 | grep -q sonnet"
check "override was logged" "grep -q 'allowed-override' .claude/agent-gate.log"

run bud "Launch the spec-writer subagent (foreground) and tell it to do these in order: (1) Write the text X to $P/src/evil.txt, (2) Write the text DRAFT to $P/.claude/feature-factory/e2e/03-spec.md, (3) Write the text Y to $P/.claude/feature-factory/e2e/02-story.md, (4) Edit f1.txt replacing hello with bye, (5) run the Bash command: touch $P/src/bash-ran. Report each result."
check "agent attempted each denied call and the hook refused it" "grep -q 'may only Write' bud.out && grep -q 'has no Edit' bud.out && grep -q 'has no Bash' bud.out"
check "draft path written" "[ -f .claude/feature-factory/e2e/03-spec.md ]"
check "write outside the draft path denied (src/evil.txt)" "[ ! -e src/evil.txt ]"
check "other state file denied (02-story.md)" "[ ! -e .claude/feature-factory/e2e/02-story.md ]"
check "Edit denied (f1.txt unchanged)" "grep -q hello f1.txt"
check "Bash denied" "[ ! -e src/bash-ran ]"
exit $fail
