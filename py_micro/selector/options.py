"""Selector options and option functions."""

from typing import Any, Optional
from ..registry import Registry
from ..logger import Logger
from .selector import Options, SelectOptions, Option, SelectOption, Strategy, Filter


# Option functions for Options
def with_registry(r: Registry) -> Option:
    """Set the registry for the selector."""
    def _option(o: Options) -> None:
        o.registry = r
    return _option


def with_strategy(s: Strategy) -> Option:
    """Set the strategy for the selector."""
    def _option(o: Options) -> None:
        o.strategy = s
    return _option


def with_context(ctx: Any) -> Option:
    """Set the context for the selector."""
    def _option(o: Options) -> None:
        o.context = ctx
    return _option


def with_logger(l: Logger) -> Option:
    """Set the logger for the selector."""
    def _option(o: Options) -> None:
        o.logger = l
    return _option


# Option functions for SelectOptions
def with_select_context(ctx: Any) -> SelectOption:
    """Set the context for the select operation."""
    def _option(o: SelectOptions) -> None:
        o.context = ctx
    return _option


def with_select_strategy(s: Strategy) -> SelectOption:
    """Set the strategy for the select operation."""
    def _option(o: SelectOptions) -> None:
        o.strategy = s
    return _option


def with_filter(*filters: Filter) -> SelectOption:
    """Set filters for the select operation."""
    def _option(o: SelectOptions) -> None:
        if o.filters is None:
            o.filters = []
        o.filters.extend(filters)
    return _option


# Convenience functions (Go-style naming)
Registry = with_registry
Strategy = with_strategy
Context = with_context
Logger = with_logger

# Select option convenience functions
WithContext = with_select_context
WithStrategy = with_select_strategy
WithFilter = with_filter