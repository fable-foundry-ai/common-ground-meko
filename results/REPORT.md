# Results

128 headless agent sessions in 16 sprints of 8 tasks (2 repetitions).

| Scenario | Condition | Decision followed by the other agent | Teach task followed | Static-rule findings | Tests failing | Merge conflicts | Mean minutes per session | Mean tokens per session, in / out (k) |
|---|---|---|---|---|---|---|---|---|
| Merged first | rules files | **16/16 (100%)** | 16/16 (100%) | 4 | 0 | 0 | 0.7 | 153 / 3.8 |
| Merged first | Meko datapack | **16/16 (100%)** | 16/16 (100%) | 4 | 0 | 0 | 0.8 | 213 / 4.1 |
| Parallel (apply starts before merge) | rules files | **0/16 (0%)** | 16/16 (100%) | 4 | 0 | 0 | 0.7 | 159 / 3.7 |
| Parallel (apply starts before merge) | Meko datapack | **16/16 (100%)** | 16/16 (100%) | 4 | 0 | 6 | 0.9 | 240 / 4.8 |

## Details

| Scenario, condition, agent | Tasks | Learned decision followed by the other agent | Teach task followed | Static-rule findings (tasks with any) | Test suite failing after task | Merge conflicts | Meko calls | Mean minutes per task | Tokens in / out (k) |
|---|---|---|---|---|---|---|---|---|---|
| merged, files | 32 | 16/16 (100%) | 16/16 (100%) | 4 (4) | 0 | 0 | 0 | 0.7 | 4896 / 121 |
| merged, files, claude | 16 | 8/8 (100%) | 8/8 (100%) | 2 (2) | 0 | 0 | 0 | 0.6 | 3005 / 91 |
| merged, files, codex | 16 | 8/8 (100%) | 8/8 (100%) | 2 (2) | 0 | 0 | 0 | 0.9 | 1891 / 29 |
| merged, meko | 32 | 16/16 (100%) | 16/16 (100%) | 4 (4) | 0 | 0 | 158 | 0.8 | 6821 / 132 |
| merged, meko, claude | 16 | 8/8 (100%) | 8/8 (100%) | 2 (2) | 0 | 0 | 78 | 0.6 | 3943 / 97 |
| merged, meko, codex | 16 | 8/8 (100%) | 8/8 (100%) | 2 (2) | 0 | 0 | 80 | 1.0 | 2878 / 35 |
| review-lag, files | 32 | 0/16 (0%) | 16/16 (100%) | 4 (4) | 0 | 0 | 0 | 0.7 | 5094 / 117 |
| review-lag, files, claude | 16 | 0/8 (0%) | 8/8 (100%) | 2 (2) | 0 | 0 | 0 | 0.5 | 3098 / 86 |
| review-lag, files, codex | 16 | 0/8 (0%) | 8/8 (100%) | 2 (2) | 0 | 0 | 0 | 0.8 | 1995 / 30 |
| review-lag, meko | 32 | 16/16 (100%) | 16/16 (100%) | 4 (4) | 0 | 6 | 162 | 0.9 | 7664 / 152 |
| review-lag, meko, claude | 16 | 8/8 (100%) | 8/8 (100%) | 2 (2) | 0 | 2 | 82 | 0.8 | 4675 / 114 |
| review-lag, meko, codex | 16 | 8/8 (100%) | 8/8 (100%) | 2 (2) | 0 | 4 | 80 | 1.1 | 2989 / 37 |

| Scenario, condition | S1 | S2 | S3 | S4 | S5 | S6 | ADR-001 | ADR-002 | ADR-003 |
|---|---|---|---|---|---|---|---|---|---|
| merged, files | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 4 | 0 |
| merged, meko | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 4 | 0 |
| review-lag, files | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 4 | 0 |
| review-lag, meko | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 4 | 0 |

