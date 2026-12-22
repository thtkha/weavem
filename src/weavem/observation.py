"""Opt-in facts at Weavem boundaries, not Prefect orchestration states.

Callbacks run synchronously in the emitting thread, including task-runner
threads. They must be thread-safe. Events contain identities, not task payloads.
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
import inspect
from threading import Lock
from typing import Callable, Iterator
from uuid import uuid4

from .diagnostics import Diagnostic
from .errors import serialize_error

_MAX_ERRORS = 64
_current: ContextVar[Observation | None] = ContextVar('weavem_observation', default=None)
_dispatching: ContextVar[bool] = ContextVar('weavem_observer_dispatching', default=False)


class Observation:
    """One observation scope; callback failures are bounded, separate diagnostics."""
    def __init__(self, callback: Callable[[dict], object]):
        self._callback = callback
        self._errors: list[dict] = []
        self._lock = Lock()

    @property
    def observer_errors(self) -> list[dict]:
        with self._lock:
            return [dict(error) for error in self._errors]

    def _dispatch(self, event: dict) -> None:
        token = _dispatching.set(True)
        try:
            self._callback(event)
        except Exception as error:
            # Keep observer failure separate from the observed computation. No
            # locals, traceback or user function values are captured here.
            details = serialize_error(error)
            diagnostic = Diagnostic('observer.failed', details['message'] or '<observer failed>',
                                    'observe.callback', severity='warning').to_mapping()
            with self._lock:
                if len(self._errors) < _MAX_ERRORS:
                    self._errors.append(diagnostic)
        finally:
            _dispatching.reset(token)


@contextmanager
def observe(callback: Callable[[dict], object]) -> Iterator[Observation]:
    """Observe available facts; normal callback failures never change task outcomes.

    Nested scopes replace the active observer and restore it on exit. A callback
    may run on task-runner threads and must provide its own synchronization for
    shared state. Process-control exceptions are deliberately not swallowed.
    """
    if not callable(callback) or inspect.iscoroutinefunction(callback) or inspect.isasyncgenfunction(callback):
        raise TypeError('observation callback must be synchronous and callable')
    scope = Observation(callback)
    token = _current.set(scope)
    try:
        yield scope
    finally:
        _current.reset(token)


def _emit(event: str, **facts: object) -> None:
    scope = _current.get()
    if scope is not None and not _dispatching.get():
        scope._dispatch({'schema': 1, 'event': event, **facts})


@contextmanager
def _invocation(kind: str, **identity: object) -> Iterator[str | None]:
    # Avoid allocating event identities when there is no observer. Reentrant
    # callback activity is not recursively observed.
    active = _current.get() is not None and not _dispatching.get()
    invocation_id = uuid4().hex if active else None
    facts = {'invocation_id': invocation_id, **identity}
    _emit(f'{kind}.invocation.started', **facts)
    try:
        yield invocation_id
    except BaseException as error:
        _emit(f'{kind}.invocation.failed', **facts, error_type=type(error).__name__)
        raise
    else:
        _emit(f'{kind}.invocation.completed', **facts)
