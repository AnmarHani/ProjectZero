# SPDX-License-Identifier: AGPL-3.0-only

"""A server starts only with secrets of its own, and believes only the load balancer that was named to it."""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from django.core.exceptions import ImproperlyConfigured

from projectzero.settings import KNOWN_SECRETS, refuse_known_secrets
from plane.celery import app
from plane.settings.common import _INSECURE_SECRET_KEYS

pytestmark = [pytest.mark.unit]

REPO = Path(os.environ.get("PROJECTZERO_REPO") or Path(__file__).resolve().parents[5])
EXAMPLES = (".env.example", "apps/api/.env.example", "apps/live/.env.example")
# What production starts with. Also for `test_skeleton.py`.
OWN = {
    "SECRET_KEY": "own",
    "DATABASE_URL": "postgresql://own:own@database/own",
    "AMQP_URL": "",
    "RABBITMQ_PASSWORD": "own",
    "AWS_SECRET_ACCESS_KEY": "own",
}


def written(file):
    lines = re.findall(r'^([A-Z_0-9]+)="?([^"\n]*?)"?$', file.read_text(), re.M)
    return dict(lines)


def settings(**changed):
    own = {"SECRET_KEY": "own", "RABBITMQ_PASSWORD": "own", "AWS_SECRET_ACCESS_KEY": "own", "AMQP_URL": None}
    return own | {"DATABASES": {"default": {"PASSWORD": "own"}}} | changed


def test_every_secret_of_the_example_files_is_known():
    examples = [written(REPO / name) for name in EXAMPLES]
    for name, known in KNOWN_SECRETS.items():
        assert {example[name] for example in examples if example.get(name)} <= set(known), name
    assert set(KNOWN_SECRETS["SECRET_KEY"]) == _INSECURE_SECRET_KEYS


@pytest.mark.parametrize(
    "name, value, changed",
    [
        *(("SECRET_KEY", value, {"SECRET_KEY": value}) for value in KNOWN_SECRETS["SECRET_KEY"]),
        ("POSTGRES_PASSWORD", "plane", {"DATABASES": {"default": {"PASSWORD": "plane"}}}),
        ("RABBITMQ_PASSWORD", "guest", {"RABBITMQ_PASSWORD": "guest"}),
        ("RABBITMQ_PASSWORD", "plane", {"AMQP_URL": "amqp://plane:plane@queue:5672/plane"}),
        ("AWS_SECRET_ACCESS_KEY", "secret-key", {"AWS_SECRET_ACCESS_KEY": "secret-key"}),
    ],
)
def test_a_server_with_a_known_secret_does_not_start(name, value, changed):
    refuse_known_secrets(settings())
    with pytest.raises(ImproperlyConfigured) as caught:
        refuse_known_secrets(settings(**changed))
    said = str(caught.value)
    assert name in said and not {other for other in KNOWN_SECRETS if other != name and other in said}
    assert not re.search(rf"\b{re.escape(value)}\b", said)


def test_production_asks():
    known = KNOWN_SECRETS["SECRET_KEY"][1]
    result = subprocess.run(
        [sys.executable, "-c", "import projectzero.settings.production"],
        capture_output=True,
        text=True,
        env=os.environ | OWN | {"DJANGO_SETTINGS_MODULE": "projectzero.settings.production", "SECRET_KEY": known},
    )
    assert result.returncode and "ImproperlyConfigured" in result.stderr and "SECRET_KEY" in result.stderr
    assert known not in result.stderr


@pytest.fixture
def prepare(tmp_path):
    ours = ("prepare.sh", "lib/settings.sh", ".env.example")
    for name in (*(f"deployments/projectzero/{name}" for name in ours), *EXAMPLES):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / name, tmp_path / name)

    def run(*given, **more):
        script = str(tmp_path / "deployments/projectzero/prepare.sh")
        done = subprocess.run(["sh", script, *given], capture_output=True, text=True, env=os.environ | more)
        return done, tmp_path

    return run


@pytest.mark.parametrize(
    "given, trusted, warns",
    [
        ((), "127.0.0.1/32", False),
        (("https://desk.example.com",), "127.0.0.1/32", True),
        (("https://desk.example.com", "10.0.0.5"), "10.0.0.5", False),
        (("https://desk.example.com", "10.0.0.0/28 2001:db8::5"), "10.0.0.0/28 2001:db8::5", False),
    ],
)
def test_a_new_server_believes_nobody_but_the_load_balancer_it_is_given(prepare, given, trusted, warns):
    done, folder = prepare(*given)
    assert done.returncode == 0, done.stderr
    assert written(folder / ".env")["TRUSTED_PROXIES"] == trusted
    assert ("TRUSTED_PROXIES" in done.stdout) is warns
    # What it writes is what a server starts with.
    for name in (".env", "apps/api/.env", "apps/live/.env"):
        made = written(folder / name)
        assert not [key for key, known in KNOWN_SECRETS.items() if made.get(key) in known]
        assert made.get("LIVE_SERVER_SECRET_KEY") not in ("", "secret-key")


@pytest.mark.parametrize("balancer", ["0.0.0.0/0", "::/0", "0.0.0.0/0 10.0.0.5", "10.0.0.5;id", "balancer.example.com"])
def test_a_load_balancer_is_an_address_and_never_everybody(prepare, balancer):
    done, folder = prepare("https://desk.example.com", balancer)
    assert done.returncode == 2 and "load balancer" in done.stderr
    assert not (folder / ".env").exists()


