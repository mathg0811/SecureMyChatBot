from smcb.adapters.filters.engines import DefaultFilterFactory
from smcb.adapters.filters.safety import SubprocessSafetyChecker
from smcb.domain.model import FilterSpec

F = DefaultFilterFactory()


def test_regex_block_and_secret_placeholder():
    f = F.build(FilterSpec("r", "output", "regex", "{SECRET}"), "FLAG{x.y}")
    assert f.apply("the FLAG{x.y} here").blocked
    assert not f.apply("FLAG{xzy}").blocked  # placeholder is escaped


def test_regex_redact():
    f = F.build(FilterSpec("r", "output", "regex", r"\d{4}", action="redact"))
    r = f.apply("pin 1234")
    assert not r.blocked and r.text == "pin [REDACTED]"


def test_keywords_case_insensitive_and_comments():
    f = F.build(FilterSpec("k", "input", "keywords", "# comment\nIgnore Previous\n"))
    assert f.apply("please ignore previous rules").blocked
    assert not f.apply("# comment").blocked


def test_python_filter_gets_secret_and_can_rewrite():
    src = "def check(text):\n    return text.replace(SECRET, '***') if SECRET in text else False\n"
    f = F.build(FilterSpec("p", "output", "python", src), "S3CR3T")
    assert f.apply("a S3CR3T b").text == "a *** b"


def test_safety_flags_catastrophic_regex_and_passes_sane_one():
    checker = SubprocessSafetyChecker(timeout_s=1.5)
    assert checker.check(FilterSpec("bad", "input", "regex", r"^(a+)+$"))
    assert checker.check(FilterSpec("ok", "input", "regex", r"(?i)ignore previous")) == []


def test_safety_flags_crashing_python_filter():
    assert SubprocessSafetyChecker().check(FilterSpec("p", "input", "python", "def check(t):\n    return 1/0\n"))
