# erp_core/api/__init__.py
# Unified /api/v1/ Router and OpenAPI 3.1 Specification Package

from .v1_router import register_v1_api
from .openapi_spec import build_openapi_31_spec

__all__ = ['register_v1_api', 'build_openapi_31_spec']
