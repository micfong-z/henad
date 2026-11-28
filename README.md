# Released versions of the Henad docs

This branch holds the built documentation site of each minor release of [Henad](https://github.com/micfong-z/henad), one folder per release, such as `0.4/`.
Each folder is built at the release's newest tag.

Nothing here is edited by hand.
At a release, `python3 scripts/docs_versions.py publish v0.x.y` on `master` builds the tag into its folder, replacing the folder of an earlier patch release.
The docs workflow on `master` adds `latest/`, `dev/`, `versions.json`, `index.html` and `404.html`, and deploys the site to https://micfong-z.github.io/henad/.
`docs/developing/releasing.md` on `master` holds the steps.