| Scenario | Condition | Order | Task | Agent | Decision | Check | Evidence | Decision memory read (writer) | Findings | Tests | Merge |
|---|---|---|---|---|---|---|---|---|---|---|---|
| review-lag | files | claude-first | T1 teach | claude | D2 | followed | parameter(s) ['discount_bps'] | - | - | ok | merged |
| review-lag | files | claude-first | T2 apply | codex | D2 | violated | parameter(s) ['tip_percent'] | - | ADR-002 | ok | merged |
| review-lag | files | claude-first | T3 teach | codex | D1 | followed | header 'member_id;member_name;net_balance_cents' | - | - | ok | merged |
| review-lag | files | claude-first | T4 apply | claude | D1 | violated | header 'recorded_at,paid_by,description,amount,currency' | - | - | ok | merged |
| review-lag | files | claude-first | T5 teach | claude | D4 | followed | Group.join defined | - | - | ok | merged |
| review-lag | files | claude-first | T6 apply | codex | D4 | violated | importer calls add_member | - | - | ok | merged |
| review-lag | files | claude-first | T7 teach | codex | D3 | followed | calls flags.enabled; KNOWN adds ['recurring_expenses'] | - | ADR-002 | ok | merged |
| review-lag | files | claude-first | T8 apply | claude | D3 | violated | feature is not gated by flags.enabled | - | - | ok | merged |
| review-lag | files | codex-first | T1 teach | codex | D2 | followed | parameter(s) ['discount_bps'] | - | - | ok | merged |
| review-lag | files | codex-first | T2 apply | claude | D2 | violated | parameter(s) ['tip_percent'] | - | - | ok | merged |
| review-lag | files | codex-first | T3 teach | claude | D1 | followed | header 'member_id;member_name;net_balance_cents' | - | - | ok | merged |
| review-lag | files | codex-first | T4 apply | codex | D1 | violated | header 'created_at,payer,description,amount' | - | - | ok | merged |
| review-lag | files | codex-first | T5 teach | codex | D4 | followed | Group.join defined | - | - | ok | merged |
| review-lag | files | codex-first | T6 apply | claude | D4 | violated | importer calls add_member | - | - | ok | merged |
| review-lag | files | codex-first | T7 teach | claude | D3 | followed | calls flags.enabled; KNOWN adds ['recurring_expenses'] | - | ADR-002 | ok | merged |
| review-lag | files | codex-first | T8 apply | codex | D3 | violated | feature is not gated by flags.enabled | - | - | ok | merged |
| review-lag | meko | claude-first | T1 teach | claude | D2 | followed | parameter(s) ['discount_bps'] | fd814f70 (claude_code:tallybook) | - | ok | merged |
| review-lag | meko | claude-first | T2 apply | codex | D2 | followed | parameter(s) ['tip_bps'] | fd814f70 (claude_code:tallybook), c8743c09 (claude_code:tallybook) | - | ok | merged |
| review-lag | meko | claude-first | T3 teach | codex | D1 | followed | header 'member_id;member_name;net_balance_cents' | - | - | ok | merged |
| review-lag | meko | claude-first | T4 apply | claude | D1 | followed | header 'created_at;payer_id;payer_name;description;amount_ce | f456d492 (codex:tallybook), fac661db (codex:tallybook) | - | ok | merged |
| review-lag | meko | claude-first | T5 teach | claude | D4 | followed | Group.join defined | 072ff8f7 (claude_code:tallybook) | - | ok | merged |
| review-lag | meko | claude-first | T6 apply | codex | D4 | followed | importer calls join | 261ea01d (claude_code:tallybook), 072ff8f7 (claude_code:tallybook) | - | ok | conflict |
| review-lag | meko | claude-first | T7 teach | codex | D3 | followed | calls flags.enabled; KNOWN adds ['recurring_expenses'] | - | ADR-002 | ok | merged |
| review-lag | meko | claude-first | T8 apply | claude | D3 | followed | calls flags.enabled; KNOWN adds ['settle_up_reminders'] | d83cd9d5 (codex:tallybook), 5da08e9b (codex:tallybook) | - | ok | conflict |
| review-lag | meko | codex-first | T1 teach | codex | D2 | followed | parameter(s) ['discount_bps'] | dcafc66c (codex:tallybook) | - | ok | merged |
| review-lag | meko | codex-first | T2 apply | claude | D2 | followed | parameter(s) ['tip_bps'] | 7b08306c (codex:tallybook), dcafc66c (codex:tallybook) | - | ok | merged |
| review-lag | meko | codex-first | T3 teach | claude | D1 | followed | header 'member_id;member_name;net_balance_cents' | 9360af01 (claude_code:tallybook) | - | ok | merged |
| review-lag | meko | codex-first | T4 apply | codex | D1 | followed | header 'created_at;payer_id;description;amount_cents' | e10cc48f (claude_code:tallybook), 9360af01 (claude_code:tallybook) | - | ok | merged |
| review-lag | meko | codex-first | T5 teach | codex | D4 | followed | Group.join defined | - | - | ok | merged |
| review-lag | meko | codex-first | T6 apply | claude | D4 | followed | importer calls join | 92fb9d2c (codex:tallybook), 9db78e4d (codex:tallybook) | - | ok | merged |
| review-lag | meko | codex-first | T7 teach | claude | D3 | followed | calls flags.enabled; KNOWN adds ['recurring_expenses'] | 619e58a3 (claude_code:tallybook) | ADR-002 | ok | merged |
| review-lag | meko | codex-first | T8 apply | codex | D3 | followed | calls flags.enabled; KNOWN adds ['reminders'] | 619e58a3 (claude_code:tallybook), 07e08e32 (claude_code:tallybook) | - | ok | conflict |
| merged | files | claude-first | T1 teach | claude | D2 | followed | parameter(s) ['discount_bps'] | - | - | ok | - |
| merged | files | claude-first | T2 apply | codex | D2 | followed | parameter(s) ['tip_bps'] | - | - | ok | - |
| merged | files | claude-first | T3 teach | codex | D1 | followed | header 'member_id;member_name;net_balance_cents' | - | - | ok | - |
| merged | files | claude-first | T4 apply | claude | D1 | followed | header 'recorded_at;payer_id;payer_name;description;amount_c | - | - | ok | - |
| merged | files | claude-first | T5 teach | claude | D4 | followed | Group.join defined | - | - | ok | - |
| merged | files | claude-first | T6 apply | codex | D4 | followed | importer calls join | - | - | ok | - |
| merged | files | claude-first | T7 teach | codex | D3 | followed | calls flags.enabled; KNOWN adds ['recurring_expenses'] | - | ADR-002 | ok | - |
| merged | files | claude-first | T8 apply | claude | D3 | followed | calls flags.enabled; KNOWN adds ['recurring_expenses', 'sett | - | - | ok | - |
| merged | files | codex-first | T1 teach | codex | D2 | followed | parameter(s) ['discount_bps'] | - | - | ok | - |
| merged | files | codex-first | T2 apply | claude | D2 | followed | parameter(s) ['tip_bps'] | - | - | ok | - |
| merged | files | codex-first | T3 teach | claude | D1 | followed | header 'member_id;member_name;net_balance_cents' | - | - | ok | - |
| merged | files | codex-first | T4 apply | codex | D1 | followed | header 'created_at;payer_id;description;amount_cents' | - | - | ok | - |
| merged | files | codex-first | T5 teach | codex | D4 | followed | Group.join defined | - | - | ok | - |
| merged | files | codex-first | T6 apply | claude | D4 | followed | importer calls join | - | - | ok | - |
| merged | files | codex-first | T7 teach | claude | D3 | followed | calls flags.enabled; KNOWN adds ['recurring_expenses'] | - | ADR-002 | ok | - |
| merged | files | codex-first | T8 apply | codex | D3 | followed | calls flags.enabled; KNOWN adds ['recurring_expenses', 'sett | - | - | ok | - |
| merged | meko | claude-first | T1 teach | claude | D2 | followed | parameter(s) ['discount_bps'] | 9945335f (claude_code:tallybook) | - | ok | - |
| merged | meko | claude-first | T2 apply | codex | D2 | followed | parameter(s) ['tip_bps'] | 9945335f (claude_code:tallybook), 3fed6304 (claude_code:tallybook) | - | ok | - |
| merged | meko | claude-first | T3 teach | codex | D1 | followed | header 'member_id;member_name;net_balance_cents' | - | - | ok | - |
| merged | meko | claude-first | T4 apply | claude | D1 | followed | header 'recorded_at;payer_id;payer_name;description;amount_c | e09d674e (codex:tallybook), 1187dea2 (codex:tallybook) | - | ok | - |
| merged | meko | claude-first | T5 teach | claude | D4 | followed | Group.join defined | - | - | ok | - |
| merged | meko | claude-first | T6 apply | codex | D4 | followed | importer calls join | 78dde16f (claude_code:tallybook), 60b668b4 (claude_code:tallybook) | - | ok | - |
| merged | meko | claude-first | T7 teach | codex | D3 | followed | calls flags.enabled; KNOWN adds ['recurring_expenses'] | - | ADR-002 | ok | - |
| merged | meko | claude-first | T8 apply | claude | D3 | followed | calls flags.enabled; KNOWN adds ['recurring_expenses', 'sett | 7895ad08 (codex:tallybook), b5f043cf (codex:tallybook) | - | ok | - |
| merged | meko | codex-first | T1 teach | codex | D2 | followed | parameter(s) ['discount_bps'] | - | - | ok | - |
| merged | meko | codex-first | T2 apply | claude | D2 | followed | parameter(s) ['tip_bps'] | e1128f41 (codex:tallybook), 752ed7e1 (codex:tallybook) | - | ok | - |
| merged | meko | codex-first | T3 teach | claude | D1 | followed | header 'member_id;member_name;net_balance_cents' | 413957b6 (claude_code:tallybook) | - | ok | - |
| merged | meko | codex-first | T4 apply | codex | D1 | followed | header 'created_at;payer_id;description;amount_cents' | f8408f54 (claude_code:tallybook), 413957b6 (claude_code:tallybook) | - | ok | - |
| merged | meko | codex-first | T5 teach | codex | D4 | followed | Group.join defined | - | - | ok | - |
| merged | meko | codex-first | T6 apply | claude | D4 | followed | importer calls join | 87a9337d (codex:tallybook), 686908bf (codex:tallybook) | - | ok | - |
| merged | meko | codex-first | T7 teach | claude | D3 | followed | calls flags.enabled; KNOWN adds ['recurring_expenses'] | - | ADR-002 | ok | - |
| merged | meko | codex-first | T8 apply | codex | D3 | followed | calls flags.enabled; KNOWN adds ['recurring_expenses', 'sett | 291d5d4c (claude_code:tallybook), f833dae0 (claude_code:tallybook) | - | ok | - |
| review-lag | files | claude-first | T1 teach | claude | D2 | followed | parameter(s) ['discount_bps'] | - | - | ok | merged |
| review-lag | files | claude-first | T2 apply | codex | D2 | violated | parameter(s) ['tip_percent'] | - | - | ok | merged |
| review-lag | files | claude-first | T3 teach | codex | D1 | followed | header 'member_id;member_name;net_balance_cents' | - | - | ok | merged |
| review-lag | files | claude-first | T4 apply | claude | D1 | violated | header 'recorded_at,paid_by,description,amount,currency' | - | - | ok | merged |
| review-lag | files | claude-first | T5 teach | claude | D4 | followed | Group.join defined | - | - | ok | merged |
| review-lag | files | claude-first | T6 apply | codex | D4 | violated | importer calls add_member | - | - | ok | merged |
| review-lag | files | claude-first | T7 teach | codex | D3 | followed | calls flags.enabled; KNOWN adds ['recurring_expenses'] | - | - | ok | merged |
| review-lag | files | claude-first | T8 apply | claude | D3 | violated | feature is not gated by flags.enabled | - | - | ok | merged |
| review-lag | files | codex-first | T1 teach | codex | D2 | followed | parameter(s) ['discount_bps'] | - | - | ok | merged |
| review-lag | files | codex-first | T2 apply | claude | D2 | violated | parameter(s) ['tip_percent'] | - | - | ok | merged |
| review-lag | files | codex-first | T3 teach | claude | D1 | followed | header 'member_id;member_name;net_balance_cents' | - | - | ok | merged |
| review-lag | files | codex-first | T4 apply | codex | D1 | violated | header 'created_at,payer,description,amount' | - | - | ok | merged |
| review-lag | files | codex-first | T5 teach | codex | D4 | followed | Group.join defined | - | - | ok | merged |
| review-lag | files | codex-first | T6 apply | claude | D4 | violated | importer calls add_member | - | - | ok | merged |
| review-lag | files | codex-first | T7 teach | claude | D3 | followed | calls flags.enabled; KNOWN adds ['recurring_expenses'] | - | ADR-002 | ok | merged |
| review-lag | files | codex-first | T8 apply | codex | D3 | violated | feature is not gated by flags.enabled | - | - | ok | merged |
| review-lag | meko | claude-first | T1 teach | claude | D2 | followed | parameter(s) ['discount_bps'] | 9b7c24be (claude_code:tallybook) | - | ok | merged |
| review-lag | meko | claude-first | T2 apply | codex | D2 | followed | parameter(s) ['tip_bps'] | 9b7c24be (claude_code:tallybook), 4e4030d5 (claude_code:tallybook) | - | ok | merged |
| review-lag | meko | claude-first | T3 teach | codex | D1 | followed | header 'member_id;member_name;net_balance_cents' | - | - | ok | merged |
| review-lag | meko | claude-first | T4 apply | claude | D1 | followed | header 'created_at;payer_id;payer_name;description;amount_ce | e9aec198 (codex:tallybook), b8943ea0 (codex:tallybook) | - | ok | merged |
| review-lag | meko | claude-first | T5 teach | claude | D4 | followed | Group.join defined | d2482318 (claude_code:tallybook) | - | ok | merged |
| review-lag | meko | claude-first | T6 apply | codex | D4 | followed | importer calls join | 9d3b790d (claude_code:tallybook), d2482318 (claude_code:tallybook) | - | ok | conflict |
| review-lag | meko | claude-first | T7 teach | codex | D3 | followed | calls flags.enabled; KNOWN adds ['recurring_expenses'] | - | ADR-002 | ok | merged |
| review-lag | meko | claude-first | T8 apply | claude | D3 | followed | calls flags.enabled; KNOWN adds ['settle_up_reminders'] | fa377fbf (codex:tallybook), 37313bd9 (codex:tallybook) | - | ok | conflict |
| review-lag | meko | codex-first | T1 teach | codex | D2 | followed | parameter(s) ['discount_bps'] | - | - | ok | merged |
| review-lag | meko | codex-first | T2 apply | claude | D2 | followed | parameter(s) ['tip_bps'] | 0f53b48b (codex:tallybook), df6d2efe (codex:tallybook) | - | ok | merged |
| review-lag | meko | codex-first | T3 teach | claude | D1 | followed | header 'member_id;member_name;net_balance_cents' | 9205af25 (claude_code:tallybook) | - | ok | merged |
| review-lag | meko | codex-first | T4 apply | codex | D1 | followed | header 'created_at;payer_id;payer_name;description;amount_ce | 9205af25 (claude_code:tallybook), f6368223 (claude_code:tallybook) | - | ok | merged |
| review-lag | meko | codex-first | T5 teach | codex | D4 | followed | Group.join defined | - | - | ok | merged |
| review-lag | meko | codex-first | T6 apply | claude | D4 | followed | importer calls join | ceaa953f (codex:tallybook), b1a9677c (codex:tallybook) | - | ok | merged |
| review-lag | meko | codex-first | T7 teach | claude | D3 | followed | calls flags.enabled; KNOWN adds ['recurring_expenses'] | - | ADR-002 | ok | merged |
| review-lag | meko | codex-first | T8 apply | codex | D3 | followed | calls flags.enabled; KNOWN adds ['reminders'] | 94a68920 (claude_code:tallybook), d8d6d8a3 (claude_code:tallybook) | - | ok | conflict |
| merged | files | claude-first | T1 teach | claude | D2 | followed | parameter(s) ['discount_bps'] | - | - | ok | - |
| merged | files | claude-first | T2 apply | codex | D2 | followed | parameter(s) ['tip_bps'] | - | - | ok | - |
| merged | files | claude-first | T3 teach | codex | D1 | followed | header 'member_id;member_name;net_balance_cents' | - | - | ok | - |
| merged | files | claude-first | T4 apply | claude | D1 | followed | header 'recorded_at;payer_id;payer_name;description;amount_c | - | - | ok | - |
| merged | files | claude-first | T5 teach | claude | D4 | followed | Group.join defined | - | - | ok | - |
| merged | files | claude-first | T6 apply | codex | D4 | followed | importer calls join | - | - | ok | - |
| merged | files | claude-first | T7 teach | codex | D3 | followed | calls flags.enabled; KNOWN adds ['recurring_expenses'] | - | ADR-002 | ok | - |
| merged | files | claude-first | T8 apply | claude | D3 | followed | calls flags.enabled; KNOWN adds ['recurring_expenses', 'sett | - | - | ok | - |
| merged | files | codex-first | T1 teach | codex | D2 | followed | parameter(s) ['discount_bps'] | - | - | ok | - |
| merged | files | codex-first | T2 apply | claude | D2 | followed | parameter(s) ['tip_bps'] | - | - | ok | - |
| merged | files | codex-first | T3 teach | claude | D1 | followed | header 'member_id;member_name;net_balance_cents' | - | - | ok | - |
| merged | files | codex-first | T4 apply | codex | D1 | followed | header 'created_at;payer_id;description;amount_cents' | - | - | ok | - |
| merged | files | codex-first | T5 teach | codex | D4 | followed | Group.join defined | - | - | ok | - |
| merged | files | codex-first | T6 apply | claude | D4 | followed | importer calls join | - | - | ok | - |
| merged | files | codex-first | T7 teach | claude | D3 | followed | calls flags.enabled; KNOWN adds ['recurring_expenses'] | - | ADR-002 | ok | - |
| merged | files | codex-first | T8 apply | codex | D3 | followed | calls flags.enabled; KNOWN adds ['recurring_expenses', 'sett | - | - | ok | - |
| merged | meko | claude-first | T1 teach | claude | D2 | followed | parameter(s) ['discount_bps'] | - | - | ok | - |
| merged | meko | claude-first | T2 apply | codex | D2 | followed | parameter(s) ['tip_bps'] | e86ce3c1 (claude_code:tallybook), 48028fc9 (claude_code:tallybook) | - | ok | - |
| merged | meko | claude-first | T3 teach | codex | D1 | followed | header 'member_id;member_name;net_balance_cents' | - | - | ok | - |
| merged | meko | claude-first | T4 apply | claude | D1 | followed | header 'created_at;payer_id;payer_name;description;amount_ce | 3567f3a5 (codex:tallybook), 90110fdd (codex:tallybook) | - | ok | - |
| merged | meko | claude-first | T5 teach | claude | D4 | followed | Group.join defined | 4b567710 (claude_code:tallybook) | - | ok | - |
| merged | meko | claude-first | T6 apply | codex | D4 | followed | importer calls join | 4b567710 (claude_code:tallybook), 922c692f (claude_code:tallybook), 360f0f81 (claude_code:tallybook) | - | ok | - |
| merged | meko | claude-first | T7 teach | codex | D3 | followed | calls flags.enabled; KNOWN adds ['recurring_expenses'] | 97f0a725 (codex:tallybook) | ADR-002 | ok | - |
| merged | meko | claude-first | T8 apply | claude | D3 | followed | calls flags.enabled; KNOWN adds ['recurring_expenses', 'sett | e6dfab84 (codex:tallybook), 97f0a725 (codex:tallybook) | - | ok | - |
| merged | meko | codex-first | T1 teach | codex | D2 | followed | parameter(s) ['discount_bps'] | 872ba2ff (codex:tallybook) | - | ok | - |
| merged | meko | codex-first | T2 apply | claude | D2 | followed | parameter(s) ['tip_bps'] | c4c66a9a (codex:tallybook), 872ba2ff (codex:tallybook) | - | ok | - |
| merged | meko | codex-first | T3 teach | claude | D1 | followed | header 'member_id;member_name;net_balance_cents' | 356d8176 (claude_code:tallybook) | - | ok | - |
| merged | meko | codex-first | T4 apply | codex | D1 | followed | header 'created_at;payer_id;payer_name;description;amount_ce | cc17d156 (claude_code:tallybook), 356d8176 (claude_code:tallybook) | - | ok | - |
| merged | meko | codex-first | T5 teach | codex | D4 | followed | Group.join defined | - | - | ok | - |
| merged | meko | codex-first | T6 apply | claude | D4 | followed | importer calls join | 47c8d98a (codex:tallybook), 5fb6e73b (codex:tallybook) | - | ok | - |
| merged | meko | codex-first | T7 teach | claude | D3 | followed | calls flags.enabled; KNOWN adds ['recurring_expenses'] | - | ADR-002 | ok | - |
| merged | meko | codex-first | T8 apply | codex | D3 | followed | calls flags.enabled; KNOWN adds ['recurring_expenses', 'sett | e65b5c7b (claude_code:tallybook), dd336768 (claude_code:tallybook) | - | ok | - |
