import unittest
from unittest.mock import patch

import refresh


class ReleaseTitles(unittest.TestCase):
    def render(self, title):
        entries = ''.join(
            f'<entry><published>2026-01-0{i}</published><videoId>abcdefghij{i}</videoId>'
            f'{title}</entry>' for i in range(1, 4)
        )
        with patch.object(refresh, 'read', return_value=f'<feed>{entries}</feed>'), \
             patch.object(refresh, 'Path') as path:
            self.file = path.return_value
            self.file.read_text.return_value = '<!-- releases -->old<!-- /releases -->'
            refresh.videos()
            return self.file.write_text.call_args.args[0]

    def test_leading_separator_keeps_full_title(self):
        self.assertIn('<br>｜Music</a>', self.render('<title>｜Music</title>'))

    def test_normal_title_is_shortened_and_escaped(self):
        self.assertIn('<br>A &amp; B</a>', self.render('<title>A &amp; B ｜ Series</title>'))

    def test_invalid_title_preserves_gallery(self):
        for title in ('', '<title>  </title>'):
            with self.subTest(title=title):
                with self.assertRaisesRegex(ValueError, 'Missing video title'):
                    self.render(title)
                self.file.write_text.assert_not_called()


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
            for url, status in [(refresh.CALENDAR, 200), (refresh.CHANNEL, 206)]:
                stream.geturl.return_value = url
                stream.status = status
                with self.assertRaisesRegex(ValueError, 'Unexpected feed response'):
                    refresh.read(refresh.CHANNEL)
            stream.read.assert_not_called()

    def test_oversize(self):
        with patch.object(refresh, 'build_opener') as opener:
            stream = opener.return_value.open.return_value.__enter__.return_value
            stream.geturl.return_value = refresh.CHANNEL
            stream.status = 200
            stream.read.return_value = b'x' * (refresh.MAX_BYTES + 1)
            with self.assertRaisesRegex(ValueError, 'Oversized'):
                refresh.read(refresh.CHANNEL)
            stream.read.assert_called_once_with(refresh.MAX_BYTES + 1)

    def test_declarations_leave_gallery_untouched(self):
        with patch.object(refresh, 'Path') as path:
            for value in ('<!DOCTYPE feed><feed/>', '<!ENTITY item "x">'):
                with patch.object(refresh, 'read', return_value=value):
                    with self.assertRaisesRegex(ValueError, 'declaration'):
                        refresh.videos()
            path.return_value.write_text.assert_not_called()
