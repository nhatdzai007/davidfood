from django.contrib.staticfiles.storage import ManifestStaticFilesStorage
from whitenoise.storage import CompressedManifestStaticFilesStorage


def _without_source_maps(patterns):
    # Vendor bundles reference *.map files that are not shipped; hashing those references would fail collectstatic.
    return tuple((ext, tuple(p for p in rules if 'sourceMappingURL' not in str(p))) for ext, rules in patterns)


class StaticStorage(CompressedManifestStaticFilesStorage):
    """Production static files: hashed names + gzip/brotli copies served by WhiteNoise (or nginx)."""
    patterns = _without_source_maps(ManifestStaticFilesStorage.patterns)
