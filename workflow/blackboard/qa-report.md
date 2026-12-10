# QA report

> Owner: qa · append one "## Round N" section per QA run; never overwrite a round.

## Round 1
Verdict: PENDING
<!-- allowed: PASS, FAIL, NOT RUN -->
Tested commit: <sha>
Suite: <command> -> exit <code>

| AC | test (file::name) | result | evidence |
|----|-------------------|--------|----------|
| AC1 | <tests/...::test_ac1_...> | NOT RUN | <last output line or reason> |
<!-- result: PASS, FAIL, NOT RUN -->

### Defects
| id | AC | repro | expected | actual |
|----|----|-------|----------|--------|
| Q1-1 | AC1 | <steps> | <expected> | <actual> |
