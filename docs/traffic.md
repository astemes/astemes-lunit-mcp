# Install trend

The plugin installs by cloning this repository, so nothing counts installs
directly. GitHub counts clones and page views, but keeps only 14 days. The
`Traffic` workflow (`.github/workflows/traffic.yml`) saves them once a day
in `traffic.csv` on the `traffic-data` branch:

| Column | Meaning |
| --- | --- |
| `date` | UTC day |
| `clones`, `unique_cloners` | clones that day; unique cloners in that day |
| `views`, `unique_visitors` | repository page views; unique visitors in that day |

Read it as a trend, not as a user count. Clones include plugin installs,
plugin updates (Claude Code clones or fetches the marketplace), CI runs and
people who clone the code. Unique counts are per day, so they cannot be
summed into a number of people.

The latest data: `git fetch origin traffic-data` and
`git show origin/traffic-data:traffic.csv`.

## Setup

The workflow's own token cannot read traffic, so it needs a personal
access token:

1. GitHub > Settings > Developer settings > Fine-grained tokens > Generate
   new token. Resource owner `astemes`, only this repository, permission
   **Administration: Read-only**. GitHub caps the lifetime; note the
   expiry date.
2. Repository > Settings > Secrets and variables > Actions > New
   repository secret, named `TRAFFIC_TOKEN`.
3. Actions > Traffic > Run workflow, to record the first 14 days at once.

When the token expires, the workflow fails with a 401 and GitHub mails the
failure. Make a new token and replace the secret within 14 days to keep
the series without gaps.
