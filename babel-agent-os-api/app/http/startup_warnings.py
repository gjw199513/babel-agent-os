#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Keep known third-party startup compatibility notices out of the console."""

import warnings


def configure_startup_warnings() -> None:
    """Filter warnings that are known, non-actionable dependency noise.

    These filters are intentionally scoped by both warning text and module. They
    do not hide application warnings or exceptions.
    """

    warnings.filterwarnings(
        "ignore",
        message=r"pkg_resources is deprecated as an API\.",
        category=UserWarning,
        module=r"jieba\._compat",
    )
    warnings.filterwarnings(
        "ignore",
        message=r"unclosed file .*jieba[/\\]analyse[/\\]idf\.txt",
        category=ResourceWarning,
        module=r"jieba\.analyse\.tfidf",
    )
