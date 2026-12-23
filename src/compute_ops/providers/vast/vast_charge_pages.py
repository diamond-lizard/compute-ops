#!/usr/bin/env python3
# Name the charges ledger endpoint for the modules that read it.
"""The path, page size and wording shared by every reading of billed charges."""

CHARGES_PATH = "/api/v0/charges/"
PAGE_LIMIT = 500  # the largest page this endpoint grants
DESCRIPTION = "read your billing charges"
