# SPDX-License-Identifier: AGPL-3.0-only

_WITHOUT = {
    "BIF",
    "CLP",
    "DJF",
    "GNF",
    "ISK",
    "JPY",
    "KMF",
    "KRW",
    "PYG",
    "RWF",
    "UGX",
    "VND",
    "VUV",
    "XAF",
    "XOF",
    "XPF",
}
_THREE = {"BHD", "IQD", "JOD", "KWD", "LYD", "OMR", "TND"}


def decimals(currency):
    """How many digits an amount has after the point."""
    return 0 if currency in _WITHOUT else 3 if currency in _THREE else 2
