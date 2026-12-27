# Native GitHub profile

The profile README uses native Markdown and supported HTML tables. A syntax-highlighted developer card contains the current
project, the latest listen from Last.fm, and public GitHub counts. It uses no
SVG or embedded image card; GitHub handles mobile and theme rendering natively.

## Refreshing the profile

The workflow **Refresh native GitHub profile** validates the README and runs
unit tests on PRs. Every three hours (and on manual dispatch on master) it
refreshes only the two marked blocks, commits only changed README content
using the repository-scoped GitHub Actions token, and pushes without force.
This necessarily updates the default branch because GitHub cannot embed
dynamically generated Markdown text from an asset branch.

The Last.fm metadata comes from the owner's public card API at
https://lastfm-card-api.vercel.app/?format=json, which must have its JSON mode
deployed before the music refresh can succeed. No Last.fm key is stored here.
The public GitHub REST API supplies public repository, pull request, and
issue counts without a personal access token. No private stats are fetched.

If a provider gives an error, a partial result, or an unexpected format,
its previous valid block remains. If both fail, the workflow reports failure.
Track metadata is normalized and encoded as JavaScript string literals inside a fenced code block, so no track content can escape the card. Tests are offline.

## Rollback

The historical profile-assets branch and old commits are preserved for rollback.
The old five-SVG workflow and validator are no longer used. The existing
SUMMARY_GITHUB_TOKEN and GH_STATS_TOKEN secrets are no longer required by
this workflow; no secret is deleted automatically.
