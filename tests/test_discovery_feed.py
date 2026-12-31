from newsroom.discovery_feed import parse_feed

RSS = '''
<rss version="2.0"><channel><title>t</title>
<item><title>Hello</title><link>https://a.example/1</link></item>
</channel></rss>
'''


def test_parse_feed():
    items = parse_feed(RSS)
    assert len(items) == 1
    assert items[0]['title'] == 'Hello'
    assert items[0]['url'] == 'https://a.example/1'
