# `deploy <mike command>`: run it on the newest gh-pages, and if the push
# is refused because another docs run updated gh-pages meanwhile, fetch
# that and try again (3 tries).
deploy() {
  for try in 1 2 3; do
    # start from gh-pages as it is now (there is none before the first run)
    if git fetch --quiet origin gh-pages 2>/dev/null; then
      git branch --force gh-pages FETCH_HEAD
    fi
    if "$@"; then
      return 0
    fi
    echo "deploy: try $try failed; fetching gh-pages again" >&2
    sleep $((try * 5))
  done
  return 1
}
