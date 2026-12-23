"""The cache that keeps the rate-limit counts (see CACHES in settings)."""

import logging
import time

from django.core.cache.backends.db import DatabaseCache
from django.db import connections

logger = logging.getLogger(__name__)


class CountersCache(DatabaseCache):
    """Django's database cache, except that a live count is never thrown away.

    When the table passes MAX_ENTRIES, DatabaseCache deletes the counts that ran out and then,
    if it is still full, the first third of the keys in alphabetical order, live or not. Anyone
    with many addresses could open the public page until it filled up and wipe the count of
    wrong passwords on another person's email.

    Here only the counts that ran out go, and CULL_FREQUENCY is ignored on purpose. If someone
    floods the table it grows and the database slows down (Django counts the rows on every
    write), but every limit keeps counting. Rejecting new counts instead would be worse: a full
    table would then stop counting the attacker's next tries. The real brake for a flood is the
    proxy in front of the app (#30); until then, the log says when it happens.
    """

    last_warning = float('-inf')  # time.monotonic() of the last flood warning, per process

    def _cull(self, db, cursor, now, num):
        ops = connections[db].ops
        table, expires = ops.quote_name(self._table), ops.quote_name('expires')
        cursor.execute(
            f'DELETE FROM {table} WHERE {expires} < %s',  # noqa: S608 (names, not input)
            [ops.adapt_datetimefield_value(now)],
        )
        self._warn_if_flooded(num - cursor.rowcount)

    def _warn_if_flooded(self, rows):
        if rows <= 4 * self._max_entries or time.monotonic() - CountersCache.last_warning < 60:
            return
        CountersCache.last_warning = time.monotonic()
        logger.warning(
            'The rate-limit table has %s live rows, more than 4 times MAX_ENTRIES (%s): someone '
            'may be sending requests from many addresses. Limits still hold; the database slows '
            'down until the counts run out (at most a day).',
            rows,
            self._max_entries,
        )
