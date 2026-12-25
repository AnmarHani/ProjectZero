# SPDX-License-Identifier: AGPL-3.0-only

import logging
import socket
import time

import pytest
from asgiref.sync import async_to_sync

from projectzero.ai import address, client, config, limits
from projectzero.ai.client import AiError, _Thinking
from plane.license.models import InstanceConfiguration
from plane.license.utils.encryption import encrypt_data

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.feature("ai_connections")]

PROMPT = [{"role": "user", "content": "MARKER-PROMPT"}]


def put(**values):
    for key, value in values.items():
        encrypted = key == "LLM_API_KEY"
        InstanceConfiguration.objects.update_or_create(
            key=key,
            defaults={
                "value": encrypt_data(value) if encrypted else value,
                "is_encrypted": encrypted,
                "category": "AI",
            },
        )


@pytest.fixture
def ask(fake_ai):
    """`ask("plain")`: the pieces of the answer. `stop_after` closes the stream early."""

    def run(model, *, stop_after=None, url=None, on="1"):
        put(LLM_ENABLED=on, LLM_BASE_URL=url or fake_ai.url, LLM_MODEL=model)
        pieces = []

        async def read():
            answer = client.stream(PROMPT, max_tokens=50)
            try:
                async for piece in answer:
                    pieces.append(piece)
                    if len(pieces) == stop_after:
                        break
            finally:
                await answer.aclose()

        run.pieces = pieces
        async_to_sync(read)()
        return pieces

    return run


# The answer


def test_the_answer_arrives_in_pieces_and_in_order(ask, fake_ai):
    assert ask("plain") == ["The printer ", "on floor 2 ", "is broken."]
    assert fake_ai.requests == [{"model": "plain", "messages": PROMPT, "max_tokens": 50, "stream": True}]
    assert fake_ai.headers[0]["authorization"] == "Bearer none"


def test_the_key_is_sent_when_there_is_one(ask, fake_ai):
    put(LLM_API_KEY="sk-local")
    ask("plain")
    assert fake_ai.headers[0]["authorization"] == "Bearer sk-local"


@pytest.mark.parametrize("tested", [None, {"schema_ok": False}, {"schema_ok": True}])
def test_a_form_goes_only_to_a_server_that_takes_it(fake_ai, tested):
    put(LLM_ENABLED="1", LLM_BASE_URL=fake_ai.url, LLM_MODEL="plain")
    settings = config.get() | {"last_test": tested}
    form = {"type": "object"}

    async def read(**options):
        return [piece async for piece in client.stream(PROMPT, 50, settings=settings, **options)]

    plain = {"model": "plain", "messages": PROMPT, "max_tokens": 50, "stream": True}
    assert async_to_sync(read)(schema=form) and async_to_sync(read)(extra={"top_k": 1})
    if tested and tested["schema_ok"]:
        wanted = {"type": "json_schema", "json_schema": {"name": "answer", "schema": form}}
        with_form = {**plain, "response_format": wanted, "chat_template_kwargs": {"enable_thinking": False}}
        assert fake_ai.requests == [with_form, {**plain, "top_k": 1}]
    else:
        assert fake_ai.requests == [plain, plain]


def test_reasoning_is_not_shown(ask):
    assert "".join(ask("think")) == "The answer"


@pytest.mark.parametrize(
    "pieces, shown",
    [
        (["a <b> c"], "a <b> c"),
        (["a <", "b"], "a <b"),
        (["x<think>y</think>z<think>w"], "xz"),
        (list("<think>no</think> yes <thin"), "yes <thin"),
        (["  \n", "word"], "word"),
    ],
)
def test_thinking_tags_in_any_cut(pieces, shown):
    thinking = _Thinking()
    assert "".join([*map(thinking.feed, pieces), thinking.rest()]) == shown


def test_stopping_closes_the_connection_to_the_ai_server(ask, fake_ai):
    assert ask("slow", stop_after=2) == ["word ", "word "]
    until = time.monotonic() + 5
    while not fake_ai.left and time.monotonic() < until:
        time.sleep(0.02)
    assert fake_ai.left == ["slow"]


