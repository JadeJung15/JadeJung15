import unittest
from unittest.mock import patch

import refresh


class FeedBoundaries(unittest.TestCase):
    def test_unknown_source(self):
        with self.assertRaisesRegex(ValueError, 'source'):
            refresh.read('https://example.org/')

    def test_redirect(self):
        with self.assertRaisesRegex(ValueError, 'redirect'):
            refresh.NoRedirect().redirect_request(None, None, 302, '', {}, 'https://example.org/')

    def test_wrong_final_url_and_status(self):
        with patch.object(refresh, 'build_opener') as opener:
            stream = opener.return_value.open.return_value.__enter__.return_value
            for url, status in [('https://example.org/', 200), (refresh.CALENDAR, 206)]:
                stream.geturl.return_value = url
                stream.status = status
                with self.assertRaisesRegex(ValueError, 'Unexpected feed response'):
                    refresh.read(refresh.CALENDAR)
            stream.read.assert_not_called()

    def test_oversize(self):
        with patch.object(refresh, 'build_opener') as opener:
            stream = opener.return_value.open.return_value.__enter__.return_value
            stream.geturl.return_value = refresh.CALENDAR
            stream.status = 200
            stream.read.return_value = b'x' * (refresh.MAX_BYTES + 1)
            with self.assertRaisesRegex(ValueError, 'Oversized'):
                refresh.read(refresh.CALENDAR)
            stream.read.assert_called_once_with(refresh.MAX_BYTES + 1)

    def test_incomplete_calendar_preserves_previous_image(self):
        with patch.object(refresh, 'read', return_value=''), patch.object(refresh, 'Path') as path:
            with self.assertRaisesRegex(ValueError, 'Incomplete calendar'):
                refresh.activity()
            path.return_value.write_text.assert_not_called()

    def test_only_calendar_is_written(self):
        from datetime import date, timedelta
        rows = []
        for i in range(365):
            day = date(2025, 1, 1) + timedelta(days=i)
            key = f'contribution-day-component-{day.isoweekday() % 7}-{i}'
            rows.append(f'<td data-date="{day}" id="{key}" data-level="1"></td>'
                        f'<span for="{key}">1 contribution on {day}</span>')
        with patch.object(refresh, 'read', return_value=''.join(rows)) as read, patch.object(refresh, 'Path') as path:
            refresh.activity()
            read.assert_called_once_with(refresh.CALENDAR)
            path.assert_called_once_with('assets/activity.svg')
            path.return_value.write_text.assert_called_once()
            self.assertIn('2025-01-01 — 2025-12-31', path.return_value.write_text.call_args.args[0])
