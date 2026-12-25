# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.errors import Invalid
from projectzero.core.views import PzAPIView
from projectzero.items import fields
from projectzero.proj import budgets
from projectzero.proj.budget_models import Budget, Expense, Rate


class BudgetInput(serializers.Serializer):
    model = Budget
    currency = serializers.RegexField(r"^[A-Z]{3}$")
    amount = serializers.JSONField()

    def validate(self, attrs):
        try:
            amount = fields.clean("money", attrs["amount"], (), {"currency": attrs["currency"]})
        except fields.Bad:
            amount = None
        if amount is None or amount < 0 or (self.model is Expense and not amount):
            raise Invalid("invalid_amount", message_key="budgets.invalid_amount")
        return attrs | {"amount": amount}


class ExpenseInput(BudgetInput):
    model = Expense
    spent_on = serializers.DateField()
    note = serializers.CharField(max_length=500, default="", allow_blank=True)


class RateInput(BudgetInput):
    model = Rate
    user_id = serializers.UUIDField()
    starts_on = serializers.DateField()


class BudgetView(PzAPIView):
    access_rule = "custom"

    def get(self, request, project_id):
        return Response(budgets.read(request.user.id, project_id))

    def put(self, request, project_id):
        return Response(budgets.save(request.user.id, project_id, BudgetInput(data=request.data)))


class AddCostView(PzAPIView):
    access_rule = "custom"
    form = None

    def post(self, request, project_id):
        return Response(budgets.save(request.user.id, project_id, self.form(data=request.data)), status=201)


class EditCostView(PzAPIView):
    access_rule = "custom"

    def put(self, request, project_id, expense_id=None, rate_id=None):
        form = ExpenseInput if expense_id else RateInput
        return Response(budgets.save(request.user.id, project_id, form(data=request.data), expense_id or rate_id))