@pytest.mark.parametrize("mode", ["auto", "files"])
def test_https_on_the_server_itself_believes_nobody(prepare, mode):
    done, folder = prepare("--https", mode, "https://desk.example.com/")
    assert done.returncode == 0 and "TRUSTED_PROXIES" not in done.stdout, done.stderr
    made = written(folder / ".env")
    assert (made["PZ_TLS"], made["WEB_URL"]) == (mode, "https://desk.example.com")
    assert made["TRUSTED_PROXIES"] == "127.0.0.1/32"


@pytest.mark.parametrize(
    "given",
    [
        ("--https", "none", "https://desk.example.com"),
        ("--https", "auto", "http://desk.example.com"),
        ("--https", "auto", "https://desk.example.com:8443"),
        ("--https", "auto", "https://localhost"),
        ("--https", "auto", "https://desk.example.com\nlocalhost.example.com"),
        ("--https", "files", "https://desk.example.com", "10.0.0.5"),
    ],
)
def test_https_on_the_server_itself_needs_a_name_and_no_load_balancer(prepare, given):
    done, folder = prepare(*given)
    assert done.returncode == 2 and done.stderr
    assert not (folder / ".env").exists()


def memory_limits():
    compose = (REPO / "deployments/projectzero/docker-compose.yml").read_text()
    return dict(re.findall(r"^    mem_limit: \$\{(PZ_MEMORY_\w+):-(\d+[mg])\}$", compose, re.M))


@pytest.mark.parametrize(
    "gigabytes, database, api, queue, web",
    [(2, 2048, 1536, 1024, 256), (8, 4096, 3276, 1228, 409), (64, 32768, 26214, 9830, 3276)],
)
def test_the_memory_limits_fit_the_server(prepare, tmp_path, gigabytes, database, api, queue, web):
    meminfo = tmp_path / "meminfo"
    meminfo.write_text(f"MemTotal:       {gigabytes * 1024 * 1024} kB\nMemFree:          100000 kB\n")
    done, folder = prepare(PZ_MEMINFO=str(meminfo))
    assert done.returncode == 0, done.stderr
    limits = {name: value for name, value in written(folder / ".env").items() if name.startswith("PZ_MEMORY_")}
    # Every limit that Docker reads is written, and no other.
    assert limits.keys() == memory_limits().keys()
    assert all(re.fullmatch(r"\d+m", value) for value in limits.values())
    names = ("PZ_MEMORY_DB", "PZ_MEMORY_API", "PZ_MEMORY_MQ", "PZ_MEMORY_WEB")
    assert [limits[name] for name in names] == [f"{size}m" for size in (database, api, queue, web)]
    assert done.stdout.count(f"This server has {gigabytes * 1024} MB of memory.") == 1


@pytest.mark.parametrize("text", [None, "", "MemFree: 100 kB\n", "MemTotal: lots\n"])
def test_without_the_size_of_the_memory_the_usual_limits_stay(prepare, tmp_path, text):
    meminfo = tmp_path / "meminfo"
    if text is not None:
        meminfo.write_text(text)
    done, folder = prepare(PZ_MEMINFO=str(meminfo))
    assert done.returncode == 0, done.stderr
    limits = {name: value for name, value in written(folder / ".env").items() if name.startswith("PZ_MEMORY_")}
    assert limits and not any(limits.values())
    assert "could not be read" in done.stdout


def test_the_message_queue_accepts_what_celery_makes_for_itself():
    # RabbitMQ 4.4 refuses a queue that is neither durable nor exclusive, and the worker then does not start.
    mailbox = app.control.mailbox
    with app.connection_for_write() as connection:
        events = app.events.Receiver(connection.clone(transport="memory")).queue
    for queue in (mailbox.get_queue("worker"), mailbox.get_reply_queue(), events):
        assert queue.durable and not queue.exclusive and queue.expires


def test_the_message_queue_keeps_its_work_in_a_new_container():
    # RabbitMQ stores the queues under the name of the computer, and a new container otherwise gets a new name.
    compose = (REPO / "deployments/projectzero/docker-compose.yml").read_text()
    [queue] = re.findall(r"^  plane-mq:\n((?:    .*\n)+)", compose, re.M)
    assert "    hostname: plane-mq\n" in queue


def test_what_the_proxy_allows():
    proxy = (REPO / "apps/proxy/Caddyfile.projectzero").read_text()
    [policy] = re.findall(r'Content-Security-Policy "([^"]+)"', proxy)
    rules = {name: rest for name, _, rest in (part.strip().partition(" ") for part in policy.split(";"))}
    expected = {"object-src": "'none'", "base-uri": "'self'", "form-action": "'self'", "frame-ancestors": "'none'"}
    # The web app and the console move their scripts into files when they are built.
    expected["script-src"] = "'self' 'wasm-unsafe-eval' blob:"
    assert rules | expected == rules
    # The browser tests run with the same one.
    assert policy in (REPO / "packages/projectzero-e2e/Caddyfile").read_text()
    assert re.findall(r"max_header_size (\S+)", proxy) == ["64KB"]


def test_the_services_of_a_developer_answer_only_on_their_computer():
    ports = re.findall(r'^ +- "([\d.:]+)"', (REPO / "docker-compose-local.yml").read_text(), re.M)
    assert len(ports) == 5 and all(port.startswith("127.0.0.1:") for port in ports)