# What goes wrong


@pytest.mark.parametrize(
    "model, code, status",
    [("broken-lines", "ai_no_answer", None), ("empty", "ai_no_answer", None), ("refuse", "ai_no_answer", 404)],
)
def test_a_bad_answer(ask, model, code, status):
    with pytest.raises(AiError) as error:
        ask(model)
    assert (error.value.code, error.value.status) == (code, status)
    assert "SECRET" not in str(error.value)


def test_a_redirect_is_refused(ask, fake_ai):
    with pytest.raises(AiError) as error:
        ask("redirect")
    assert (error.value.code, error.value.status) == ("ai_no_answer", 302)
    assert len(fake_ai.requests) == 1


def test_a_server_that_says_nothing(ask, monkeypatch):
    monkeypatch.setattr(config, "get", lambda get=config.get: get() | {"first_word_seconds": 0.3})
    with pytest.raises(AiError, match="ai_no_answer"):
        ask("silent")


def test_text_that_arrived_is_kept_when_time_runs_out(ask, monkeypatch):
    monkeypatch.setattr(client, "TOTAL_SECONDS", 1)
    with pytest.raises(AiError, match="cut_short"):
        ask("stall")
    assert ask.pieces == ["One word"]


def test_nobody_listens_at_the_address(ask):
    with socket.create_server(("0.0.0.0", 0)) as free:
        port = free.getsockname()[1]
    with pytest.raises(AiError, match="ai_unreachable"):
        ask("plain", url=f"http://{socket.gethostbyname(socket.gethostname())}:{port}")


def test_off(ask, fake_ai):
    with pytest.raises(AiError, match="ai_off"):
        ask("plain", on="0")
    assert fake_ai.requests == []


def test_nothing_of_the_prompt_or_the_answer_is_logged(ask, caplog, capfd):
    caplog.set_level(logging.DEBUG)
    ask("plain")
    with pytest.raises(AiError):
        ask("refuse")
    written = caplog.text + "".join(capfd.readouterr())
    for secret in ("MARKER-PROMPT", "printer", "SECRET"):
        assert secret not in written


# The address


@pytest.mark.parametrize(
    "url, ok, public, reason",
    [
        ("http://10.0.0.5:8080", True, False, ""),
        ("http://192.168.1.20:8080/v1", True, False, ""),
        ("http://100.101.102.103:8080", True, False, ""),
        ("https://1.1.1.1/v1", True, True, ""),
        ("http://169.254.169.254", False, False, "not_allowed"),
        ("http://[::ffff:169.254.169.254]/", False, False, "not_allowed"),
        ("http://[fe80::1]/", False, False, "not_allowed"),
        ("http://[fd00:ec2::254]/", False, False, "not_allowed"),
        ("http://2852039166/", False, False, "not_allowed"),
        ("http://localhost:8000", False, False, "this_server"),
        ("http://0.0.0.0:8000", False, False, "this_server"),
        ("http://no-such-host.invalid", False, False, "not_found"),
        ("ftp://10.0.0.5", False, False, "not_http"),
        ("10.0.0.5:8080", False, False, "not_http"),
        ("http://10.0.0.5:port", False, False, "not_http"),
        ("", False, False, "not_http"),
    ],
)
def test_addresses(url, ok, public, reason):
    info = address.check(url)
    assert (info.ok, info.public, info.reason) == (ok, public, reason)


def test_a_name_that_leads_elsewhere_after_it_was_saved(ask, fake_ai, monkeypatch):
    """The address is checked on the connection itself, and the connection goes to the address that was checked."""
    real = socket.getaddrinfo
    port = int(fake_ai.url.rpartition(":")[2])
    leads_to = {"ip": fake_ai.url.split("//")[1].split(":")[0]}

    def resolve(host, *args, **kwargs):
        return real(leads_to["ip"] if host in ("ai.example", b"ai.example") else host, *args, **kwargs)

    monkeypatch.setattr(socket, "getaddrinfo", resolve)
    assert ask("plain", url=f"http://ai.example:{port}")
    leads_to["ip"] = "127.0.0.1"
    with pytest.raises(AiError, match="ai_unreachable"):
        ask("plain", url=f"http://ai.example:{port}")
    assert len(fake_ai.requests) == 1


