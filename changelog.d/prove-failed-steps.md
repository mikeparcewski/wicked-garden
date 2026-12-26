category: fixed
`prove` no longer passes on an earlier run's record when one of its own vault steps fails. When `init`, `declare-contract` or `record` exits with an error, `prove` stops, names that step and exits non-zero. A gate check whose vault exits with an error is not a pass either. (Fixes #1653)
