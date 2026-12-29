"""Explicit, optional installation. The splitter itself never calls this module."""
import hashlib
import os
from pathlib import Path
import urllib.request
from urllib.parse import urlsplit

from split_regions import _MODEL_SIZE, _weights, U2NETP_SHA256

_URL = "https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx"


class _ReleaseOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlsplit(newurl)
        if (target.scheme != "https" or target.hostname not in
                {"github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"}):
            raise OSError("Unexpected model download redirect.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def install_model() -> Path:
    """Fetch only the pinned public checkpoint, without replacing an existing file."""
    target = Path.home() / ".u2net" / "u2netp.onnx"
    if os.path.lexists(target):
        _weights(target)
        return target
    with urllib.request.build_opener(_ReleaseOnly()).open(_URL, timeout=40) as stream:
        buf = stream.read(_MODEL_SIZE + 1)
    if len(buf) != _MODEL_SIZE or hashlib.sha256(buf).hexdigest() != U2NETP_SHA256:
        raise ValueError("模型未通过完整性检查，未安装。Model verification failed.")
    target.parent.mkdir(parents=True, exist_ok=True)
    handle = target.open("xb")
    try:
        with handle:
            handle.write(buf)
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    return target
