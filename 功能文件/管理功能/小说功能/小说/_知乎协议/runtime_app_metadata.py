"""Unpatched 11.17 mj.a metadata and direct module.h header observations.

Class-initializer values are explicit snapshots, not measurements of this host.
The default form encoder models Android's UTF-8 URLEncoder one-argument path.
Android configuration, Build values and module.h getters remain explicit inputs.
"""
from __future__ import annotations


def java_form_urlencode(value: str) -> str:
    """Java form encoding: UTF-16 pairs, '?' replacement and uppercase %XX.

    Java's safe set includes '*' but excludes '~'; spaces become '+'. Valid
    surrogate pairs supplied as Python code units are combined before UTF-8.
    Isolated surrogate code units use the Java UTF-8 encoder replacement '?'.
    None is an invalid null receiver/input, not the literal string 'null'.
    """
    if not isinstance(value, str):
        raise TypeError("URLEncoder input must be a nonnull string")
    safe = b"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-*_"
    result = []
    index = 0
    while index < len(value):
        code = ord(value[index])
        index += 1
        if 0xD800 <= code <= 0xDBFF:
            if index < len(value) and 0xDC00 <= ord(value[index]) <= 0xDFFF:
                code = 0x10000 + ((code - 0xD800) << 10) + ord(value[index]) - 0xDC00
                index += 1
            else:
                code = 0x3F
        elif 0xDC00 <= code <= 0xDFFF:
            code = 0x3F
        for byte in chr(code).encode("utf-8"):
            result.append(chr(byte) if byte in safe else "+" if byte == 32 else "%" + format(byte, "02X"))
    return "".join(result)


def _java_string(value):
    if value is not None and not isinstance(value, str):
        raise TypeError("metadata string observation must be str or None")
    return "null" if value is None else value


class AppMetadataProvider:
    """mj.a.a/g/b/d and module.h APPLICATION_ID/CHANNEL, evaluated lazily.

    version_name/code, width/height and installer represent mj.a's initialized
    static fields. device_type and api_version_default are the original default
    static literals unless an explicit observed state is supplied. Build reads
    are fresh on each uncached ZA construction; ZA is published only at the end.
    bundle_id_provider/flavor_provider perform fresh direct h getter observations
    and are deliberately independent of the mj.a application-id snapshot.

    extra_string_provider(key, default) models fresh EXTRAS/getString access.
    build_string_provider(key) accepts release/model/brand. form_encode_provider
    may bind the original standard-library observation/exception boundary; None
    selects the recovered UTF-8 form encoder. No getter catches exceptions.
    """

    def __init__(self, *, extra_string_provider, build_string_provider,
                 version_name, version_code, screen_width, screen_height, installer,
                 bundle_id_provider, flavor_provider, api_version_default="3.0.93",
                 device_type="AndroidPhone", app_za_cached=None, form_encode_provider=None):
        for name, callback in (("extra_string_provider", extra_string_provider),
                               ("build_string_provider", build_string_provider),
                               ("bundle_id_provider", bundle_id_provider),
                               ("flavor_provider", flavor_provider)):
            if not callable(callback):
                raise TypeError(name + " must be callable")
        if form_encode_provider is not None and not callable(form_encode_provider):
            raise TypeError("form_encode_provider must be callable or None")
        for name, value in (("version_name", version_name), ("installer", installer),
                            ("api_version_default", api_version_default),
                            ("device_type", device_type), ("app_za_cached", app_za_cached)):
            if value is not None and not isinstance(value, str):
                raise TypeError(name + " must be a string or None")
        for name, value in (("version_code", version_code), ("screen_width", screen_width),
                            ("screen_height", screen_height)):
            if type(value) is not int or not -(1 << 31) <= value < (1 << 31):
                raise ValueError(name + " must be a Java signed int")
        self.version_name, self.version_code = version_name, version_code
        self.screen_width, self.screen_height = screen_width, screen_height
        self.installer, self.device_type = installer, device_type
        self.api_version_default, self.app_za_cached = api_version_default, app_za_cached
        self._extra, self._build = extra_string_provider, build_string_provider
        self._bundle, self._flavor = bundle_id_provider, flavor_provider
        self._encode = form_encode_provider if form_encode_provider is not None else java_form_urlencode

    def api_version(self) -> str | None:
        return self._extra("extra_x_api_version", self.api_version_default)

    def app_version(self) -> str | None:
        return self.version_name

    def app_build(self) -> str:
        return "release"

    def bundle_id(self) -> str | None:
        return self._bundle()

    def flavor(self) -> str | None:
        return self._flavor()

    def app_za(self) -> str:
        if self.app_za_cached is not None:
            return self.app_za_cached
        parts = ["OS=", _java_string(self._encode("Android")),
                 "&Release=", _java_string(self._encode(self._build("release"))),
                 "&Model=", _java_string(self._encode(self._build("model"))),
                 "&VersionName=", _java_string(self._encode(self.version_name)),
                 "&VersionCode=", str(self.version_code),
                 "&Product=com.zhihu.android&Width=", str(self.screen_width),
                 "&Height=", str(self.screen_height),
                 "&Installer=", _java_string(self._encode(self.installer)),
                 "&DeviceType=", _java_string(self.device_type),
                 "&Brand=", _java_string(self._encode(self._build("brand")))]
        self.app_za_cached = "".join(parts)
        return self.app_za_cached

    def __repr__(self):
        return "AppMetadataProvider(has_za_cache=" + str(self.app_za_cached is not None) + ")"
