#!/usr/bin/env python
"""Acme CRM: a small Django admin, the kind of internal panel that has no API (a nightskill example app)."""
import os
import sys

if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "settings")
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)
