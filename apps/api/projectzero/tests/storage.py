# SPDX-License-Identifier: AGPL-3.0-only

"""A storage in memory in the place of the real one. Import the fixture where it is used."""

import io

import pytest
from botocore.exceptions import ClientError

from projectzero.req.content import files


class Storage:
    aws_storage_bucket_name = "test"

    def __init__(self):
        self.objects = {}
        self.s3_client = self

    def __call__(self, request=None):
        return self

    def generate_presigned_post(self, name, file_type, size, expiration):
        return {"url": "http://storage.test/", "fields": {"key": name, "Content-Type": file_type, "most": size}}

    def get_object(self, Bucket, Key, Range=None):  # noqa: N803
        if Key not in self.objects:
            raise ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject")
        content = self.objects[Key]
        part = content[: int(Range.rpartition("-")[2]) + 1] if Range else content
        return {"Body": io.BytesIO(part), "ContentRange": f"bytes 0-{len(part) - 1}/{len(content)}"}

    def copy_object(self, Bucket, CopySource, Key):  # noqa: N803
        if CopySource["Key"] not in self.objects:
            raise ClientError({"Error": {"Code": "NoSuchKey"}}, "CopyObject")
        self.objects[Key] = self.objects[CopySource["Key"]]

    def delete_files(self, names):
        for name in names:
            self.objects.pop(name, None)
        return True


@pytest.fixture
def storage(monkeypatch):
    kept = Storage()
    monkeypatch.setattr(files, "S3Storage", kept)
    return kept


def upload(call, storage, request, name="Offer.pdf", content=b"%PDF-1.7 offer", **about):
    """The answer after the three requests of the browser: where to, the bytes, and that they are there."""
    address = f"requests/{getattr(request, 'pk', request)}/files/"
    begun = call("POST", address, {"name": name, "size": max(len(content), 1), **about})
    if begun.status_code != 201:
        return begun
    sent = begun.json()
    storage.objects[sent["upload"]["fields"]["key"]] = content
    return call("POST", f"{address}{sent['file']['id']}/")
