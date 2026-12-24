from dakarbot.cogs.uptime import is_down_report

URL = "https://example.test/up"


def test_only_a_down_report_about_the_same_website_counts():
    assert is_down_report(f"<@&1> 🔴 {URL} is down: it answered 503.", URL)
    assert not is_down_report(f"<@&1> ✅ {URL} is back up.", URL)
    assert not is_down_report("<@&1> 🔴 https://other.test/up is down: it answered 503.", URL)
