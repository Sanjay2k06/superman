"""Project config package initialization including Python 3.14 Django 5.0.6 compatibility."""

import sys


def _patch_django_basecontext_for_py314():
    """Fix Django 5.0 BaseContext.__copy__ AttributeError on Python 3.14+."""
    if sys.version_info < (3, 14):
        return
    try:
        from django.template.context import BaseContext

        def _safe_basecontext_copy(self):
            duplicate = object.__new__(type(self))
            duplicate.__dict__.update(self.__dict__)
            duplicate.dicts = self.dicts[:]
            return duplicate

        BaseContext.__copy__ = _safe_basecontext_copy
    except Exception:
        pass


_patch_django_basecontext_for_py314()
