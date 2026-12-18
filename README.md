# Common Ground

**One Meko datapack as the shared memory of every coding agent on a team.** Claude Code and Codex read the
team's standards and architecture decisions from the same [Meko](https://mekodata.ai) datapack, write the
decisions they learn back to it, and a review agent checks every change against it. A decision taught to
one agent in one session is followed by the other agent in its next session, and the trace shows which
memory carried it and who wrote it.

Built for ContextCon: Remember Everything (YugabyteDB), Challenge 1 "One Memory, Every Coding Agent".

> Disclosure: this entry was designed and coded by AI coding agents (Claude Code and Codex), supervised by
> a human. The experiment below is run by the same agents, headless.

## The problem

A team that uses several coding agents keeps its rules in one file per tool (`CLAUDE.md`, `AGENTS.md`,
`.cursorrules`). Decisions made during a session land in one of those files, in one branch, if the agent
remembers to write them down at all. The next agent, in another tool or another branch, starts from zero.

## What Common Ground does

```
            Claude Code                 Codex                 review agent
                 \                        |                        /
                  \______ Meko MCP (one endpoint, one API key) ___/
                                          |
                      datapack "tallybook team memory" (YugabyteDB)
          knowledge base        memory              conversations + traces      artifacts
          standards, ADRs   DECISION: ... (written   one per agent session,      patches, design
                            by whichever agent)      reasoning, token usage      documents
```

1. **Codify once** (`commonground seed`): the team's standards (`team/standards.md`) and ADRs
   (`team/adr/*.md`) are uploaded to the datapack's knowledge base.
2. **Connect every agent to the same datapack**: Claude Code and Codex get the Meko MCP server for each run
   and a four-line protocol in their rules file: search the knowledge base and memory before coding,
   `memory_add` every new team decision as `DECISION: ...`, list the memory you used.
3. **Learn once, apply everywhere**: a decision stated to Claude in one session is saved to memory; Codex,
   in a later session whose prompt never mentions it, retrieves it and follows it (and the other way round).
4. **Trace it**: every agent session is stored as a Meko conversation with its reasoning (standards read,
   memories read with their writer, memories written, review result), its token usage, and its patch as
   an artifact. `commonground explain` prints the chain for one decision.
5. **Review against memory** (`commonground review`): a review agent pulls the standards, ADRs and
   decisions from Meko and reviews a diff against exactly that context, citing the ids it used.
6. **Design to merged code** (`commonground lifecycle`): Claude designs a feature (design document stored as
   a Meko artifact, design decisions as memories), Codex builds it from the artifact, the review agent
   checks it, Codex fixes the findings, the change is merged and the lead promotes the new decisions to
   Collective Memory.

Nothing is written to the user's global agent configuration: each run attaches Meko with
`claude --mcp-config` (the key is expanded from `MEKO_API_KEY`) or `codex exec -c mcp_servers.meko...`
(`bearer_token_env_var`). The key never appears on a command line or in a file. Codex also needs
`mcp_servers.meko.default_tools_approval_mode="approve"`: without it `codex exec` refuses Meko's write
tools (`memory_add`) and the agent carries on without saving the decision.

## How it uses Meko

| Meko feature | Used for |
|---|---|
| Datapack | One per team (`commonground seed`); every agent passes its `datapack_id` |
| Knowledge base (`knowledgebase_upload_document`, `knowledgebase_search`) | Standards and ADRs, uploaded once, searched by every agent and the review agent |
| Memory (`memory_add`, `memory_search`) | Team decisions learned in sessions, written by Claude or Codex, read by the other |
| Automatic extraction from conversations | Each session turn is stored; Meko extracts durable facts from it as well |
| Conversations (`conversation_create`, `conversation_add_message` with `reasoning` and `plan`) | One per agent session; the decision trace shown in the portal |
| `track_token_usage` | Tokens of each agent session attached to its trace |
| Artifacts (`artifact_put`, `artifact_get`) | Each task's patch; the design document handed from the designer to the builder |
| Learnings and promotion (`POST /promote-memories`) | The lead promotes design decisions to Collective Memory after merge |
| Traces (portal: Conversations, Observe) | Which standard or memory each agent used for each decision |

## Quick start

