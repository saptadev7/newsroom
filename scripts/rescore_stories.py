import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from newsroom.config import get_settings
from newsroom.db import connection
from newsroom.stance import passes_filter, score_story

s = get_settings()
with connection(s) as c:
    rows = c.execute(
        "SELECT id, title, relevance_score, status FROM stories"
    ).fetchall()

    updated = 0
    promoted = 0
    for r in rows:
        new_score, matches = score_story(r["title"], None)
        new_score = round(new_score, 2)
        matches_str = ",".join(matches)

        if r["relevance_score"] != new_score or r.get("stance_matches") != matches_str:
            c.execute(
                "UPDATE stories SET relevance_score = %s, stance_matches = %s WHERE id = %s",
                (new_score, matches_str, r["id"]),
            )
            updated += 1

        # Promote archived stories that now pass the filter
        if r["status"] == "archived" and passes_filter(new_score):
            c.execute(
                "UPDATE stories SET status = 'discovered' WHERE id = %s",
                (r["id"],),
            )
            promoted += 1

    print(f"updated scores: {updated}")
    print(f"promoted to discovered: {promoted}")

    # Verify
    for r in c.execute(
        "SELECT status, count(*) AS n FROM stories GROUP BY status ORDER BY n DESC"
    ).fetchall():
        print(r["status"], r["n"])

    print("\n=== newly passing stories ===")
    for r in c.execute(
        """SELECT title, relevance_score, stance_matches, status
           FROM stories WHERE relevance_score >= 0.6
           ORDER BY relevance_score DESC, discovered_at DESC LIMIT 20"""
    ).fetchall():
        print(f'{r["relevance_score"]:.2f} [{r["status"]}] {r["title"][:70]}')
        print(f'        matches: {r["stance_matches"][:100]}')
