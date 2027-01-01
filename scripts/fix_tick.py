# Fix cli.py: rollback before fail_job on handler error
p = r"D:\newsroom\src\newsroom\cli.py"
with open(p, encoding="utf-8") as f:
    s = f.read()

old = "                failed += 1\n                state = fail_job(conn, job, f\"{type(exc).__name__}: {exc}\", settings)"
new = "                failed += 1\n                conn.rollback()  # handler aborted the transaction; reset before recording the failure\n                state = fail_job(conn, job, f\"{type(exc).__name__}: {exc}\", settings)"
assert old in s, "cli pattern not found"
s = s.replace(old, new)
with open(p, "w", encoding="utf-8") as f:
    f.write(s)
print("cli.py fixed")

# Fix research.py: idempotent research_sources insert
p = r"D:\newsroom\src\newsroom\research.py"
with open(p, encoding="utf-8") as f:
    s = f.read()

old = """    research_source_id = conn.execute(
        \"\"\"
        INSERT INTO research_sources (story_id, url, canonical_url, title, publisher, kind)
        VALUES (%s, %s, %s, %s, %s, 'news')
        RETURNING id
        \"\"\",
        (story_id, final_url, canonical_url(final_url), story['title'],
         httpx.URL(final_url).host),
    ).fetchone()['id']"""
new = """    research_source_id = conn.execute(
        \"\"\"
        INSERT INTO research_sources (story_id, url, canonical_url, title, publisher, kind)
        VALUES (%s, %s, %s, %s, %s, 'news')
        ON CONFLICT (story_id, canonical_url) DO UPDATE SET
            url = EXCLUDED.url,
            title = EXCLUDED.title,
            publisher = EXCLUDED.publisher
        RETURNING id
        \"\"\",
        (story_id, final_url, canonical_url(final_url), story['title'],
         httpx.URL(final_url).host),
    ).fetchone()['id']"""
assert old in s, "research pattern not found"
s = s.replace(old, new)
with open(p, "w", encoding="utf-8") as f:
    f.write(s)
print("research.py fixed")
