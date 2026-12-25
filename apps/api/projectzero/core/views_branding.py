# SPDX-License-Identifier: AGPL-3.0-only

import hashlib
import json
import os

from django.core.validators import URLValidator, validate_email
from django.http import HttpResponse
from django.utils.cache import get_conditional_response
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import brand_colour, branding
from projectzero.core.errors import Invalid, NotFound
from projectzero.core.i18n import label, locale_of
from projectzero.core.models import OrgSettings
from projectzero.core.permissions import ORG_SETTINGS_MANAGE
from projectzero.core.views import PzAPIView

https_only = URLValidator(schemes=["https"])


class LinkSerializer(serializers.Serializer):
    title_en = serializers.CharField(max_length=80, allow_blank=True, default="")
    title_ar = serializers.CharField(max_length=80, allow_blank=True, default="")
    url = serializers.CharField(max_length=500, validators=[https_only])

    def validate(self, link):
        if not link["title_en"] and not link["title_ar"]:
            raise serializers.ValidationError("Needs a title in one language", code="required")
        return link


class LinksField(serializers.JSONField):
    """A list of links. In a form with files it comes as JSON text."""

    def to_internal_value(self, data):
        links = LinkSerializer(data=super().to_internal_value(data), many=True, max_length=8)
        links.is_valid(raise_exception=True)
        return links.validated_data


class ImageField(serializers.Field):
    """A file, or nothing to remove the one that is there."""

    def __init__(self):
        super().__init__(allow_null=True)

    def to_internal_value(self, upload):
        if upload == "":
            return None
        if not hasattr(upload, "read"):
            raise serializers.ValidationError("Not a file", code="invalid")
        try:
            return branding.read_upload(upload)
        except Invalid as refusal:
            refusal.details["field"] = self.field_name
            raise


class ColourSerializer(serializers.Serializer):
    primary_color = serializers.RegexField(r"^#[0-9A-Fa-f]{6}\Z", allow_null=True, allow_blank=True)

    def validate_primary_color(self, colour):
        return colour.upper() if colour else None


class BrandingSerializer(ColourSerializer):
    # The name stands in the header of every email, where a line break is not allowed.
    product_name = serializers.RegexField(r"^[^\x00-\x1f\x7f-\x9f  ]+\Z", max_length=64)
    logo_light = ImageField()
    logo_dark = ImageField()
    favicon = ImageField()
    support_label = serializers.CharField(max_length=100, allow_blank=True)
    support_target = serializers.CharField(max_length=500, allow_blank=True)
    help_links = LinksField()
    home_shortcuts = LinksField()

    def validate_support_target(self, target):
        if target:
            (https_only if "://" in target else validate_email)(target)
        return target


def _file_urls(brand):
    """The version makes a new address after each change, so that nobody keeps an old picture."""
    return {
        f"{kind}_url": f"/api/pz/branding/files/{kind}?v={brand.version}" if getattr(brand, f"{kind}_id") else None
        for kind in branding.IMAGES
    }


def _advice(seed):
    readable, suggestion = brand_colour.check(seed)
    return {"warning": None if readable else "low_contrast", "suggested_color": suggestion}


def _cached(request, etag, answer):
    """`answer()`, or "not modified" for who already has it. It is asked for again after a minute."""
    response = get_conditional_response(request, etag) or answer()
    response["ETag"] = etag
    response["Cache-Control"] = "public, max-age=60"
    return response


class PublicBrandingView(PzAPIView):
    """What everything that shows the organization's look needs, also before anyone has signed in."""

    access_rule = "open"
    # The limit for visitors counts by address, and a whole office can share one.
    throttle_classes = []

    def get(self, request):
        brand, locale = branding.current(), locale_of(request.user)
        body = {
            "product_name": brand.product_name,
            **_file_urls(brand),
            "primary_color": brand.seed,
            "tokens": brand.tokens,
            "support": {"label": brand.support_label, "target": brand.support_target},
            "help_links": [
                {
                    "title": {
                        "en": link["title_en"],
                        "ar": link["title_ar"],
                        "label": label(link["title_en"], link["title_ar"], locale),
                    },
                    "url": link["url"],
                }
                for link in brand.help_links
            ],
            "version": brand.version,
            "app_version": os.environ.get("APP_VERSION", ""),
            "source_url": OrgSettings.get().source_url or branding.SOURCE_URL,
        }
        # The version alone would miss a change of the language, the source address or the release.
        digest = hashlib.sha256(json.dumps(body).encode()).hexdigest()[:16]
        return _cached(request, f'"{brand.version}-{digest}"', lambda: Response(body))


class BrandingFileView(PzAPIView):
    """One of the three images. The route says which one, so a caller has nothing to choose."""

    access_rule = "open"
    authentication_classes = []
    throttle_classes = []
    kind = None

    def get(self, request):
        brand = branding.current()
        asset = getattr(brand, self.kind)
        if asset is None:
            raise NotFound()
        return _cached(request, f'"{brand.version}"', lambda: self._file(asset))

    def _file(self, asset):
        content_type = asset.attributes["type"]
        if content_type == branding.SVG:
            content_type += "; charset=utf-8"  # see `svg_check.check`
        # Nothing in it runs, also when somebody opens the address itself.
        headers = {"Content-Security-Policy": "sandbox", "X-Content-Type-Options": "nosniff"}
        return HttpResponse(branding.read_file(asset), content_type=content_type, headers=headers)


class BrandingSettingsView(PzAPIView):
    access_rule = ORG_SETTINGS_MANAGE

    def get(self, request):
        return Response(self._row(branding.current()))

    def put(self, request):
        """JSON, or a form when files are sent. What is left out stays as it is."""
        body = BrandingSerializer(data=request.data, partial=True)
        body.is_valid(raise_exception=True)
        return Response(self._row(branding.update(request.user, body.validated_data)))

    def _row(self, brand):
        return {
            "product_name": brand.product_name,
            **_file_urls(brand),
            "primary_color": brand.seed,
            "support_label": brand.support_label,
            "support_target": brand.support_target,
            "help_links": brand.help_links,
            "home_shortcuts": brand.home_shortcuts,
            "version": brand.version,
            "tokens": brand.tokens,
            **_advice(brand.seed),
        }


class BrandingPreviewView(PzAPIView):
    """What a colour would give. Saves nothing."""

    access_rule = ORG_SETTINGS_MANAGE

    def post(self, request):
        body = ColourSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        seed = body.validated_data["primary_color"] or brand_colour.DEFAULT_SEED
        return Response({"tokens": brand_colour.tokens(seed), **_advice(seed)})


class HomeShortcutsView(PzAPIView):
    access_rule = "signed_in"

    def get(self, request):
        locale = locale_of(request.user)
        shortcuts = branding.current().home_shortcuts
        return Response(
            {
                "results": [
                    {"title": label(link["title_en"], link["title_ar"], locale), "url": link["url"]}
                    for link in shortcuts
                ]
            }
        )