Requirements: Python 3.12+, git, [Claude Code](https://docs.claude.com/en/docs/claude-code) and
[Codex CLI](https://github.com/openai/codex) signed in, a free [Meko Cloud](https://cloud.mekodata.ai)
account and an API key (Settings > API Keys).

```sh
export MEKO_API_KEY=mko_tkn_...            # never commit it
python3 -m venv .venv && .venv/bin/pip install pytest   # the harness itself is standard library only
.venv/bin/python -m pytest -q              # harness tests (no network)

# codify the team once
.venv/bin/python -m commonground seed tallybook-team

# one sprint: 8 tasks, Claude and Codex alternate, decisions taught to one and needed by the other
.venv/bin/python -m commonground sprint runs/demo --condition meko --order claude-first --datapack tallybook-team
.venv/bin/python -m commonground explain runs/demo T2     # the decision trace of task T2

# the same sprint without shared memory (each tool has its own rules file)
.venv/bin/python -m commonground sprint runs/base --condition files --order claude-first
.venv/bin/python -m commonground report runs/demo runs/base

# review a change against the team memory; one feature from design to merged code
.venv/bin/python -m commonground review runs/demo/ws HEAD~1 HEAD --datapack tallybook-team
.venv/bin/python -m commonground lifecycle runs/demo/ws runs/lifecycle --datapack tallybook-team

# the lead's view: memories waiting in Learnings; promote the DECISION ones to Collective Memory
.venv/bin/python -m commonground learnings tallybook-team --promote
```

Models: `CG_CLAUDE_MODEL` (default `sonnet`), `CG_CODEX_MODEL`, `CG_CODEX_EFFORT` (default `medium`).
If the file named by `CG_PAUSE_FILE` exists, the harness stops before the next agent session.

## The measurement

**Question.** When one agent learns a team decision, does a *different* agent follow it in its next session,
without being told? We compare Meko against the way teams work today: the standards and ADRs copied into
`CLAUDE.md` and `AGENTS.md`, with the agents told to record new decisions there.

**Sprint.** 8 tasks on `sample/` (tallybook). Four decisions (CSV format, basis points for rates, feature
flags, `Group.join` instead of `add_member`) are each taught in one agent's task and needed in a later task
given to the **other** agent, whose prompt does not mention it. Claude Code (Sonnet) and Codex (gpt-6.1-sol,
effort medium) alternate; both orders are run. Two scenarios:

- *Merged first*: each task starts after the previous one was merged.
- *Parallel*: the task that needs the decision starts from `main` while the task that taught it is still in
  review (both branch from the same commit, then both are merged). This is the normal case with several agents.

**Instrument.** `commonground/checker.py`, deterministic: decision followed or not (AST of the new
parameters, the CSV header produced by running the new function, calls to `flags.enabled` and `Group.join`),
static findings on added lines for the six standards and three ADRs, and the test suite. No model grades.

<!-- results:start -->
128 headless agent sessions in 16 sprints of 8 tasks (2 repetitions).

| Scenario | Condition | Decision followed by the other agent | Teach task followed | Static-rule findings | Tests failing | Merge conflicts | Mean minutes per session | Mean tokens per session, in / out (k) |
|---|---|---|---|---|---|---|---|---|
| Merged first | rules files | **16/16 (100%)** | 16/16 (100%) | 4 | 0 | 0 | 0.7 | 153 / 3.8 |
| Merged first | Meko datapack | **16/16 (100%)** | 16/16 (100%) | 4 | 0 | 0 | 0.8 | 213 / 4.1 |
| Parallel (apply starts before merge) | rules files | **0/16 (0%)** | 16/16 (100%) | 4 | 0 | 0 | 0.7 | 159 / 3.7 |
| Parallel (apply starts before merge) | Meko datapack | **16/16 (100%)** | 16/16 (100%) | 4 | 0 | 6 | 0.9 | 240 / 4.8 |
<!-- results:end -->

**Reading it.**

- When every task is merged before the next one starts, the rules files and the code itself carry the
  decisions: both conditions follow all of them. Meko adds no accuracy there, only cost.
- When sessions overlap, the decision is not in the other agent's checkout yet. With rules files it was
  never followed; with the shared datapack the other agent, in the other tool, found the memory written minutes
  earlier (the trace names the memory and its writer) and followed it every time.
- The cost: Meko calls add about 5 to 15 seconds and roughly 40 to 50% more input tokens per session (input
  tokens include cached prompt reads). And an agent that knows a decision before its code is merged builds
  the missing piece itself (`Group.join`, a `flags.KNOWN` entry), so its branch conflicts with the one still
  in review: 6 of the 16 parallel Meko apply branches conflicted, all on those two decisions. The decision was
  right; the merge still needs a human or a rebase.
- Codex in `exec` mode refuses MCP write tools unless approved. Our first Meko sprint ran that way (Codex
  could not save its decisions); it is excluded from the results and kept in the logs.

**Review agent vs checker.** `scripts/review_eval.py` reviews the four parallel-scenario baseline changes (one sprint) that
violated a decision against the datapack's memory: the review agent flagged the violated decision in 4 of 4,
citing the memory written by the other agent. On the four compliant Meko changes it raised no finding on the
task's own decision, but in three it flagged the feature-flag rule, a decision taught later in the sprint
(the review ran after the sprint, with every decision in memory). Results in `results/review-eval.json`.

**Design to merged code.** `results/lifecycle/`: Claude Code wrote the design for monthly member statements
and saved 6 design decisions; Codex found the design through memory, fetched the artifact and built it; the
review agent found nothing against 9 standards and ADRs and 17 memories; merged with 144 tests passing; the 6
decisions were promoted to Collective Memory.

Raw results per sprint: `results/`. Limits: small sample, one codebase, one model per tool, and both agents
driven by the same harness.

## Repository layout

| Path | What |
|---|---|
| `sample/` | tallybook, the small codebase the agents work on (expense splitting, 10 tests) |
| `team/` | the standards and ADRs that are codified into the datapack |
| `commonground/meko.py` | Meko client (MCP over streamable HTTP + Datapack REST API), standard library only |
| `commonground/agents.py` | runs Claude Code and Codex headless, with or without Meko, and parses their transcripts |
| `commonground/tasks.py` | the scripted sprint: 8 tasks, 4 decisions |
| `commonground/checker.py` | the deterministic review rules used as the measuring instrument |
| `commonground/experiment.py` | runs a sprint, records traces in Meko |
| `commonground/review.py` | the review agent |
| `commonground/lifecycle.py` | design to merged code |
| `commonground/show.py` | `explain`: the decision trace of one task |
| `commonground/lead.py` | `learnings`: the lead's review and promotion to Collective Memory |
| `results/` | the raw results of the runs reported above |

## License

MIT. See `LICENSE`.
