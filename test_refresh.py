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
