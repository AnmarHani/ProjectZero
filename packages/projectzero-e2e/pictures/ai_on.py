# SPDX-License-Identifier: AGPL-3.0-only

"""Switches the assistant on: `python manage.py shell < ai_on.py`. The server behind it is the stand-in of the tests."""

from projectzero.ai.connection_models import AICapabilityAssignment, AIConnection

ADDRESS = "http://ai.marsa.example:8001"
for capability, model in (("chat", "cedar"), ("text", "plain"), ("dashboards", "dashboard-draft")):
    report = {"address": ADDRESS, "model": model, "schema_ok": True}
    server = AIConnection.objects.create(name=f"Marsa {capability}", base_url=ADDRESS, model=model, last_test_report=report)
    AICapabilityAssignment.objects.update_or_create(
        capability=capability, defaults={"connection": server, "allow_agentic": capability == "chat"}
    )
