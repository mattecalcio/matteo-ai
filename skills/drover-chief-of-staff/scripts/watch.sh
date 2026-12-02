#!/usr/bin/env bash
# Print a snapshot of drover's tickets and their pull requests, then exit as
# soon as the snapshot changes. Usage: watch.sh [seconds between polls]
# REVIEW_BOT is the login prefix of the PR review bot (default chatgpt-codex).
set -u
bot=${REVIEW_BOT:-chatgpt-codex}
interval=${1:-60}

snapshot() {
  local status rows out url host slug n pr prstate sha mergeable checks verdict inline state reviewed clean line
  status=$(drover status) || return 1
  out=""
  while read -r url; do
    [ -z "$url" ] && continue
    pr=$(gh pr view "$url" --json state,headRefOid,mergeable,statusCheckRollup --jq '
      "\(.state) \(.headRefOid) \(.mergeable) " +
      (if ([.statusCheckRollup[] | select(.conclusion == "FAILURE" or .conclusion == "CANCELLED" or .conclusion == "TIMED_OUT")] | length) > 0 then "FAIL"
       elif (.statusCheckRollup | length) == 0 or ([.statusCheckRollup[] | select(.status != "COMPLETED")] | length) > 0 then "PENDING"
       else "PASS" end)') || return 1
    read -r prstate sha mergeable checks <<<"$pr"
    [ "$prstate" = OPEN ] || continue
    host=$(cut -d/ -f3 <<<"$url")
    slug=$(cut -d/ -f4,5 <<<"$url")
    n=${url##*/}
    verdict=$(gh api --hostname "$host" "repos/$slug/issues/$n/reactions" --paginate \
      --jq "[.[] | select(.user.login | startswith(\"$bot\")) | .content] | sort | join(\",\")") || return 1
    inline=$(gh api --hostname "$host" "repos/$slug/pulls/$n/comments" --paginate \
      --jq "[.[] | select(.user.login | startswith(\"$bot\"))] | length") || return 1
    line="$url $sha bot=${verdict:-none} comments=$inline"
    [ "$checks" = FAIL ] && line+=" CHECKS-FAILED"
    [ "$mergeable" = CONFLICTING ] && line+=" CONFLICTING"
    if [ "$checks" = PASS ] && [ "$mergeable" = MERGEABLE ]; then
      state=$(gh api --hostname "$host" "repos/$slug/issues/$n/comments" --paginate \
        --jq ".[] | select(.user.login | startswith(\"$bot\")) | .body" |
        grep -o 'codex-review-state:v1 {.*}' | tail -1 | sed 's/^codex-review-state:v1 //') || true
      reviewed=$(jq -r '.code_review.commit_sha // empty' <<<"$state" 2>/dev/null) || true
      clean=$(jq -r 'if .code_review.status == "completed" and .code_review.has_any_findings == false and .security_review.status == "completed" then "yes" else "no" end' <<<"$state" 2>/dev/null) || true
      if [ "$verdict" = "+1" ] && { [ -z "$reviewed" ] || [ "$reviewed" = "$sha" ]; }; then
        line+=" READY"
      elif [ -n "$reviewed" ] && [ "$reviewed" != "$sha" ] && { [ "$verdict" = "+1" ] || [ "$clean" = yes ]; }; then
        line+=" APPROVED-AT-${reviewed:0:7}"
      else
        line+=" CHECKS-PASSED"
      fi
    fi
    out+="$line"$'\n'
  done < <(grep -oE 'https://[^ ]+/pull/[0-9]+' <<<"$status" | sort -u)
  rows=$(awk 'rows && NF && $1 !~ /^[0-9]+$/ {print} $1 == "KEY" {rows = 1}' <<<"$status")
  out+="parked: $(awk '$2 == "needs_attention" || $2 == "failed" {print $1 ":" $2}' <<<"$rows" | sort | tr '\n' ' ')"$'\n'
  out+="tracked: $(awk '{print $1}' <<<"$rows" | sort | tr '\n' ' ')"
  printf '%s\n' "$out"
}

until base=$(snapshot); do sleep 30; done
echo "BASELINE"
echo "$base"
while :; do
  sleep "$interval"
  now=$(snapshot) || continue
  if [ "$now" != "$base" ]; then
    echo "CHANGED"
    echo "$now"
    exit 0
  fi
done
