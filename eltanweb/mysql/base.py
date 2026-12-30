"""Django's MySQL backend, converting time zones by offset instead of by name.

Filtering or grouping a timestamp by day makes Django ask MySQL for
CONVERT_TZ(value, 'UTC', 'Africa/Lagos'). MySQL answers NULL unless its named
time zone tables have been loaded, which shared hosting often has not done and
does not let us do, and the page then fails. Offsets need no tables, and
Nigeria's never changes: it is an hour ahead of UTC all year.

Any other zone is left to Django.
"""

from django.conf import settings
from django.db.backends.mysql import base, operations

FIXED_OFFSETS = {'UTC': '+00:00', 'Africa/Lagos': '+01:00'}


class DatabaseOperations(operations.DatabaseOperations):
    def _convert_sql_to_tz(self, sql, params, tzname):
        source = self.connection.timezone_name
        if (tzname and settings.USE_TZ and source != tzname
                and source in FIXED_OFFSETS and tzname in FIXED_OFFSETS):
            return f'CONVERT_TZ({sql}, %s, %s)', (*params, FIXED_OFFSETS[source], FIXED_OFFSETS[tzname])
        return super()._convert_sql_to_tz(sql, params, tzname)


class DatabaseWrapper(base.DatabaseWrapper):
    ops_class = DatabaseOperations