# The settings


def test_the_settings():
    InstanceConfiguration.objects.filter(key__startswith="LLM_").delete()
    assert config.get() == {
        "enabled": False,
        "address": "",
        "base_url": "",
        "model": "",
        "api_key": "",
        "context_tokens": 4096,
        "parallel": 1,
        "first_word_seconds": 120,
        "per_person_hourly": 30,
        "organization_daily": 0,
        "last_test": None,
    }
    put(LLM_ENABLED="1", LLM_BASE_URL=" http://10.0.0.5:8080/ ", LLM_CONTEXT_TOKENS="8192", LLM_PARALLEL="0")
    assert not config.get()["enabled"], "on, but without a model"
    put(LLM_MODEL="small")
    found = config.get()
    assert found["enabled"] and found["base_url"] == "http://10.0.0.5:8080/v1"
    assert (found["context_tokens"], found["parallel"]) == (8192, 1)
    put(LLM_PER_PERSON_HOURLY="0", LLM_ORG_DAILY="500")
    assert (config.get()["per_person_hourly"], config.get()["organization_daily"]) == (0, 500), "0 is unlimited here"
    put(LLM_PER_PERSON_HOURLY="", LLM_ORG_DAILY="")
    assert (config.get()["per_person_hourly"], config.get()["organization_daily"]) == (30, 0)
    put(LLM_BASE_URL="http://10.0.0.5/ai/v1")
    assert config.get()["base_url"] == "http://10.0.0.5/ai/v1"


# The line


@pytest.fixture
def line(monkeypatch):
    for name in ("RUNNING", "LINE", "WAITING"):
        monkeypatch.setattr(limits, name, f"test:{name}")
    limits._valkey().delete("test:RUNNING", "test:LINE", "test:WAITING")
    yield
    limits._valkey().delete("test:RUNNING", "test:LINE", "test:WAITING")


def test_people_wait_in_the_order_in_which_they_came(line):
    assert limits.acquire("sara", 1) == 0
    assert [limits.acquire(who, 1) for who in ("omar", "lina", "omar")] == [1, 2, 1]
    limits.release("sara")
    assert limits.acquire("lina", 1) == 2, "Omar came first"
    assert limits.acquire("omar", 1) == 0
    assert limits.acquire("lina", 1) == 1


def test_one_run_per_person_holds_nobody_else_up(line):
    assert limits.acquire("sara", 2) == 0
    assert limits.acquire("sara", 2) == 1
    assert limits.acquire("omar", 2) == 0
    limits.leave("sara")
    limits.release("sara")
    assert limits.acquire("sara", 2) == 0


def test_a_place_whose_holder_died_is_free_again(line, monkeypatch):
    monkeypatch.setattr(limits, "SECONDS", 1)
    assert limits.acquire("sara", 1) == 0
    assert limits.acquire("omar", 1) == 1
    time.sleep(0.6)
    limits.renew("sara")
    time.sleep(0.6)
    assert limits.acquire("lina", 1) == 1, "Sara renewed her place, and Omar stopped asking"
    time.sleep(1.1)
    assert limits.acquire("lina", 1) == 0


def test_renewing_does_not_take_a_place(line):
    limits.renew("sara")
    assert limits.acquire("omar", 1) == 0


def test_a_run_frees_its_place_even_when_it_fails(line):
    async def run():
        async with limits.held("sara"):
            assert limits.acquire("omar", 1) == 1
            raise RuntimeError

    assert limits.acquire("sara", 1) == 0
    with pytest.raises(RuntimeError):
        async_to_sync(run)()
    assert limits.acquire("omar", 1) == 0
